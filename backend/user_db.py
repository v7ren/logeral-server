"""Users. Each application has its own SQLite file, users_<app_id>.db."""
import json
import os
import re
import sqlite3
from contextlib import closing
from typing import Any, Dict, List, Optional

from app_db import DB_DIR


def _connect(app_id: str):
    safe_id = re.sub(r"[^\w\-]", "_", app_id)
    conn = sqlite3.connect(os.path.join(DB_DIR, f"users_{safe_id}.db"))
    conn.row_factory = sqlite3.Row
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
    return closing(conn)


def get_user_by_email(email: str, app_id: str) -> Optional[Dict[str, Any]]:
    with _connect(app_id) as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email.strip().lower(),)).fetchone()
    if not row:
        return None
    user = dict(row)
    user["auth_methods"] = json.loads(user["auth_methods"] or "[]")
    return user


def create_user(
    email: str,
    app_id: str,
    *,
    name: str = "",
    password_hash: Optional[str] = None,
    auth_methods: Optional[List[str]] = None,
    avatar_url: Optional[str] = None,
) -> bool:
    """Create a user. Returns False, changing nothing, when the email is taken."""
    with _connect(app_id) as conn, conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO users (email, name, password_hash, auth_methods, avatar_url) VALUES (?, ?, ?, ?, ?)",
            (email.strip().lower(), name.strip(), password_hash, json.dumps(auth_methods or []), avatar_url),
        )
    return cur.rowcount == 1


def update_user(
    email: str,
    app_id: str,
    *,
    name: Optional[str] = None,
    password_hash: Optional[str] = None,
    auth_methods: Optional[List[str]] = None,
) -> None:
    changes = {
        "name": name,
        "password_hash": password_hash,
        "auth_methods": None if auth_methods is None else json.dumps(auth_methods),
    }
    changes = {k: v for k, v in changes.items() if v is not None}
    if not changes:
        return
    assignments = ", ".join(f"{column} = ?" for column in changes)
    with _connect(app_id) as conn, conn:
        conn.execute(f"UPDATE users SET {assignments} WHERE email = ?", (*changes.values(), email.strip().lower()))


def count_users(app_id: str) -> int:
    with _connect(app_id) as conn:
        return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
