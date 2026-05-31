import os
import re
import sqlite3
import json
import tempfile

DATABASE_URL = os.environ.get('DATABASE_URL')
USE_SQLITE = not DATABASE_URL

_sqlite_initialized = False
# 跨平台可写路径 (Linux /tmp, Windows %TEMP%)，可用 SQLITE_PATH 覆盖
_SQLITE_PATH = os.environ.get(
    'SQLITE_PATH', os.path.join(tempfile.gettempdir(), 'peeling_v2.db')
)

if not USE_SQLITE:
    import psycopg2
    import psycopg2.extras


def _translate_pg_to_sqlite(sql):
    s = sql
    s = re.sub(r'%s', '?', s)
    s = re.sub(r'ILIKE', 'LIKE', s, flags=re.IGNORECASE)
    s = re.sub(r'::numeric', '', s)
    s = re.sub(r'::text', '', s)
    s = re.sub(r'JSONB', 'TEXT', s, flags=re.IGNORECASE)
    s = re.sub(r'TIMESTAMP WITH TIME ZONE', 'TIMESTAMP', s, flags=re.IGNORECASE)
    s = re.sub(r'BIGSERIAL', 'INTEGER', s, flags=re.IGNORECASE)
    s = re.sub(r'(?<!\w)SERIAL(?!\w)', 'INTEGER', s, flags=re.IGNORECASE)
    s = re.sub(r'DECIMAL\([^)]+\)', 'REAL', s, flags=re.IGNORECASE)
    s = re.sub(r'VARCHAR\(\d+\)', 'TEXT', s, flags=re.IGNORECASE)
    s = re.sub(r'SMALLINT', 'INTEGER', s, flags=re.IGNORECASE)
    s = re.sub(r'BOOLEAN', 'INTEGER', s, flags=re.IGNORECASE)
    s = re.sub(r'ON CONFLICT \((\w+)\) DO NOTHING', r'ON CONFLICT(\1) DO NOTHING', s)
    s = re.sub(r'DEFAULT TRUE', 'DEFAULT 1', s, flags=re.IGNORECASE)
    s = re.sub(r'DEFAULT FALSE', 'DEFAULT 0', s, flags=re.IGNORECASE)
    s = re.sub(r"SELECT EXISTS\(SELECT FROM information_schema\.tables WHERE table_name = '\w+'\)",
               "SELECT 1", s)
    return s


def _dict_factory(cursor, row):
    fields = [column[0] for column in cursor.description]
    return {key: value for key, value in zip(fields, row)}


def _init_sqlite_if_needed():
    global _sqlite_initialized
    if _sqlite_initialized:
        return
    if os.path.exists(_SQLITE_PATH):
        conn = sqlite3.connect(_SQLITE_PATH)
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
        if cur.fetchone():
            conn.close()
            _sqlite_initialized = True
            return
        conn.close()

    _create_sqlite_schema()
    _sqlite_initialized = True


def _create_sqlite_schema():
    from .auth import hash_password
    from . import schema as schema_mod

    conn = sqlite3.connect(_SQLITE_PATH)
    cur = conn.cursor()

    cur.executescript(_translate_pg_to_sqlite(schema_mod.SCHEMA_SQL))

    for username, pwd, role, phone, auth_code in schema_mod.DEFAULT_USERS:
        cur.execute(
            "INSERT OR IGNORE INTO users (username, password_hash, role, phone, auth_code) VALUES (?,?,?,?,?)",
            (username, hash_password(pwd), role, phone, auth_code)
        )

    for key, value, group, desc in schema_mod.DEFAULT_SETTINGS:
        cur.execute(
            "INSERT OR IGNORE INTO settings (skey, svalue, sgroup, description) VALUES (?,?,?,?)",
            (key, value, group, desc)
        )

    for name, desc, pipe_spec, sample_type, responsible, location, status in schema_mod.DEMO_PROJECTS:
        cur.execute(
            """INSERT INTO projects
               (name, description, pipe_spec, sample_type, responsible, location, status, created_by)
               SELECT ?,?,?,?,?,?,?,1
               WHERE NOT EXISTS (SELECT 1 FROM projects WHERE name = ?)""",
            (name, desc, pipe_spec, sample_type, responsible, location, status, name)
        )

    conn.commit()
    conn.close()


