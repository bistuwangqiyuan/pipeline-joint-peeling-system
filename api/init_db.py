from http.server import BaseHTTPRequestHandler
import json
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from api._lib.db import get_connection, USE_SQLITE
from api._lib.auth import hash_password
from api._lib import schema as schema_mod


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        return self._init()

    def do_POST(self):
        return self._init()

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
        self.end_headers()

    def _init(self):
        if USE_SQLITE:
            try:
                _ = get_connection()
                _.close()
                self._json({
                    'message': '演示模式 - SQLite 数据库已自动初始化',
                    'status': 'demo_initialized',
                    'mode': 'demo',
                    'note': '当前运行于演示模式（未配置 DATABASE_URL），数据存储于临时 SQLite 数据库。设置 DATABASE_URL 环境变量可切换至 PostgreSQL 生产模式。'
                })
            except Exception as e:
                self._json({'error': str(e), 'mode': 'demo'}, 500)
            return

        conn = get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT EXISTS(SELECT FROM information_schema.tables WHERE table_name = 'users')")
                exists = cur.fetchone()[0]

            if exists:
                with conn.cursor() as cur:
                    cur.execute("SELECT COUNT(*) FROM users")
                    count = cur.fetchone()[0]
                if count > 0:
                    self._json({'message': '数据库已初始化', 'status': 'already_initialized', 'mode': 'production'})
                    return

            with conn.cursor() as cur:
                cur.execute(schema_mod.SCHEMA_SQL)
                conn.commit()

            with conn.cursor() as cur:
                for username, pwd, role, phone, auth_code in schema_mod.DEFAULT_USERS:
                    cur.execute(
                        """INSERT INTO users (username, password_hash, role, phone, auth_code)
                           VALUES (%s, %s, %s, %s, %s) ON CONFLICT (username) DO NOTHING""",
                        (username, hash_password(pwd), role, phone, auth_code)
                    )
                for key, value, group, desc in schema_mod.DEFAULT_SETTINGS:
                    cur.execute(
                        """INSERT INTO settings (skey, svalue, sgroup, description)
                           VALUES (%s, %s, %s, %s) ON CONFLICT (skey) DO NOTHING""",
                        (key, value, group, desc)
                    )
                for name, desc, pipe_spec, sample_type, responsible, location, status in schema_mod.DEMO_PROJECTS:
                    cur.execute(
                        """INSERT INTO projects
                           (name, description, pipe_spec, sample_type, responsible, location, status, created_by)
                           SELECT %s,%s,%s,%s,%s,%s,%s,1
                           WHERE NOT EXISTS (SELECT 1 FROM projects WHERE name = %s)""",
                        (name, desc, pipe_spec, sample_type, responsible, location, status, name)
                    )
                conn.commit()

            self._json({'message': '数据库初始化成功', 'status': 'initialized', 'mode': 'production'})
        except Exception as e:
            conn.rollback()
            self._json({'error': str(e)}, 500)
        finally:
            conn.close()

    def _json(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))
