from http.server import BaseHTTPRequestHandler
import json
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from api._lib.response import json_response, error_response, options_response, get_query_params

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_JSON = os.path.join(REPO_ROOT, 'analysis', 'out', 'web', 'dataset_web.json')

_cache = None


def _load():
    global _cache
    if _cache is None:
        with open(WEB_JSON, 'r', encoding='utf-8') as fh:
            _cache = json.load(fh)
    return _cache


class handler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        options_response(self)

    def do_GET(self):
        try:
            params = get_query_params(self)
            action = params.get('action', 'all')
            try:
                data = _load()
            except FileNotFoundError:
                error_response(self, '数据集复现文件未生成，请先运行 python -m analysis.web_export', 503)
                return

            if action == 'all':
                json_response(self, data)
            elif action in data:
                json_response(self, {action: data[action]})
            elif action == 'stats':
                json_response(self, data['stats'])
            elif action == 'calibration':
                json_response(self, data['calibration'])
            else:
                error_response(self, f'未知数据集查询: {action}')
        except Exception as e:
            error_response(self, str(e), 500)
