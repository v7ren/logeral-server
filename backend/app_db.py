"""
Application (tenant) storage: Clerk-style API keys and OAuth mode.
Each app has: publishable_key (pk_xxx), secret (sk_xxx), optional verified_login_secret (BYOK),
optional stored Google OAuth (hosted mode).
"""
import os
import json
import sqlite3
import secrets
import hashlib
import uuid
import base64
from typing import Optional, Dict, Any, List

DB_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(DB_DIR, "logeral.db")


def _get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _init_db():
    with _get_connection() as conn:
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
                google_client_secret_hash TEXT,
                google_callback_url TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            )
        """)
        try:
            conn.execute("ALTER TABLE applications ADD COLUMN google_client_secret_hash TEXT")
            conn.commit()
        except sqlite3.OperationalError:
            conn.rollback()
        conn.commit()


def _hash_secret(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def _generate_publishable_key() -> str:
    raw = secrets.token_urlsafe(24)
    return f"pk_{raw}"


def _generate_secret_key() -> str:
    raw = secrets.token_urlsafe(32)
    return f"sk_{raw}"


def ensure_default_application() -> str:
    """Ensure an application with id 'default' exists (backward compat). Uses VERIFIED_LOGIN_SECRET from env."""
    _init_db()
    with _get_connection() as conn:
        cur = conn.execute("SELECT id FROM applications WHERE id = 'default'")
        if cur.fetchone():
            return "default"
        verified_secret = os.getenv("VERIFIED_LOGIN_SECRET") or os.getenv("logeral_VERIFIED_LOGIN_SECRET") or secrets.token_urlsafe(32)
        secret_hash = _hash_secret("sk_default_placeholder")
        conn.execute(
            """INSERT INTO applications (
                id, name, publishable_key, secret_hash, verified_login_secret, oauth_mode
            ) VALUES ('default', 'Default', 'pk_default', ?, ?, 'byok')""",
            (secret_hash, verified_secret),
        )
        conn.commit()
    return "default"


def create_application(name: str) -> Dict[str, Any]:
    """Create a new application. Returns app dict including plaintext secret (show once)."""
    _init_db()
    app_id = str(uuid.uuid4())
    publishable_key = _generate_publishable_key()
    secret = _generate_secret_key()
    secret_hash = _hash_secret(secret)
    verified_login_secret = secrets.token_urlsafe(32)

    with _get_connection() as conn:
        conn.execute(
            """INSERT INTO applications (
                id, name, publishable_key, secret_hash, verified_login_secret, oauth_mode
            ) VALUES (?, ?, ?, ?, ?, 'byok')""",
            (app_id, (name or "").strip() or "My App", publishable_key, secret_hash, verified_login_secret),
        )
        conn.commit()

    return {
        "id": app_id,
        "name": (name or "").strip() or "My App",
        "publishable_key": publishable_key,
        "secret": secret,
        "verified_login_secret": verified_login_secret,
        "oauth_mode": "byok",
        "created_at": None,
    }


def get_application_by_secret(secret: str) -> Optional[Dict[str, Any]]:
    """Resolve app by secret key (sk_xxx). Used for API auth and verified-login."""
    if not secret or not secret.startswith("sk_"):
        return None
    _init_db()
    secret_hash = _hash_secret(secret)
    with _get_connection() as conn:
        cur = conn.execute(
            "SELECT id, name, publishable_key, verified_login_secret, oauth_mode, "
            "google_client_id, google_client_secret_enc, google_client_secret_hash, google_callback_url, created_at "
            "FROM applications WHERE secret_hash = ?",
            (secret_hash,),
        )
        row = cur.fetchone()
    return _row_to_app(row) if row else None


def get_application_by_publishable_key(publishable_key: str) -> Optional[Dict[str, Any]]:
    """Resolve app by publishable key (pk_xxx). No secret in response."""
    if not publishable_key or not publishable_key.startswith("pk_"):
        return None
    _init_db()
    with _get_connection() as conn:
        cur = conn.execute(
            "SELECT id, name, publishable_key, verified_login_secret, oauth_mode, "
            "google_client_id, google_client_secret_enc, google_client_secret_hash, google_callback_url, created_at "
            "FROM applications WHERE publishable_key = ?",
            (publishable_key,),
        )
        row = cur.fetchone()
    return _row_to_app(row) if row else None


def get_application_by_id(app_id: str) -> Optional[Dict[str, Any]]:
    """Get app by id (no secret)."""
    if not app_id:
        return None
    _init_db()
    with _get_connection() as conn:
        cur = conn.execute(
            "SELECT id, name, publishable_key, verified_login_secret, oauth_mode, "
            "google_client_id, google_client_secret_enc, google_client_secret_hash, google_callback_url, created_at "
            "FROM applications WHERE id = ?",
            (app_id,),
        )
        row = cur.fetchone()
    return _row_to_app(row) if row else None


def _row_to_app(row: Optional[sqlite3.Row]) -> Optional[Dict[str, Any]]:
    if row is None:
        return None
    keys = row.keys() if hasattr(row, "keys") else []
    def _get(k, default=None):
        return row[k] if k in keys else default
    return {
        "id": _get("id"),
        "name": (_get("name") or "") or "",
        "publishable_key": _get("publishable_key"),
        "verified_login_secret": _get("verified_login_secret"),
        "oauth_mode": _get("oauth_mode") or "byok",
        "google_client_id": _get("google_client_id"),
        "google_client_secret_enc": _get("google_client_secret_enc"),
        "google_client_secret_hash": _get("google_client_secret_hash"),
        "google_callback_url": _get("google_callback_url"),
        "created_at": _get("created_at"),
    }


def update_application(
    app_id: str,
    *,
    name: Optional[str] = None,
    oauth_mode: Optional[str] = None,
    google_client_id: Optional[str] = None,
    google_client_secret: Optional[str] = None,
    google_callback_url: Optional[str] = None,
) -> bool:
    """Update application. Caller must have verified app_id (e.g. via secret)."""
    _init_db()
    updates = []
    params = []
    if name is not None:
        updates.append("name = ?")
        params.append((name or "").strip() or "My App")
    if oauth_mode is not None:
        normalized = (oauth_mode or "").strip().lower()
        if normalized in ("byok", "hosted"):
            updates.append("oauth_mode = ?")
            params.append(normalized)
    if google_client_id is not None:
        updates.append("google_client_id = ?")
        params.append(google_client_id.strip() or None)
    if google_client_secret is not None:
        enc, h = None, None
        if google_client_secret.strip():
            enc, h = _encrypt_google_secret(google_client_secret.strip())
        updates.append("google_client_secret_enc = ?")
        params.append(enc)
        updates.append("google_client_secret_hash = ?")
        params.append(h)
    if google_callback_url is not None:
        updates.append("google_callback_url = ?")
        raw = (google_callback_url or "").strip()
        params.append(raw.rstrip("/") if raw else None)
    # For hosted apps, persist the auto-generated redirect URI (unless caller passed one)
    if google_callback_url is None:
        will_be_hosted = oauth_mode == "hosted" if oauth_mode is not None else None
        if will_be_hosted is None:
            with _get_connection() as conn:
                cur = conn.execute("SELECT oauth_mode FROM applications WHERE id = ?", (app_id,))
                row = cur.fetchone()
                will_be_hosted = (row[0] if row else "") == "hosted"
        if will_be_hosted:
            updates.append("google_callback_url = ?")
            params.append(get_google_redirect_uri_for_app(app_id))
    if not updates:
        return True
    updates.append("updated_at = datetime('now')")
    params.append(app_id)
    with _get_connection() as conn:
        conn.execute(
            f"UPDATE applications SET {', '.join(updates)} WHERE id = ?",
            params,
        )
        conn.commit()
    return True


# Fernet (AES + HMAC) for encrypting Google client secret at rest. Hash stored for integrity.
def _fernet_key() -> bytes:
    raw = os.getenv("logeral_ENCRYPTION_KEY") or os.getenv("FLASK_SECRET_KEY") or "dev-encryption-key-change-in-production"
    digest = hashlib.sha256(raw.encode()).digest()
    return base64.urlsafe_b64encode(digest)


def _encrypt_google_secret(plain: str) -> tuple:
    """Encrypt plaintext; return (ciphertext_b64, sha256_hash_hex) for storage."""
    from cryptography.fernet import Fernet
    f = Fernet(_fernet_key())
    ciphertext = f.encrypt(plain.encode("utf-8"))
    return ciphertext.decode("ascii"), hashlib.sha256(plain.encode()).hexdigest()


def _decrypt_google_secret(ciphertext: str, expected_hash: Optional[str] = None) -> Optional[str]:
    """Decrypt ciphertext; optionally verify against expected_hash. Returns plaintext or None."""
    from cryptography.fernet import Fernet, InvalidToken
    try:
        plain = Fernet(_fernet_key()).decrypt(ciphertext.encode("ascii")).decode("utf-8")
    except InvalidToken:
        return None
    if expected_hash and hashlib.sha256(plain.encode()).hexdigest() != expected_hash:
        return None
    return plain


def _backend_url() -> str:
    """Base URL of this backend (no trailing slash). Used for per-app OAuth redirect URIs."""
    url = (os.getenv("BACKEND_URL") or os.getenv("logeral_BACKEND_URL") or "").strip().rstrip("/")
    if url:
        return url
    return "https://3001.v7ren.com"


def get_google_redirect_uri_for_app(app_id: str) -> str:
    """Per-app redirect URI for hosted OAuth. Each app gets a unique URL for Google Console."""
    base = _backend_url()
    return f"{base}/auth/oauth/google/callback?app={app_id}"


def get_google_oauth_config_for_app(app: Dict[str, Any]) -> Optional[Dict[str, str]]:
    """If app uses hosted OAuth, return google config (client_id, client_secret, redirect_uri)."""
    if app.get("oauth_mode") != "hosted":
        return None
    cid = app.get("google_client_id")
    enc = app.get("google_client_secret_enc")
    secret_hash = app.get("google_client_secret_hash")
    if not cid or not enc:
        return None
    secret = _decrypt_google_secret(enc, expected_hash=secret_hash)
    if not secret:
        return None
    redirect_uri = get_google_redirect_uri_for_app(app["id"])
    # Persist redirect_uri in DB if not already set (backfill for existing hosted apps)
    if not (app.get("google_callback_url") or "").strip():
        with _get_connection() as conn:
            conn.execute(
                "UPDATE applications SET google_callback_url = ?, updated_at = datetime('now') WHERE id = ?",
                (redirect_uri, app["id"]),
            )
            conn.commit()
    return {"client_id": cid, "client_secret": secret, "redirect_uri": redirect_uri}


def list_applications(limit: int = 50) -> List[Dict[str, Any]]:
    """List all applications (for dashboard; no secrets)."""
    from user_db import count_users

    _init_db()
    with _get_connection() as conn:
        cur = conn.execute(
            "SELECT id, name, publishable_key, oauth_mode, created_at FROM applications ORDER BY created_at DESC LIMIT ?",
            (limit,),
        )
        rows = cur.fetchall()
    out = []
    for r in rows:
        app = _row_to_app(r)
        if app:
            app.pop("verified_login_secret", None)
            app.pop("google_client_id", None)
            app.pop("google_client_secret_enc", None)
            app.pop("google_callback_url", None)
            app["users_count"] = count_users(app["id"])
            out.append(app)
    return out
