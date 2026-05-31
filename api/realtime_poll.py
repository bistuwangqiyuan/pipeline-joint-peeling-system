from http.server import BaseHTTPRequestHandler
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from api._lib.db import query, execute
from api._lib.auth import get_user_from_request
from api._lib.response import json_response, error_response, options_response, get_query_params
from api._lib.simulator import advance, DEFAULT_SAMPLES
from api._lib import audit

CURVE_MAX_POINTS = 160  # 每条曲线在大屏上保留的最大点数 (滚动窗口)


class handler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        options_response(self)

    def do_GET(self):
        try:
            payload = get_user_from_request(self.headers)
            params = get_query_params(self)
            test_id = params.get('test_id')
            if not test_id:
                error_response(self, '缺少试验ID')
                return

            test = query("SELECT * FROM tests WHERE id = %s", (test_id,), fetchone=True)
            if not test:
                error_response(self, '试验不存在', 404)
                return

            n_samples = DEFAULT_SAMPLES
            max_travel = float(test['max_travel'] or 2800)
            strip_count = int(test['strip_count'] or 30)
            step = max_travel / n_samples
            speed = float(test['peel_speed'] or 10)
            seed = int(test['sim_seed'] or 1)
            cur_pos = float(test['current_position'] or 0)
            cur_idx = int(round(cur_pos / step)) if step > 0 else 0

            if test['sim_running'] and cur_idx < n_samples:
                new_idx, _ = advance(int(test_id), strip_count, seed, cur_idx, n_samples, step, speed)
                new_pos = round(new_idx * step, 2)
                if new_idx >= n_samples:
                    execute("""UPDATE tests SET current_position = %s, sim_running = FALSE,
                               status = 'completed', ended_at = CURRENT_TIMESTAMP WHERE id = %s""",
                            (max_travel, test_id))
                    audit.log(payload, 'auto_complete', 'test', int(test_id), None)
                    test['status'] = 'completed'
                    test['sim_running'] = False
                    cur_pos = max_travel
                else:
                    execute("UPDATE tests SET current_position = %s WHERE id = %s", (new_pos, test_id))
                    cur_pos = new_pos

            # 各条带曲线 (滚动窗口) + 当前值
            rows = query(
                """SELECT strip_number, position_mm, force_n FROM data_points
                   WHERE test_id = %s ORDER BY position_mm ASC, strip_number ASC""",
                (test_id,), fetchall=True
            )
            series = {}
            latest = {}
            for r in rows:
                sn = int(r['strip_number'])
                series.setdefault(sn, []).append([float(r['position_mm']), float(r['force_n'])])
                latest[sn] = float(r['force_n'])
            # 滚动窗口裁剪
            for sn in series:
                if len(series[sn]) > CURVE_MAX_POINTS:
                    series[sn] = series[sn][-CURVE_MAX_POINTS:]

            latest_list = [{'strip_number': sn, 'force_n': latest[sn]} for sn in sorted(latest)]
            forces = [latest[sn] for sn in latest]
            avg_force = round(sum(forces) / len(forces), 2) if forces else 0
            max_force = round(max(forces), 2) if forces else 0
            active = len([f for f in forces if f > 5])

            pass_threshold = float(test.get('pass_threshold') or 70)
            alarms = []
            for sn in sorted(latest):
                f = latest[sn]
                if f < pass_threshold * 0.4:
                    alarms.append({'strip': sn, 'force': round(f, 1), 'level': 'danger',
                                   'msg': f'条带{sn} 剥离力偏低({f:.1f}N)，疑似脱粘缺陷'})
                elif f < pass_threshold:
                    alarms.append({'strip': sn, 'force': round(f, 1), 'level': 'warning',
                                   'msg': f'条带{sn} 剥离力低于合格阈值({f:.1f}N)'})

            progress = round(min(100.0, cur_pos / max_travel * 100), 2) if max_travel else 0
            remaining_mm = max(0.0, max_travel - cur_pos)
            eta_s = round(remaining_mm / speed * 60, 1) if speed > 0 else 0

            json_response(self, {
                'test': test,
                'is_running': bool(test['sim_running']),
                'is_paused': test['status'] == 'paused',
                'position_mm': round(cur_pos, 2),
                'max_travel': max_travel,
                'progress': progress,
                'speed': speed,
                'eta_seconds': eta_s,
                'latest': latest_list,
                'series': series,
                'alarms': alarms[:8],
                'stats': {
                    'avg_force': avg_force,
                    'max_force': max_force,
                    'active_strips': active,
                    'strip_count': strip_count,
                }
            })
        except Exception as e:
            error_response(self, str(e), 500)
