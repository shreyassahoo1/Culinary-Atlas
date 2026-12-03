"""MySQL access. The app connects with the least-privilege account from .env, never root."""
import os
from contextlib import contextmanager

import mysql.connector
from mysql.connector import pooling

_pool = None


def reset_pool():
    global _pool
    _pool = None


def _get_pool():
    global _pool
    if _pool is None:
        _pool = pooling.MySQLConnectionPool(
            pool_name="atlas", pool_size=int(os.getenv("DB_POOL_SIZE", "8")),
            host=os.getenv("DB_HOST", "127.0.0.1"), port=int(os.getenv("DB_PORT", "3306")),
            database=os.getenv("DB_NAME", "culinary_atlas"), user=os.getenv("DB_USER", "atlas_app"),
            password=os.getenv("DB_PASSWORD", ""), charset="utf8mb4", autocommit=False,
        )
    return _pool


@contextmanager
def db_cursor(commit=False, app_user=None):
    """Yield a dict cursor. `app_user` is sent as @app_user so audit triggers record who acted."""
    conn = _get_pool().get_connection()
    cur = conn.cursor(dictionary=True)
    try:
        if app_user is not None:
            cur.execute("SET @app_user = %s", (app_user,))
        yield cur
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()
