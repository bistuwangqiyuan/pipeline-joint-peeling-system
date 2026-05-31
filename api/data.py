from http.server import BaseHTTPRequestHandler
import csv
import io
import math
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from api._lib.db import query
from api._lib.auth import get_user_from_request
from api._lib.response import json_response, error_response, options_response, get_query_params
from api._lib.simulator import compute_strip_results, compute_summary


def _stats(values):
    n = len(values)
    if n == 0:
        return {'avg': 0, 'max': 0, 'min': 0, 'std': 0, 'count': 0}
    mean = sum(values) / n
    std = math.sqrt(sum((x - mean) ** 2 for x in values) / (n - 1)) if n > 1 else 0
    return {'avg': round(mean, 2), 'max': round(max(values), 2),
            'min': round(min(values), 2), 'std': round(std, 2), 'count': n}


def _histogram(values, bins=24, lo=0.0, hi=None):
    if not values:
        return []
    hi = hi if hi is not None else max(values)
    if hi <= lo:
        hi = lo + 1
    width = (hi - lo) / bins
    counts = [0] * bins
    for v in values:
        idx = int((v - lo) / width)
        idx = max(0, min(bins - 1, idx))
        counts[idx] += 1
    return [{'range_min': round(lo + i * width, 1),
             'range_max': round(lo + (i + 1) * width, 1),
             'count': counts[i]} for i in range(bins)]


class handler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        options_response(self)

    def do_GET(self):
        params = get_query_params(self)
        action = params.get('action', 'history')
        if action == 'history':
            self._history(params)
        elif action == 'analysis':
            self._analysis(params)
        elif action == 'export':
            self._export(params)
        else:
            error_response(self, 'Unknown action')

    def _history(self, params):
        try:
            test_id = params.get('test_id')
            if not test_id:
                error_response(self, '缺少试验ID')
                return
            strip_number = params.get('strip_number')
            page = int(params.get('page', '1'))
            per_page = int(params.get('per_page', '500'))
            offset = (page - 1) * per_page

            where, wp = ["test_id = %s"], [test_id]
            if strip_number:
                where.append("strip_number = %s")
                wp.append(strip_number)
            where_sql = " AND ".join(where)

            total = query(f"SELECT COUNT(*) as total FROM data_points WHERE {where_sql}",
                          wp, fetchone=True)['total']
            data = query(
                f"""SELECT strip_number, position_mm, force_n, speed, ts
                    FROM data_points WHERE {where_sql}
                    ORDER BY position_mm ASC, strip_number ASC LIMIT %s OFFSET %s""",
                wp + [per_page, offset], fetchall=True
            )
            json_response(self, {'data': data, 'total': total, 'page': page})
        except Exception as e:
            error_response(self, str(e), 500)

    def _analysis(self, params):
        try:
            test_id = params.get('test_id')
            if not test_id:
                error_response(self, '缺少试验ID')
                return
            test = query(
                """SELECT t.*, p.name as project_name FROM tests t
                   LEFT JOIN projects p ON t.project_id = p.id WHERE t.id = %s""",
                (test_id,), fetchone=True
            )
            if not test:
                error_response(self, '试验不存在', 404)
                return
            threshold = float(test.get('pass_threshold') or 70)

            rows = query(
                "SELECT strip_number, position_mm, force_n FROM data_points WHERE test_id = %s ORDER BY position_mm, strip_number",
                (test_id,), fetchall=True
            )
            all_forces = [float(r['force_n']) for r in rows]
            overall = _stats(all_forces)
            overall['pass_rate'] = round(
                len([f for f in all_forces if f >= threshold]) / len(all_forces) * 100, 1
            ) if all_forces else 0

            # 各条带曲线 (按位置, 下采样)
            by_strip = {}
            for r in rows:
                by_strip.setdefault(int(r['strip_number']), []).append(
                    [float(r['position_mm']), float(r['force_n'])])
            force_vs_position = []
            for sn in sorted(by_strip):
                pts = by_strip[sn]
                if len(pts) > 200:
                    stepn = len(pts) // 200 + 1
                    pts = pts[::stepn]
                force_vs_position.append({'strip_number': sn, 'points': pts})

            json_response(self, {
                'test': test,
                'strip_stats': compute_strip_results(test_id, threshold),
                'summary': compute_summary(test_id, threshold),
                'overall_stats': overall,
                'force_distribution': _histogram(all_forces, bins=24, lo=0,
                                                  hi=max(all_forces) if all_forces else 100),
                'force_vs_position': force_vs_position,
                'pass_threshold': threshold,
            })
        except Exception as e:
            error_response(self, str(e), 500)

    def _export(self, params):
        try:
            test_id = params.get('test_id')
            if not test_id:
                error_response(self, '缺少试验ID')
                return
            include_info = params.get('include_info', '1') == '1'
            test = query(
                """SELECT t.*, p.name as project_name FROM tests t
                   LEFT JOIN projects p ON t.project_id = p.id WHERE t.id = %s""",
                (test_id,), fetchone=True
            )
            data = query(
                "SELECT strip_number, position_mm, force_n, speed, ts FROM data_points WHERE test_id = %s ORDER BY position_mm, strip_number",
                (test_id,), fetchall=True
            )

            output = io.StringIO()
            writer = csv.writer(output)
            if include_info and test:
                def _ts(v):
                    return v.isoformat() if hasattr(v, 'isoformat') else (str(v) if v else '-')
                for r in [
                    ['# 管道补口剥离试验数据'],
                    [f'# 项目名称: {test.get("project_name", "-")}'],
                    [f'# 试样编号: {test.get("sample_no", "-")}'],
                    [f'# 操作员: {test.get("operator", "-")}'],
                    [f'# 管径规格: {test.get("pipe_spec", "-")}'],
                    [f'# 剥离速度: {test.get("peel_speed", "-")} mm/min'],
                    [f'# 最大行程: {test.get("max_travel", "-")} mm'],
                    [f'# 合格阈值: {test.get("pass_threshold", "-")} N'],
                    [f'# 环境温度: {test.get("ambient_temp", "-")} °C'],
                    [f'# 湿度: {test.get("humidity", "-")} %'],
                    [f'# 开始时间: {_ts(test.get("started_at"))}'],
                    [f'# 结束时间: {_ts(test.get("ended_at"))}'],
                    [f'# 试验状态: {test.get("status", "-")}'],
                    [f'# 数据记录数: {len(data)}'],
                    [],
                ]:
                    writer.writerow(r)

            writer.writerow(['条带编号', '剥离位移(mm)', '剥离力(N)', '速度(mm/min)', '时间戳'])
            for row in data:
                ts = row['ts']
                ts = ts.isoformat() if hasattr(ts, 'isoformat') else (ts or '')
                writer.writerow([row['strip_number'], row['position_mm'], row['force_n'], row['speed'], ts])

            content = output.getvalue()
            self.send_response(200)
            self.send_header('Content-Type', 'text/csv; charset=utf-8')
            self.send_header('Content-Disposition', f'attachment; filename=peeling_test_{test_id}.csv')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write('\ufeff'.encode('utf-8'))
            self.wfile.write(content.encode('utf-8'))
        except Exception as e:
            error_response(self, str(e), 500)
