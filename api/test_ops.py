from http.server import BaseHTTPRequestHandler
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from api._lib.db import query, execute
from api._lib.auth import get_user_from_request, require_write
from api._lib.response import json_response, error_response, options_response, get_body
from api._lib.simulator import new_seed
from api._lib import audit


class handler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        options_response(self)

    def _ip(self):
        return self.headers.get('X-Forwarded-For', self.client_address[0] if self.client_address else '')

    def do_POST(self):
        try:
            payload = get_user_from_request(self.headers)
            if not require_write(self, payload):
                return

            body = get_body(self)
            test_id = body.get('test_id')
            action = body.get('action', 'start')
            if not test_id:
                error_response(self, '缺少试验ID')
                return

            test = query("SELECT * FROM tests WHERE id = %s", (test_id,), fetchone=True)
            if not test:
                error_response(self, '试验不存在', 404)
                return

            if action == 'start':
                if test['status'] == 'running':
                    error_response(self, '试验已在运行中')
                    return
                if test['status'] == 'paused':
                    execute("UPDATE tests SET status = 'running', sim_running = TRUE WHERE id = %s", (test_id,))
                else:
                    execute("DELETE FROM data_points WHERE test_id = %s", (test_id,))
                    execute(
                        """UPDATE tests SET status = 'running', sim_running = TRUE,
                           current_position = 0, sim_seed = %s, abort_reason = NULL,
                           started_at = CURRENT_TIMESTAMP, ended_at = NULL WHERE id = %s""",
                        (new_seed(), test_id)
                    )
                    execute("UPDATE projects SET status = 'in_progress', updated_at = CURRENT_TIMESTAMP WHERE id = %s",
                            (test['project_id'],))
                audit.log(payload, 'start_test', 'test', int(test_id), None, self._ip())
                json_response(self, {'message': '试验已启动', 'status': 'running'})

            elif action == 'pause':
                if test['status'] != 'running':
                    error_response(self, '只有运行中的试验可以暂停')
                    return
                execute("UPDATE tests SET status = 'paused', sim_running = FALSE WHERE id = %s", (test_id,))
                audit.log(payload, 'pause_test', 'test', int(test_id), None, self._ip())
                json_response(self, {'message': '试验已暂停', 'status': 'paused'})

            elif action == 'resume':
                if test['status'] != 'paused':
                    error_response(self, '只有暂停的试验可以恢复')
                    return
                execute("UPDATE tests SET status = 'running', sim_running = TRUE WHERE id = %s", (test_id,))
                audit.log(payload, 'resume_test', 'test', int(test_id), None, self._ip())
                json_response(self, {'message': '试验已恢复', 'status': 'running'})

            elif action == 'stop':
                execute("""UPDATE tests SET status = 'completed', sim_running = FALSE,
                           ended_at = CURRENT_TIMESTAMP WHERE id = %s""", (test_id,))
                audit.log(payload, 'stop_test', 'test', int(test_id), None, self._ip())
                json_response(self, {'message': '试验已停止', 'status': 'completed'})

            elif action in ('abort', 'emergency'):
                reason = body.get('reason') or ('急停' if action == 'emergency' else '人工中止')
                execute("""UPDATE tests SET status = 'aborted', sim_running = FALSE,
                           abort_reason = %s, ended_at = CURRENT_TIMESTAMP WHERE id = %s""",
                        (reason, test_id))
                audit.log(payload, 'emergency_stop' if action == 'emergency' else 'abort_test',
                          'test', int(test_id), {'reason': reason}, self._ip())
                json_response(self, {'message': '已急停，所有设备停止运动', 'status': 'aborted'})
            else:
                error_response(self, f'未知操作: {action}')
        except Exception as e:
            error_response(self, str(e), 500)
