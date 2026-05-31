from http.server import BaseHTTPRequestHandler
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from api._lib.db import query, execute_returning, execute
from api._lib.auth import get_user_from_request, require_write
from api._lib.response import json_response, error_response, options_response, get_body, get_query_params
from api._lib.simulator import compute_strip_results, compute_summary
from api._lib import audit


# 可创建/更新的试验字段
TEST_FIELDS = ['sample_no', 'operator', 'pipe_spec', 'joint_position', 'peel_speed',
               'max_travel', 'sample_rate', 'max_force', 'pass_threshold',
               'strip_count', 'strip_width', 'ambient_temp', 'humidity', 'status', 'notes']


class handler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        options_response(self)

    def _ip(self):
        return self.headers.get('X-Forwarded-For', self.client_address[0] if self.client_address else '')

    def do_GET(self):
        try:
            params = get_query_params(self)
            tid = params.get('id')
            if tid:
                test = query(
                    """SELECT t.*, p.name as project_name FROM tests t
                       LEFT JOIN projects p ON t.project_id = p.id WHERE t.id = %s""",
                    (tid,), fetchone=True
                )
                if not test:
                    error_response(self, '试验不存在', 404)
                    return
                threshold = float(test.get('pass_threshold') or 70)
                results = compute_strip_results(tid, threshold)
                summary = compute_summary(tid, threshold)
                json_response(self, {'test': test, 'results': results, 'summary': summary})
                return

            project_id = params.get('project_id')
            status_filter = params.get('status')
            page = int(params.get('page', '1'))
            per_page = int(params.get('per_page', '20'))
            offset = (page - 1) * per_page

            where, wp = [], []
            if project_id:
                where.append("t.project_id = %s")
                wp.append(project_id)
            if status_filter:
                where.append("t.status = %s")
                wp.append(status_filter)
            where_sql = " AND ".join(where) if where else "1=1"

            total = query(f"SELECT COUNT(*) as total FROM tests t WHERE {where_sql}",
                          wp, fetchone=True)['total']
            tests = query(
                f"""SELECT t.*, p.name as project_name, u.username as creator_name
                    FROM tests t
                    LEFT JOIN projects p ON t.project_id = p.id
                    LEFT JOIN users u ON t.created_by = u.id
                    WHERE {where_sql}
                    ORDER BY t.created_at DESC LIMIT %s OFFSET %s""",
                wp + [per_page, offset], fetchall=True
            )
            json_response(self, {'tests': tests, 'total': total, 'page': page, 'per_page': per_page})
        except Exception as e:
            error_response(self, str(e), 500)

    def do_POST(self):
        try:
            payload = get_user_from_request(self.headers)
            if not require_write(self, payload):
                return
            body = get_body(self)
            project_id = body.get('project_id')
            sample_no = (body.get('sample_no') or '').strip()
            if not project_id or not sample_no:
                error_response(self, '项目和试样编号不能为空')
                return

            speed = float(body.get('peel_speed', 10) or 10)
            if speed < 1 or speed > 100:
                error_response(self, '剥离速度需在 1–100 mm/min 范围内')
                return

            test = execute_returning(
                """INSERT INTO tests
                   (project_id, sample_no, operator, pipe_spec, joint_position, peel_speed,
                    max_travel, sample_rate, max_force, pass_threshold, strip_count, strip_width,
                    ambient_temp, humidity, notes, created_by)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                   RETURNING *""",
                (project_id, sample_no, body.get('operator', ''), body.get('pipe_spec', 'Φ1016'),
                 body.get('joint_position', ''), speed, body.get('max_travel', 2800),
                 body.get('sample_rate', 10), body.get('max_force', 1000),
                 body.get('pass_threshold', 70), body.get('strip_count', 30),
                 body.get('strip_width', 20), body.get('ambient_temp'), body.get('humidity'),
                 body.get('notes', ''), payload['user_id'])
            )
            audit.log(payload, 'create', 'test', test['id'], {'sample_no': sample_no}, self._ip())
            json_response(self, {'test': test}, 201)
        except Exception as e:
            error_response(self, str(e), 500)

    def do_PUT(self):
        try:
            payload = get_user_from_request(self.headers)
            if not require_write(self, payload):
                return
            params = get_query_params(self)
            tid = params.get('id')
            if not tid:
                error_response(self, '缺少试验ID')
                return
            body = get_body(self)
            fields, values = [], []
            for key in TEST_FIELDS:
                if key in body:
                    fields.append(f"{key} = %s")
                    values.append(body[key])
            if fields:
                values.append(tid)
                execute(f"UPDATE tests SET {', '.join(fields)} WHERE id = %s", values)
            test = query("SELECT * FROM tests WHERE id = %s", (tid,), fetchone=True)
            json_response(self, {'test': test})
        except Exception as e:
            error_response(self, str(e), 500)

    def do_DELETE(self):
        try:
            payload = get_user_from_request(self.headers)
            if not require_write(self, payload):
                return
            params = get_query_params(self)
            tid = params.get('id')
            if not tid:
                error_response(self, '缺少试验ID')
                return
            execute("DELETE FROM tests WHERE id = %s", (tid,))
            audit.log(payload, 'delete', 'test', int(tid), None, self._ip())
            json_response(self, {'message': '试验已删除'})
        except Exception as e:
            error_response(self, str(e), 500)
