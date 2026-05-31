import os
import jwt
import hashlib
import datetime
from functools import wraps

try:
    import bcrypt as _bcrypt
    _HAS_BCRYPT = True
except Exception:
    _HAS_BCRYPT = False


JWT_SECRET = os.environ.get('JWT_SECRET', 'pipeline-peeling-secret-key-2026')
JWT_ALGORITHM = 'HS256'
JWT_EXPIRY_HOURS = 24


def hash_password(password):
    """bcrypt 加盐哈希存储 (论文 2.2.6)。

    直接使用 bcrypt 库 (规避 passlib 在新版 bcrypt 上的自检 bug)。
    bcrypt 限制密码 ≤72 字节，超出部分截断。无 bcrypt 时退化为
    PBKDF2-SHA256 (仍为加盐哈希)，保证任何环境均可运行。
    """
    pw = password.encode('utf-8')[:72]
    if _HAS_BCRYPT:
        return _bcrypt.hashpw(pw, _bcrypt.gensalt()).decode('utf-8')
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac('sha256', pw, salt, 200000)
    return 'pbkdf2$' + salt.hex() + '$' + dk.hex()


def verify_password(password, hashed):
    if not hashed:
        return False
    pw = password.encode('utf-8')[:72]
    try:
        if hashed.startswith('pbkdf2$'):
            _, salt_hex, dk_hex = hashed.split('$')
            salt = bytes.fromhex(salt_hex)
            dk = hashlib.pbkdf2_hmac('sha256', pw, salt, 200000)
            return dk.hex() == dk_hex
        if _HAS_BCRYPT:
            return _bcrypt.checkpw(pw, hashed.encode('utf-8'))
    except Exception:
        return False
    return False


def create_token(user_id, username, role):
    payload = {
        'user_id': user_id,
        'username': username,
        'role': role,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=JWT_EXPIRY_HOURS),
        'iat': datetime.datetime.utcnow()
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token):
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None


# 写权限授权码 (论文 3.1: 凭授权码获得写权限)
WRITE_AUTH_CODE = os.environ.get('WRITE_AUTH_CODE', 'test12')


def get_guest_payload():
    """未登录访问时使用游客身份 (论文 3.1)：只读，不能修改任何数据。"""
    gid = int(os.environ.get('GUEST_USER_ID', '1'))
    return {
        'user_id': gid,
        'username': 'guest',
        'role': 'guest',
        'guest': True,
    }


def get_user_from_request(headers):
    """解析 JWT；无有效 Token 时回退为只读游客身份。"""
    auth_header = headers.get('Authorization', '') if headers else ''
    if auth_header.startswith('Bearer '):
        token = auth_header[7:]
        payload = decode_token(token)
        if payload:
            return payload
    return get_guest_payload()


def is_admin(user_payload):
    return bool(user_payload) and user_payload.get('role') == 'admin'


def can_modify(user_payload):
    """是否具备写权限：管理员，或持有效授权码的授权用户。"""
    if not user_payload:
        return False
    if user_payload.get('role') == 'admin':
        return True
    if user_payload.get('role') == 'guest':
        return False
    return _check_user_auth_code(user_payload.get('user_id'))


def _check_user_auth_code(user_id):
    from .db import query
    try:
        result = query(
            "SELECT auth_code FROM users WHERE id = %s",
            (user_id,),
            fetchone=True
        )
        if result and result.get('auth_code'):
            return result['auth_code'] == WRITE_AUTH_CODE
    except Exception:
        pass
    return False


def require_write(handler, payload):
    """写操作守卫：无权限时写 403 响应并返回 False。"""
    from .response import error_response
    if not payload:
        error_response(handler, '未授权访问', 401)
        return False
    if not can_modify(payload):
        error_response(handler, '无写入权限，请使用管理员账号或提交有效授权码', 403)
        return False
    return True


def require_admin(handler, payload):
    """管理员守卫：非管理员时写 403 响应并返回 False。"""
    from .response import error_response
    if not payload:
        error_response(handler, '未授权访问', 401)
        return False
    if not is_admin(payload):
        error_response(handler, '需要管理员权限', 403)
        return False
    return True