def get_connection():
    if USE_SQLITE:
        _init_sqlite_if_needed()
        conn = sqlite3.connect(_SQLITE_PATH)
        conn.row_factory = _dict_factory
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
        return conn
    else:
        if not DATABASE_URL:
            raise Exception('DATABASE_URL environment variable is not set')
        conn = psycopg2.connect(DATABASE_URL, sslmode='require')
        return conn


def _adapt_params(params):
    if params is None:
        return None
    if USE_SQLITE:
        adapted = []
        for p in params:
            if isinstance(p, dict):
                adapted.append(json.dumps(p, ensure_ascii=False))
            elif isinstance(p, bool):
                adapted.append(1 if p else 0)
            else:
                adapted.append(p)
        return tuple(adapted)
    return params


def query(sql, params=None, fetchone=False, fetchall=False):
    conn = get_connection()
    try:
        if USE_SQLITE:
            translated = _translate_pg_to_sqlite(sql)
            cur = conn.cursor()
            cur.execute(translated, _adapt_params(params) or ())
            if fetchone:
                result = cur.fetchone()
            elif fetchall:
                result = cur.fetchall()
            else:
                result = None
            conn.commit()
            return result
        else:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(sql, params)
                if fetchone:
                    result = cur.fetchone()
                elif fetchall:
                    result = cur.fetchall()
                else:
                    result = None
                conn.commit()
                return result
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def execute(sql, params=None):
    conn = get_connection()
    try:
        if USE_SQLITE:
            translated = _translate_pg_to_sqlite(sql)
            cur = conn.cursor()
            cur.execute(translated, _adapt_params(params) or ())
            conn.commit()
            return cur.rowcount
        else:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                conn.commit()
                try:
                    return cur.rowcount
                except Exception:
                    return 0
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def execute_many(sql, params_list):
    conn = get_connection()
    try:
        if USE_SQLITE:
            translated = _translate_pg_to_sqlite(sql)
            cur = conn.cursor()
            adapted = [_adapt_params(p) for p in params_list]
            cur.executemany(translated, adapted)
            conn.commit()
            return cur.rowcount
        else:
            with conn.cursor() as cur:
                cur.executemany(sql, params_list)
                conn.commit()
                return cur.rowcount
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def execute_returning(sql, params=None):
    conn = get_connection()
    try:
        if USE_SQLITE:
            translated = _translate_pg_to_sqlite(sql)
            returning_match = re.search(r'RETURNING\s+(.+)$', translated, re.IGNORECASE)
            if returning_match:
                base_sql = translated[:returning_match.start()].strip()
                table_match = re.search(r'INSERT\s+INTO\s+(\w+)', base_sql, re.IGNORECASE)
                table_name = table_match.group(1) if table_match else 'unknown'

                cur = conn.cursor()
                cur.execute(base_sql, _adapt_params(params) or ())
                last_id = cur.lastrowid
                conn.commit()

                returning_cols = returning_match.group(1).strip()
                if returning_cols == '*':
                    cur.execute(f"SELECT * FROM {table_name} WHERE id = ?", (last_id,))
                else:
                    cur.execute(f"SELECT {returning_cols} FROM {table_name} WHERE id = ?", (last_id,))
                result = cur.fetchone()
                return result
            else:
                cur = conn.cursor()
                cur.execute(translated, _adapt_params(params) or ())
                conn.commit()
                return None
        else:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(sql, params)
                result = cur.fetchone()
                conn.commit()
                return result
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def is_demo_mode():
    return USE_SQLITE
