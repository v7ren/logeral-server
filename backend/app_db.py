"""Applications (tenants): API keys, OAuth mode and stored Google credentials, in logeral.db."""
import base64
import hashlib
import os
import secrets
import sqlite3
import uuid
from contextlib import closing
from typing import Any, Dict, List, Optional

from cryptography.fernet import Fernet, InvalidToken

DB_DIR = os.getenv("DATA_DIR") or os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(DB_DIR, "logeral.db")

# Older databases gave the default application this publicly known key. Never accept it.
_OLD_DEFAULT_SECRET = "sk_default_placeholder"


def _hash_secret(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL DEFAULT '',
            publishable_key TEXT UNIQUE NOT NULL,
            secret_hash TEXT NOT NULL,
            verified_login_secret TEXT,
            oauth_mode TEXT NOT NULL DEFAULT 'byok',
            google_client_id TEXT,
            google_client_secret_enc TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now'))
        )
    """)
    return closing(conn)


def ensure_default_application() -> str:
    """The application used when a request names none. Its secret key is random and never shown."""
    with _connect() as conn, conn:
        conn.execute(
            "INSERT OR IGNORE INTO applications (id, name, publishable_key, secret_hash, verified_login_secret) "
            "VALUES ('default', 'Default', 'pk_default', ?, ?)",
            (_hash_secret(secrets.token_urlsafe(32)), secrets.token_urlsafe(32)),
        )
    return "default"


def create_application(name: str) -> Dict[str, Any]:
    """Create an application. The returned dict holds the plaintext secret, which is not stored."""
    app = {
        "id": str(uuid.uuid4()),
        "name": name.strip() or "My App",
        "publishable_key": f"pk_{secrets.token_urlsafe(24)}",
        "secret": f"sk_{secrets.token_urlsafe(32)}",
        "verified_login_secret": secrets.token_urlsafe(32),
        "oauth_mode": "byok",
    }
    with _connect() as conn, conn:
        conn.execute(
            "INSERT INTO applications (id, name, publishable_key, secret_hash, verified_login_secret) "
            "VALUES (?, ?, ?, ?, ?)",
            (app["id"], app["name"], app["publishable_key"], _hash_secret(app["secret"]), app["verified_login_secret"]),
        )
    return app


def _find(column: str, value: str) -> Optional[Dict[str, Any]]:
    with _connect() as conn:
        row = conn.execute(f"SELECT * FROM applications WHERE {column} = ?", (value,)).fetchone()
    return dict(row) if row else None


def get_application_by_secret(secret: str) -> Optional[Dict[str, Any]]:
    if not secret.startswith("sk_") or secret == _OLD_DEFAULT_SECRET:
        return None
    return _find("secret_hash", _hash_secret(secret))


def get_application_by_publishable_key(publishable_key: str) -> Optional[Dict[str, Any]]:
    return _find("publishable_key", publishable_key)


def get_application_by_id(app_id: str) -> Optional[Dict[str, Any]]:
    return _find("id", app_id)


def list_applications(limit: int) -> List[Dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM applications ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def update_application(
    app_id: str,
    *,
    name: Optional[str] = None,
    oauth_mode: Optional[str] = None,
    google_client_id: Optional[str] = None,
    google_client_secret: Optional[str] = None,
) -> None:
    """Update the given fields. An empty Google value clears it. The caller must have authorized app_id."""
    changes: Dict[str, Optional[str]] = {}
    if name is not None:
        changes["name"] = name.strip() or "My App"
    if oauth_mode is not None:
        changes["oauth_mode"] = oauth_mode
    if google_client_id is not None:
        changes["google_client_id"] = google_client_id.strip() or None
    if google_client_secret is not None:
        plain = google_client_secret.strip()
        changes["google_client_secret_enc"] = _fernet().encrypt(plain.encode()).decode() if plain else None
    if not changes:
        return
    assignments = ", ".join(f"{column} = ?" for column in changes)
    with _connect() as conn, conn:
        conn.execute(
            f"UPDATE applications SET {assignments}, updated_at = datetime('now') WHERE id = ?",
            (*changes.values(), app_id),
        )


def _fernet() -> Fernet:
    raw = os.getenv("LOGERAL_ENCRYPTION_KEY") or os.environ["FLASK_SECRET_KEY"]
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(raw.encode()).digest()))


def get_google_redirect_uri_for_app(app_id: str) -> str:
    base = (os.getenv("BACKEND_URL") or "http://localhost:3001").rstrip("/")
    return f"{base}/auth/oauth/google/callback?app={app_id}"


def get_google_oauth_config_for_app(app: Dict[str, Any]) -> Optional[Dict[str, str]]:
    """Google credentials of a hosted application, or None when it is not hosted or not fully set up."""
    if app["oauth_mode"] != "hosted" or not app["google_client_id"] or not app["google_client_secret_enc"]:
        return None
    try:
        secret = _fernet().decrypt(app["google_client_secret_enc"].encode()).decode()
    except InvalidToken:
        return None
    return {
        "client_id": app["google_client_id"],
        "client_secret": secret,
        "redirect_uri": get_google_redirect_uri_for_app(app["id"]),
    }
