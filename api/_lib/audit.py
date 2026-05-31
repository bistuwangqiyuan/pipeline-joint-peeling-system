"""审计日志写入 (论文 3.2.8 / 5.10)。

凡经过 API 层的写操作均应调用 log()，形成
"请求—鉴权—执行—留痕" 的闭环。写入失败不影响主流程。
"""
import json

from .db import execute


def log(payload, action, resource_type=None, resource_id=None, details=None, ip=None):
    try:
        if isinstance(details, (dict, list)):
            details = json.dumps(details, ensure_ascii=False)
        user_id = payload.get('user_id') if payload else None
        username = payload.get('username') if payload else None
        execute(
            """INSERT INTO audit_log (user_id, username, action, resource_type, resource_id, details, ip_address)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (user_id, username, action, resource_type, resource_id, details, ip)
        )
    except Exception:
        pass
