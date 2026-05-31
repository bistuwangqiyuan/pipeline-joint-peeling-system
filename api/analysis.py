from http.server import BaseHTTPRequestHandler
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from api._lib.db import query
from api._lib.response import json_response, error_response, options_response, get_query_params


def _threshold():
    try:
        r = query("SELECT svalue FROM settings WHERE skey = 'pass_threshold'", fetchone=True)
        return float(r['svalue']) if r and r['svalue'] else 70.0
    except Exception:
        return 70.0


class handler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        options_response(self)

    def do_GET(self):
        try:
            params = get_query_params(self)
            action = params.get('action', 'overview')
            th = _threshold()

            if action == 'overview':
                projects = query("SELECT COUNT(*) as c FROM projects", fetchone=True)['c']
                tests = query("SELECT COUNT(*) as c FROM tests", fetchone=True)['c']
                by_status = query("SELECT status, COUNT(*) as c FROM tests GROUP BY status", fetchall=True)
                agg = query(
                    f"""SELECT COUNT(*) as points,
                           ROUND(AVG(force_n), 2) as avg_force,
                           ROUND(MAX(force_n), 2) as max_force,
                           SUM(CASE WHEN force_n >= {th} THEN 1 ELSE 0 END) as pass_points
                        FROM data_points""", fetchone=True
                ) or {}
                points = agg.get('points') or 0
                pass_points = agg.get('pass_points') or 0
                json_response(self, {
                    'projects': projects, 'tests': tests,
                    'by_status': by_status,
                    'total_points': points,
                    'avg_force': agg.get('avg_force') or 0,
                    'max_force': agg.get('max_force') or 0,
                    'pass_rate': round(pass_points / points * 100, 1) if points else 0,
                    'pass_threshold': th,
                })

            elif action == 'trend':
                project_id = params.get('project_id')
                where, wp = ["d.test_id = t.id"], []
                if project_id:
                    where.append("t.project_id = %s")
                    wp.append(project_id)
                rows = query(
                    f"""SELECT t.id, t.sample_no, t.created_at,
                           ROUND(AVG(d.force_n), 2) as avg_force,
                           ROUND(MAX(d.force_n), 2) as max_force
                        FROM tests t JOIN data_points d ON {' AND '.join(where)}
                        GROUP BY t.id, t.sample_no, t.created_at
                        ORDER BY t.created_at ASC LIMIT 100""",
                    wp, fetchall=True
                )
                json_response(self, {'trend': rows})

            elif action == 'compare':
                rows = query(
                    """SELECT t.pipe_spec,
                           COUNT(DISTINCT t.id) as test_count,
                           ROUND(AVG(d.force_n), 2) as avg_force,
                           ROUND(MAX(d.force_n), 2) as max_force
                        FROM tests t JOIN data_points d ON d.test_id = t.id
                        GROUP BY t.pipe_spec ORDER BY t.pipe_spec""",
                    fetchall=True
                )
                json_response(self, {'compare': rows})

            elif action == 'passpie':
                agg = query(
                    f"""SELECT
                           SUM(CASE WHEN force_n >= {th} THEN 1 ELSE 0 END) as pass_points,
                           SUM(CASE WHEN force_n < {th} THEN 1 ELSE 0 END) as fail_points
                        FROM data_points""", fetchone=True
                ) or {}
                json_response(self, {
                    'pass_points': agg.get('pass_points') or 0,
                    'fail_points': agg.get('fail_points') or 0,
                    'pass_threshold': th,
                })

            elif action == 'histogram':
                test_id = params.get('test_id')
                where, wp = [], []
                if test_id:
                    where.append("test_id = %s")
                    wp.append(test_id)
                where_sql = " AND ".join(where) if where else "1=1"
                rows = query(
                    f"""SELECT CAST(force_n / 5 AS INTEGER) as bucket, COUNT(*) as count
                        FROM data_points WHERE {where_sql}
                        GROUP BY CAST(force_n / 5 AS INTEGER) ORDER BY bucket""",
                    wp, fetchall=True
                )
                bins = [{'x': int(r['bucket']) * 5 + 2.5, 'count': r['count']} for r in rows]
                json_response(self, {'histogram': bins, 'pass_threshold': th})
            else:
                error_response(self, f'未知分析: {action}')
        except Exception as e:
            error_response(self, str(e), 500)
