"""
User storage in SQLite. Each registered auth service (app_id) has its own
database file: users_<app_id>.db. Users are isolated per application.
"""
import os
import json
import re
import sqlite3
from typing import Optional, Dict, Any, List

DB_DIR = os.path.dirname(os.path.abspath(__file__))
LEGACY_DB_PATH = os.path.join(DB_DIR, "users.db")

DEFAULT_APP_ID = "default"


def _sanitize_app_id_for_filename(app_id: str) -> str:
    """Make app_id safe for use in filenames (alphanumeric, hyphen, underscore)."""
    if not app_id or not isinstance(app_id, str):
        return "default"
    s = app_id.strip()
    # Replace any character that's not alphanumeric, hyphen, or underscore
    safe = re.sub(r"[^\w\-]", "_", s)
    return safe if safe else "default"


def _get_db_path(app_id: str) -> str:
    """Return path to the database file for this app."""
    safe_id = _sanitize_app_id_for_filename(app_id or DEFAULT_APP_ID)
    return os.path.join(DB_DIR, f"users_{safe_id}.db")


def _get_connection(app_id: str):
    path = _get_db_path(app_id)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def _init_db_for_app(app_id: str):
    """Create and init the users table for this app's database."""
    with _get_connection(app_id) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                email TEXT PRIMARY KEY,
                name TEXT NOT NULL DEFAULT '',
                password_hash TEXT,
                auth_methods TEXT,
                avatar_url TEXT,
                created_at TEXT DEFAULT (datetime('now'))
            )
        """)
        cur = conn.execute("PRAGMA table_info(users)")
        cols = [r[1] for r in cur.fetchall()]
        if "avatar_url" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN avatar_url TEXT")
        conn.commit()


def _migrate_from_legacy(app_id: str):
    """One-time migration: copy users from legacy users.db into this app's DB."""
    app_path = _get_db_path(app_id)
    if not os.path.exists(LEGACY_DB_PATH) or os.path.exists(app_path):
        return
    try:
        leg = sqlite3.connect(LEGACY_DB_PATH)
        leg.row_factory = sqlite3.Row
        cur = leg.execute(
            "SELECT email, name, password_hash, auth_methods, avatar_url, created_at FROM users WHERE app_id = ?",
            (app_id,),
        )
        rows = cur.fetchall()
        leg.close()
        if not rows:
            return
        _init_db_for_app(app_id)
        with _get_connection(app_id) as conn:
            for r in rows:
                conn.execute(
                    """INSERT OR REPLACE INTO users (email, name, password_hash, auth_methods, avatar_url, created_at)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (
                        r["email"] or "",
                        r["name"] or "",
                        r["password_hash"],
                        r["auth_methods"],
                        r["avatar_url"] if "avatar_url" in r.keys() else None,
                        r.get("created_at"),
                    ),
                )
            conn.commit()
    except Exception:
        pass  # Migration best-effort


def _row_to_user(row: sqlite3.Row, app_id: str) -> Dict[str, Any]:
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
        "app_id": app_id,
        "email": row["email"] or "",
        "name": row["name"] or "",
        "password_hash": row["password_hash"],
        "auth_methods": auth_methods if isinstance(auth_methods, list) else [],
        "avatar_url": row["avatar_url"] if "avatar_url" in keys else None,
    }


def get_user_by_email(email: str, app_id: str = DEFAULT_APP_ID) -> Optional[Dict[str, Any]]:
    app_id = app_id or DEFAULT_APP_ID
    _migrate_from_legacy(app_id)
    _init_db_for_app(app_id)
    with _get_connection(app_id) as conn:
        cur = conn.execute(
            "SELECT email, name, password_hash, auth_methods, avatar_url FROM users WHERE email = ?",
            (email.strip().lower(),),
        )
        row = cur.fetchone()
    return _row_to_user(row, app_id) if row else None


def create_user(
    email: str,
    name: str = "",
    password_hash: Optional[str] = None,
    auth_methods: Optional[List[str]] = None,
    app_id: str = DEFAULT_APP_ID,
    avatar_url: Optional[str] = None,
) -> None:
    app_id = app_id or DEFAULT_APP_ID
    _migrate_from_legacy(app_id)
    _init_db_for_app(app_id)
    email_lower = email.strip().lower()
    methods = auth_methods or []
    with _get_connection(app_id) as conn:
        conn.execute(
            """INSERT OR REPLACE INTO users (email, name, password_hash, auth_methods, avatar_url)
               VALUES (?, ?, ?, ?, ?)""",
            (email_lower, (name or "").strip(), password_hash or None, json.dumps(methods), avatar_url or None),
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
    app_id = app_id or DEFAULT_APP_ID
    _migrate_from_legacy(app_id)
    _init_db_for_app(app_id)
    email_lower = email.strip().lower()
    user = get_user_by_email(email_lower, app_id)
    if not user:
        return
    new_name = (name if name is not None else user.get("name") or "").strip()
    new_pw = password_hash if password_hash is not None else user.get("password_hash")
    new_methods = auth_methods if auth_methods is not None else (user.get("auth_methods") or [])
    new_avatar = avatar_url if avatar_url is not None else user.get("avatar_url")
    with _get_connection(app_id) as conn:
        conn.execute(
            "UPDATE users SET name = ?, password_hash = ?, auth_methods = ?, avatar_url = ? WHERE email = ?",
            (new_name, new_pw, json.dumps(new_methods), new_avatar, email_lower),
        )
        conn.commit()


def count_users(app_id: str) -> int:
    """Return the number of registered users for this app."""
    app_id = app_id or DEFAULT_APP_ID
    _migrate_from_legacy(app_id)
    _init_db_for_app(app_id)
    with _get_connection(app_id) as conn:
        cur = conn.execute("SELECT COUNT(*) as n FROM users")
        row = cur.fetchone()
    return int(row["n"]) if row else 0
