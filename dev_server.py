"""本地开发/测试服务器 (演示模式, SQLite)。

将 /api/<name> 路由到 api/<name>.py 中的 BaseHTTPRequestHandler 子类 `handler`，
并将其它路径作为 public/ 下的静态文件提供，复现 Vercel Serverless 的运行方式。

用法:
    python dev_server.py [--port 8000]
环境:
    未设置 DATABASE_URL 时自动使用 SQLite 演示库 (见 api/_lib/db.py)。
"""
import argparse
import importlib
import mimetypes
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
PUBLIC = os.path.join(ROOT, 'public')
sys.path.insert(0, ROOT)

_handler_cache = {}


def _load_handler(name):
    if name in _handler_cache:
        return _handler_cache[name]
    try:
        mod = importlib.import_module(f'api.{name}')
    except ModuleNotFoundError:
        return None
    cls = getattr(mod, 'handler', None)
    _handler_cache[name] = cls
    return cls


# 在 BaseHTTPRequestHandler 实例间转移的属性
_PASS_ATTRS = ['wfile', 'rfile', 'headers', 'path', 'client_address', 'server',
               'connection', 'request_version', 'command', 'requestline',
               'raw_requestline', 'close_connection']


class DevHandler(BaseHTTPRequestHandler):
    server_version = 'PeelingDev/2.0'
    # 使用 HTTP/1.0 (无 keep-alive)，使未带 Content-Length 的 API 响应以连接关闭终止
    protocol_version = 'HTTP/1.0'

    def log_message(self, fmt, *args):
        pass

    def _dispatch(self, method):
        raw = self.path
        api_path = raw.split('?', 1)[0]
        if api_path.startswith('/api/'):
            name = api_path[len('/api/'):].strip('/')
            cls = _load_handler(name)
            if cls is None:
                self._send_text(404, f'API not found: {name}')
                return
            target = cls.__new__(cls)
            for attr in _PASS_ATTRS:
                if hasattr(self, attr):
                    setattr(target, attr, getattr(self, attr))
            target.log_request = lambda *a, **k: None
            target.log_message = lambda *a, **k: None
            fn = getattr(target, f'do_{method}', None)
            if fn is None:
                self._send_text(405, 'Method Not Allowed')
                return
            try:
                fn()
            except Exception as e:
                import traceback
                traceback.print_exc()
                try:
                    self._send_text(500, f'Server error: {e}')
                except Exception:
                    pass
            return
        if method == 'GET':
            self._serve_static(api_path)
        else:
            self._send_text(405, 'Method Not Allowed')

    def _serve_static(self, path):
        if path == '/' or path == '':
            path = '/index.html'
        rel = path.lstrip('/')
        full = os.path.normpath(os.path.join(PUBLIC, rel))
        if not full.startswith(PUBLIC):
            self._send_text(403, 'Forbidden')
            return
        if not os.path.isfile(full):
            # SPA 友好: 未知路径回退到 404 页或 index
            fallback = os.path.join(PUBLIC, '404.html')
            if os.path.isfile(fallback):
                with open(fallback, 'rb') as fh:
                    body = fh.read()
                self.send_response(404)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self._send_text(404, 'Not Found')
            return
        ctype = mimetypes.guess_type(full)[0] or 'application/octet-stream'
        if ctype.startswith('text/') or ctype in ('application/javascript', 'application/json'):
            ctype += '; charset=utf-8'
        with open(full, 'rb') as fh:
            body = fh.read()
        self.send_response(200)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_text(self, status, text):
        body = text.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._dispatch('GET')

    def do_POST(self):
        self._dispatch('POST')

    def do_PUT(self):
        self._dispatch('PUT')

    def do_DELETE(self):
        self._dispatch('DELETE')

    def do_OPTIONS(self):
        self._dispatch('OPTIONS')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--host', default='127.0.0.1')
    args = parser.parse_args()

    os.environ.setdefault('SQLITE_PATH', os.path.join(ROOT, '.peeling_dev.db'))
    server = ThreadingHTTPServer((args.host, args.port), DevHandler)
    print(f'演示服务器已启动: http://{args.host}:{args.port}  (SQLite: {os.environ["SQLITE_PATH"]})')
    print('按 Ctrl+C 停止')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n服务器已停止')
        server.shutdown()


if __name__ == '__main__':
    main()
