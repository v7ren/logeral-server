"""
User storage in SQLite (users.db). Scoped by app_id (application/tenant).
"""
import os
import json
import sqlite3
from typing import Optional, Dict, Any, List

DB_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(DB_DIR, "users.db")

DEFAULT_APP_ID = "default"


def _get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _init_db():
    with _get_connection() as conn:
        cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
        if cur.fetchone():
            cur = conn.execute("PRAGMA table_info(users)")
            cols = [r[1] for r in cur.fetchall()]
            if "app_id" not in cols:
                conn.execute(
                    "CREATE TABLE users_new (app_id TEXT NOT NULL DEFAULT 'default', email TEXT NOT NULL, name TEXT NOT NULL DEFAULT '', "
                    "password_hash TEXT, auth_methods TEXT, avatar_url TEXT, created_at TEXT DEFAULT (datetime('now')), PRIMARY KEY (app_id, email))"
                )
                conn.execute("INSERT INTO users_new (app_id, email, name, password_hash, auth_methods, created_at) SELECT 'default', email, name, password_hash, auth_methods, created_at FROM users")
                conn.execute("DROP TABLE users")
                conn.execute("ALTER TABLE users_new RENAME TO users")
            elif "avatar_url" not in cols:
                conn.execute("ALTER TABLE users ADD COLUMN avatar_url TEXT")
        else:
            conn.execute("""
                CREATE TABLE users (
                    app_id TEXT NOT NULL DEFAULT 'default',
                    email TEXT NOT NULL,
                    name TEXT NOT NULL DEFAULT '',
                    password_hash TEXT,
                    auth_methods TEXT,
                    avatar_url TEXT,
                    created_at TEXT DEFAULT (datetime('now')),
                    PRIMARY KEY (app_id, email)
                )
            """)
        conn.commit()


def _row_to_user(row: sqlite3.Row) -> Dict[str, Any]:
    if row is None:
        return {}
    auth_methods = row["auth_methods"]
    if isinstance(auth_methods, str) and auth_methods:
        try:
            auth_methods = json.loads(auth_methods)
        except json.JSONDecodeError:
            auth_methods = []
    elif auth_methods is None:
        auth_methods = []
    keys = row.keys() if hasattr(row, "keys") else []
    return {
        "app_id": row["app_id"] if "app_id" in keys else DEFAULT_APP_ID,
        "email": row["email"] or "",
        "name": row["name"] or "",
        "password_hash": row["password_hash"],
        "auth_methods": auth_methods if isinstance(auth_methods, list) else [],
        "avatar_url": row["avatar_url"] if "avatar_url" in keys else None,
    }


def get_user_by_email(email: str, app_id: str = DEFAULT_APP_ID) -> Optional[Dict[str, Any]]:
    _init_db()
    with _get_connection() as conn:
        cur = conn.execute(
            "SELECT app_id, email, name, password_hash, auth_methods, avatar_url FROM users WHERE app_id = ? AND email = ?",
            (app_id, email.strip().lower()),
        )
        row = cur.fetchone()
    return _row_to_user(row) if row else None


def create_user(
    email: str,
    name: str = "",
    password_hash: Optional[str] = None,
    auth_methods: Optional[List[str]] = None,
    app_id: str = DEFAULT_APP_ID,
    avatar_url: Optional[str] = None,
) -> None:
    _init_db()
    email_lower = email.strip().lower()
    methods = auth_methods or []
    with _get_connection() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO users (app_id, email, name, password_hash, auth_methods, avatar_url) VALUES (?, ?, ?, ?, ?, ?)",
            (app_id, email_lower, (name or "").strip(), password_hash or None, json.dumps(methods), avatar_url or None),
        )
        conn.commit()


def update_user(
    email: str,
    app_id: str = DEFAULT_APP_ID,
    name: Optional[str] = None,
    password_hash: Optional[str] = None,
    auth_methods: Optional[List[str]] = None,
    avatar_url: Optional[str] = None,
) -> None:
    _init_db()
    email_lower = email.strip().lower()
    user = get_user_by_email(email_lower, app_id)
    if not user:
        return
    new_name = (name if name is not None else user.get("name") or "").strip()
    new_pw = password_hash if password_hash is not None else user.get("password_hash")
    new_methods = auth_methods if auth_methods is not None else (user.get("auth_methods") or [])
    new_avatar = avatar_url if avatar_url is not None else user.get("avatar_url")
    with _get_connection() as conn:
        conn.execute(
            "UPDATE users SET name = ?, password_hash = ?, auth_methods = ?, avatar_url = ? WHERE app_id = ? AND email = ?",
            (new_name, new_pw, json.dumps(new_methods), new_avatar, app_id, email_lower),
        )
        conn.commit()
