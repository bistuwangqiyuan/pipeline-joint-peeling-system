from http.server import BaseHTTPRequestHandler
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from api._lib.db import query, execute
from api._lib.auth import get_user_from_request, require_write
from api._lib.response import json_response, error_response, options_response, get_body
from api._lib import audit


GROUP_LABELS = {
    'basic': '基础参数',
    'alarm': '报警阈值',
    'report': '报告模板',
    'backup': '备份策略',
}


class handler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        options_response(self)

    def _ip(self):
        return self.headers.get('X-Forwarded-For', self.client_address[0] if self.client_address else '')

    def do_GET(self):
        try:
            settings = query(
                "SELECT skey, svalue, sgroup, description, updated_at FROM settings ORDER BY sgroup, id",
                fetchall=True
            )
            groups = {}
            for s in settings:
                g = s['sgroup']
                groups.setdefault(g, {'group': g, 'label': GROUP_LABELS.get(g, g), 'items': []})
                groups[g]['items'].append(s)
            settings_map = {s['skey']: s['svalue'] for s in settings}
            json_response(self, {
                'settings': settings,
                'groups': list(groups.values()),
                'settings_map': settings_map,
            })
        except Exception as e:
            error_response(self, str(e), 500)

    def do_PUT(self):
        try:
            payload = get_user_from_request(self.headers)
            if not require_write(self, payload):
                return
            body = get_body(self)
            updates = body.get('settings', {})
            if not updates:
                error_response(self, '没有要更新的设置')
                return
            for key, value in updates.items():
                execute(
                    """UPDATE settings SET svalue = %s, updated_by = %s, updated_at = CURRENT_TIMESTAMP
                       WHERE skey = %s""",
                    (str(value), payload['user_id'], key)
                )
            audit.log(payload, 'update_settings', 'settings', None, updates, self._ip())
            settings = query("SELECT skey, svalue, sgroup, description FROM settings ORDER BY sgroup, id",
                             fetchall=True)
            json_response(self, {'settings': settings, 'message': '设置已更新'})
        except Exception as e:
            error_response(self, str(e), 500)
