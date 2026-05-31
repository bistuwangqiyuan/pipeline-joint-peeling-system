from http.server import BaseHTTPRequestHandler
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from api._lib.db import query, execute_returning, execute
from api._lib.auth import get_user_from_request, require_write
from api._lib.response import json_response, error_response, options_response, get_body, get_query_params
from api._lib import audit


PROJECT_FIELDS = ['name', 'description', 'pipe_spec', 'sample_type',
                  'responsible', 'location', 'status']


class handler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        options_response(self)

    def _ip(self):
        return self.headers.get('X-Forwarded-For', self.client_address[0] if self.client_address else '')

    def do_GET(self):
        try:
            params = get_query_params(self)
            pid = params.get('id')

            if pid:
                project = query(
                    """SELECT p.*, u.username as creator_name
                       FROM projects p LEFT JOIN users u ON p.created_by = u.id
                       WHERE p.id = %s""",
                    (pid,), fetchone=True
                )
                if not project:
                    error_response(self, '项目不存在', 404)
                    return
                tests = query(
                    "SELECT * FROM tests WHERE project_id = %s ORDER BY created_at DESC",
                    (pid,), fetchall=True
                )
                stats = self._project_stats(pid)
                json_response(self, {'project': project, 'tests': tests, 'stats': stats})
                return

            status_filter = params.get('status')
            search = params.get('search', '')
            sort = params.get('sort', 'created_at')
            order = 'ASC' if params.get('order', 'desc').lower() == 'asc' else 'DESC'
            if sort not in ('created_at', 'name', 'status', 'responsible'):
                sort = 'created_at'
            page = int(params.get('page', '1'))
            per_page = int(params.get('per_page', '20'))
            offset = (page - 1) * per_page

            where, wp = [], []
            if status_filter:
                where.append("p.status = %s")
                wp.append(status_filter)
            if search:
                where.append("(p.name ILIKE %s OR p.location ILIKE %s OR p.responsible ILIKE %s)")
                wp.extend([f'%{search}%', f'%{search}%', f'%{search}%'])
            where_sql = " AND ".join(where) if where else "1=1"

            total = query(f"SELECT COUNT(*) as total FROM projects p WHERE {where_sql}",
                          wp, fetchone=True)['total']
            projects = query(
                f"""SELECT p.*, u.username as creator_name,
                       (SELECT COUNT(*) FROM tests t WHERE t.project_id = p.id) as test_count
                    FROM projects p LEFT JOIN users u ON p.created_by = u.id
                    WHERE {where_sql}
                    ORDER BY p.{sort} {order} LIMIT %s OFFSET %s""",
                wp + [per_page, offset], fetchall=True
            )
            json_response(self, {'projects': projects, 'total': total, 'page': page, 'per_page': per_page})
        except Exception as e:
            error_response(self, str(e), 500)

    def _project_stats(self, pid):
        agg = query(
            """SELECT COUNT(DISTINCT t.id) as test_count,
                      ROUND(AVG(d.force_n), 2) as avg_force,
                      ROUND(MAX(d.force_n), 2) as max_force,
                      ROUND(MIN(d.force_n), 2) as min_force
               FROM tests t LEFT JOIN data_points d ON d.test_id = t.id
               WHERE t.project_id = %s""",
            (pid,), fetchone=True
        ) or {}
        completed = query(
            "SELECT COUNT(*) as c FROM tests WHERE project_id = %s AND status = 'completed'",
            (pid,), fetchone=True
        )['c']
        return {
            'test_count': agg.get('test_count') or 0,
            'completed': completed,
            'avg_force': agg.get('avg_force') or 0,
            'max_force': agg.get('max_force') or 0,
            'min_force': agg.get('min_force') or 0,
        }

    def do_POST(self):
        try:
            payload = get_user_from_request(self.headers)
            if not require_write(self, payload):
                return
            body = get_body(self)
            name = body.get('name', '').strip()
            if not name:
                error_response(self, '项目名称不能为空')
                return
            project = execute_returning(
                """INSERT INTO projects (name, description, pipe_spec, sample_type,
                       responsible, location, status, created_by)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING *""",
                (name, body.get('description', ''), body.get('pipe_spec', 'Φ1016'),
                 body.get('sample_type', 'pipe'), body.get('responsible', ''),
                 body.get('location', ''), body.get('status', 'created'), payload['user_id'])
            )
            audit.log(payload, 'create', 'project', project['id'], {'name': name}, self._ip())
            json_response(self, {'project': project}, 201)
        except Exception as e:
            error_response(self, str(e), 500)

    def do_PUT(self):
        try:
            payload = get_user_from_request(self.headers)
            if not require_write(self, payload):
                return
            params = get_query_params(self)
            pid = params.get('id')
            if not pid:
                error_response(self, '缺少项目ID')
                return
            body = get_body(self)
            fields, values = [], []
            for key in PROJECT_FIELDS:
                if key in body:
                    fields.append(f"{key} = %s")
                    values.append(body[key])
            if not fields:
                error_response(self, '没有要更新的字段')
                return
            fields.append("updated_at = CURRENT_TIMESTAMP")
            values.append(pid)
            execute(f"UPDATE projects SET {', '.join(fields)} WHERE id = %s", values)
            audit.log(payload, 'update', 'project', int(pid), {k: body[k] for k in body if k in PROJECT_FIELDS}, self._ip())
            project = query("SELECT * FROM projects WHERE id = %s", (pid,), fetchone=True)
            json_response(self, {'project': project})
        except Exception as e:
            error_response(self, str(e), 500)

    def do_DELETE(self):
        try:
            payload = get_user_from_request(self.headers)
            if not require_write(self, payload):
                return
            params = get_query_params(self)
            pid = params.get('id')
            if not pid:
                error_response(self, '缺少项目ID')
                return
            execute("DELETE FROM projects WHERE id = %s", (pid,))
            audit.log(payload, 'delete', 'project', int(pid), None, self._ip())
            json_response(self, {'message': '项目已删除'})
        except Exception as e:
            error_response(self, str(e), 500)
