from http.server import BaseHTTPRequestHandler
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from api._lib.db import query, execute_returning
from api._lib.auth import (
    verify_password, create_token, hash_password, get_user_from_request,
    can_modify, WRITE_AUTH_CODE,
)
from api._lib.db import execute
from api._lib.response import json_response, error_response, options_response, get_body, get_query_params
from api._lib import audit


class handler(BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        options_response(self)

    def do_GET(self):
        params = get_query_params(self)
        action = params.get('action', 'me')
        if action == 'me':
            self._me()
        else:
            error_response(self, 'Unknown action')

    def do_POST(self):
        params = get_query_params(self)
        action = params.get('action', 'login')
        if action == 'login':
            self._login()
        elif action == 'register':
            self._register()
        elif action == 'change_password':
            self._change_password()
        elif action == 'apply_auth_code':
            self._apply_auth_code()
        else:
            error_response(self, 'Unknown action')

    def _client_ip(self):
        return self.headers.get('X-Forwarded-For', self.client_address[0] if self.client_address else '')

    def _login(self):
        try:
            body = get_body(self)
            username = body.get('username', '').strip()
            password = body.get('password', '')

            if not username or not password:
                error_response(self, '用户名和密码不能为空')
                return

            user = query(
                "SELECT id, username, password_hash, role, status, auth_code FROM users WHERE username = %s",
                (username,), fetchone=True
            )
            if not user:
                error_response(self, '用户名或密码错误', 401)
                return
            if not user['status']:
                error_response(self, '账号已被禁用', 403)
                return
            if not verify_password(password, user['password_hash']):
                error_response(self, '用户名或密码错误', 401)
                return

            token = create_token(user['id'], user['username'], user['role'])
            has_write = user['role'] == 'admin' or user.get('auth_code') == WRITE_AUTH_CODE
            audit.log({'user_id': user['id'], 'username': user['username']},
                      'login', 'auth', user['id'], {'username': username}, self._client_ip())

            json_response(self, {
                'token': token,
                'user': {
                    'id': user['id'], 'username': user['username'],
                    'role': user['role'], 'has_write_access': has_write,
                }
            })
        except Exception as e:
            error_response(self, str(e), 500)

    def _register(self):
        try:
            body = get_body(self)
            username = body.get('username', '').strip()
            password = body.get('password', '')
            phone = body.get('phone', '').strip() or None
            auth_code = body.get('auth_code', '').strip() or None

            if not username or not password:
                error_response(self, '用户名和密码不能为空')
                return
            if len(username) < 2 or len(username) > 50:
                error_response(self, '用户名长度需为2-50个字符')
                return
            if len(password) < 3:
                error_response(self, '密码长度不能少于3个字符')
                return

            existing = query("SELECT id FROM users WHERE username = %s", (username,), fetchone=True)
            if existing:
                error_response(self, '用户名已存在')
                return

            user = execute_returning(
                """INSERT INTO users (username, password_hash, role, phone, auth_code)
                   VALUES (%s, %s, 'user', %s, %s)
                   RETURNING id, username, role, auth_code""",
                (username, hash_password(password), phone, auth_code)
            )
            token = create_token(user['id'], user['username'], user['role'])
            has_write = user.get('auth_code') == WRITE_AUTH_CODE
            audit.log({'user_id': user['id'], 'username': user['username']},
                      'register', 'auth', user['id'], {'username': username}, self._client_ip())

            json_response(self, {
                'token': token,
                'user': {
                    'id': user['id'], 'username': user['username'],
                    'role': user['role'], 'has_write_access': has_write,
                }
            }, 201)
        except Exception as e:
            error_response(self, str(e), 500)

    def _change_password(self):
        try:
            payload = get_user_from_request(self.headers)
            if payload.get('guest'):
                error_response(self, '访客身份不可修改密码', 403)
                return
            body = get_body(self)
            old_pw = body.get('old_password', '')
            new_pw = body.get('new_password', '')
            if len(new_pw) < 3:
                error_response(self, '新密码长度不能少于3个字符')
                return
            user = query("SELECT id, username, password_hash FROM users WHERE id = %s",
                         (payload['user_id'],), fetchone=True)
            if not user:
                error_response(self, '用户不存在', 404)
                return
            if not verify_password(old_pw, user['password_hash']):
                error_response(self, '原密码错误', 401)
                return
            execute("UPDATE users SET password_hash = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s",
                    (hash_password(new_pw), user['id']))
            audit.log({'user_id': user['id'], 'username': user['username']},
                      'change_password', 'user', user['id'], {}, self._client_ip())
            json_response(self, {'message': '密码修改成功'})
        except Exception as e:
            error_response(self, str(e), 500)

    def _apply_auth_code(self):
        try:
            payload = get_user_from_request(self.headers)
            if payload.get('guest'):
                error_response(self, '访客身份不可申请授权码', 403)
                return
            body = get_body(self)
            code = body.get('auth_code', '').strip()
            if not code:
                error_response(self, '请输入授权码')
                return
            user = query("SELECT id, username, role FROM users WHERE id = %s",
                         (payload['user_id'],), fetchone=True)
            if not user:
                error_response(self, '用户不存在', 404)
                return
            execute("UPDATE users SET auth_code = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s",
                    (code, user['id']))
            has_write = user['role'] == 'admin' or code == WRITE_AUTH_CODE
            audit.log({'user_id': user['id'], 'username': user['username']},
                      'apply_auth_code', 'user', user['id'], {'granted': has_write}, self._client_ip())
            if not has_write:
                json_response(self, {'message': '授权码无效或未授予写入权限', 'has_write_access': False})
                return
            token = create_token(user['id'], user['username'], user['role'])
            json_response(self, {
                'message': '授权成功，已获得写入权限', 'has_write_access': True, 'token': token,
                'user': {'id': user['id'], 'username': user['username'],
                         'role': user['role'], 'has_write_access': True},
            })
        except Exception as e:
            error_response(self, str(e), 500)

    def _me(self):
        try:
            payload = get_user_from_request(self.headers)
            if payload.get('guest'):
                json_response(self, {
                    'user': {
                        'id': payload['user_id'], 'username': '游客', 'phone': None,
                        'role': 'guest', 'is_active': True, 'has_write_access': False,
                        'guest': True, 'created_at': None,
                    }
                })
                return

            user = query(
                "SELECT id, username, phone, role, auth_code, status, created_at FROM users WHERE id = %s",
                (payload['user_id'],), fetchone=True
            )
            if not user:
                error_response(self, '用户不存在', 404)
                return

            has_write = can_modify(payload)
            created_at = user['created_at']
            if hasattr(created_at, 'isoformat'):
                created_at = created_at.isoformat()

            json_response(self, {
                'user': {
                    'id': user['id'], 'username': user['username'], 'phone': user['phone'],
                    'role': user['role'], 'is_active': bool(user['status']),
                    'has_write_access': has_write, 'created_at': created_at,
                }
            })
        except Exception as e:
            error_response(self, str(e), 500)
