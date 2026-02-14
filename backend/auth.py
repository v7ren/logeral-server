"""
Authentication module: Google OAuth and email/password registration and login.
User accounts are stored in users.db (SQLite). See user_db.py.
Login/callback set server-side session; never trust user_email from client for auth.
"""
import os
import hmac
import hashlib
import secrets
import base64
import time
from typing import Dict, Any, Optional, List, Tuple
from urllib.parse import urlencode, quote, urlparse
import json

import httpx
from flask import Blueprint, request, redirect, session, make_response

from werkzeug.security import generate_password_hash, check_password_hash

from user_db import get_user_by_email, create_user, update_user, DEFAULT_APP_ID
from auth_helpers import get_current_user_email, get_current_app_id
from app_db import (
    get_application_by_secret,
    get_application_by_publishable_key,
    get_application_by_id,
    ensure_default_application,
    get_google_oauth_config_for_app,
)

try:
    from limiter import limiter
    _has_limit = hasattr(limiter, "limit") and callable(getattr(limiter, "limit", None))
except (ImportError, AttributeError):
    limiter = None
    _has_limit = False


def _rate_limit(rule: str):
    """Apply rate limit when Flask-Limiter (or compatible) is installed."""
    if limiter and _has_limit:
        return limiter.limit(rule)
    return lambda f: f

# Google OAuth
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def _env_optional(name: str, default: Optional[str] = None) -> Optional[str]:
    return os.getenv(name, default)


def _get_app_from_request() -> Optional[Dict[str, Any]]:
    """Resolve application from X-Logeral-Secret, Authorization Bearer sk_xxx, X-Logeral-Client-Id (pk_xxx), or query param pk= (for redirects)."""
    secret = (
        (request.headers.get("X-Logeral-Secret") or "").strip()
        or (request.headers.get("Authorization") or "").replace("Bearer ", "").strip()
    )
    if secret and secret.startswith("sk_"):
        app = get_application_by_secret(secret)
        if app:
            return app
    pk = (
        (request.headers.get("X-Logeral-Client-Id") or request.headers.get("X-Logeral-Publishable-Key") or "").strip()
        or (request.args.get("pk") or "").strip()
    )
    if pk and pk.startswith("pk_"):
        return get_application_by_publishable_key(pk)
    return get_application_by_id(ensure_default_application())


# --- Google OAuth ---


def google_oauth_config() -> Optional[Dict[str, str]]:
    """Google OAuth config from .env. Returns None if not configured."""
    client_id = _env_optional("GOOGLE_CLIENT_ID")
    client_secret = _env_optional("GOOGLE_CLIENT_SECRET") or _env_optional("GOOGLE_SECRET_KEY")
    callback_url = (_env_optional("GOOGLE_CALLBACK_URL") or _env_optional("GOOLE_CALLBACK_URL") or "").strip().rstrip("/")
    if not all((client_id, client_secret, callback_url)):
        return None
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": callback_url,
    }


_WEAK_SECRETS = {"", "dev-secret", "change-in-production", "dev-secret-change-in-production", "secret"}


def _oauth_state_secret() -> str:
    """Secret for signing OAuth state. In production no weak fallback."""
    key = (_env_optional("FLASK_SECRET_KEY") or _env_optional("OAUTH_STATE_SECRET") or "").strip()
    if os.getenv("FLASK_ENV", "").lower() == "production":
        if not key or key.lower() in _WEAK_SECRETS:
            raise RuntimeError("Production requires FLASK_SECRET_KEY (or OAUTH_STATE_SECRET) for OAuth state signing.")
        return key
    return key if key and key not in _WEAK_SECRETS else "dev-secret-change-in-production"


def _pkce_code_challenge(verifier: str) -> str:
    """S256 code_challenge = base64url(sha256(verifier))."""
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).decode().rstrip("=")


def _make_signed_state_with_pkce() -> Tuple[str, str]:
    """Returns (state, code_verifier). State = payload.signature; payload contains verifier for PKCE."""
    raw = secrets.token_urlsafe(32)
    code_verifier = secrets.token_urlsafe(32)
    payload = f"{raw}.{base64.urlsafe_b64encode(code_verifier.encode()).decode().rstrip('=')}"
    sig = hmac.new(
        _oauth_state_secret().encode(),
        payload.encode(),
        hashlib.sha256,
    ).hexdigest()
    state = f"{payload}.{sig}"
    return state, code_verifier


def _verify_state_and_get_verifier(state: Optional[str]) -> Optional[str]:
    """Verify state and return code_verifier for PKCE token exchange, or None."""
    if not state or state.count(".") < 2:
        return None
    payload, sig = state.rsplit(".", 1)
    expected = hmac.new(
        _oauth_state_secret().encode(),
        payload.encode(),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    parts = payload.split(".", 1)
    if len(parts) != 2:
        return None
    try:
        verifier_b64 = parts[1] + "=="[: (4 - len(parts[1]) % 4) % 4]
        return base64.urlsafe_b64decode(verifier_b64.encode()).decode()
    except Exception:
        return None


def _frontend_url() -> str:
    return _env_optional("FRONTEND_URL") or _env_optional("REDIRECT_AFTER_LOGIN") or "/"


def _safe_next_path(value: Optional[str]) -> str:
    """Return a safe path for redirect-after-login (must start with /, no scheme). Default /."""
    if not value or not isinstance(value, str):
        return "/"
    path = (value.strip() or "/").split("?")[0].split("#")[0]
    if not path.startswith("/") or path.startswith("//") or ":" in path[:2]:
        return "/"
    return path or "/"


def _google_oauth_config_for_request():
    """Per-app hosted config or global env config. Session app_id set for callback."""
    app = _get_app_from_request()
    session["app_id"] = app["id"] if app else ensure_default_application()
    if app:
        cfg = get_google_oauth_config_for_app(app)
        if cfg:
            return cfg
    return google_oauth_config()


def _google_oauth_503_message(app: Optional[Dict[str, Any]]) -> str:
    """Return a clear message for 503 when Google OAuth config is missing."""
    if app:
        if (app.get("oauth_mode") or "byok") != "hosted":
            return (
                "This app is BYOK in this backend's database. Either: (1) In the dashboard, set OAuth mode to Hosted, "
                "fill Google Client ID and Secret, add the shown redirect URL to Google Console, and Save. (2) If you run the backend locally: the dashboard "
                "must talk to the same backend you use for sign-in. Set logeral_BACKEND_URL=https://3001.v7ren.com in the "
                "dashboard .env.local so Save updates this server."
            )
        # Hosted but missing something
        missing = []
        if not (app.get("google_client_id") or "").strip():
            missing.append("Google Client ID")
        if not (app.get("google_client_secret_enc") or "").strip():
            missing.append("Google Client Secret")
        if missing:
            return (
                "Hosted Google OAuth incomplete. In the dashboard open App settings and set "
                "Google Client ID and Client Secret. The redirect URL is auto-generated per app."
            )
        return "Hosted Google OAuth failed (e.g. secret decryption). Check Logeral_ENCRYPTION_KEY matches the key used when the secret was saved."
    if google_oauth_config():
        return "Google OAuth not configured for the resolved app."
    return "Google OAuth not configured. Set GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_CALLBACK_URL in the backend .env, or use Hosted mode in app settings."


@auth_bp.route("/google")
def auth_google():
    """Redirect to Google OAuth consent screen. Uses app's hosted config or env. PKCE + signed state."""
    app = _get_app_from_request()
    session["app_id"] = app["id"] if app else ensure_default_application()
    cfg = _google_oauth_config_for_request()
    if not cfg:
        msg = _google_oauth_503_message(app)
        return {"error": msg}, 503
    next_path = _safe_next_path(request.args.get("next"))
    session["oauth_next"] = next_path
    state, code_verifier = _make_signed_state_with_pkce()
    code_challenge = _pkce_code_challenge(code_verifier)
    params = {
        "client_id": cfg["client_id"],
        "redirect_uri": cfg["redirect_uri"],
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
        "access_type": "offline",
        "prompt": "consent",
    }
    return redirect(f"{GOOGLE_AUTH_URL}?{urlencode(params)}")


@auth_bp.route("/oauth/google/callback")
def auth_google_callback():
    """Exchange code for tokens and userinfo, redirect to frontend. Uses app's hosted config or env."""
    # Per-app redirect URLs: ?app=xxx in callback URL; else fall back to session
    app_id = (request.args.get("app") or "").strip() or session.get("app_id") or ensure_default_application()
    app = get_application_by_id(app_id)
    cfg = get_google_oauth_config_for_app(app) if app else None
    if not cfg:
        cfg = google_oauth_config()
    if not cfg:
        msg = _google_oauth_503_message(app)
        hint = " If this is the OAuth callback: use the same backend URL for both the sign-in start and the callback (session must be sent)."
        return {"error": msg + hint}, 503
    state = request.args.get("state")
    code_verifier = _verify_state_and_get_verifier(state)
    if not code_verifier:
        return {"error": "Invalid state"}, 400
    code = request.args.get("code")
    if not code:
        return {"error": "Missing code"}, 400

    token_payload = {
        "code": code,
        "client_id": cfg["client_id"],
        "client_secret": cfg["client_secret"],
        "redirect_uri": cfg["redirect_uri"],
        "grant_type": "authorization_code",
        "code_verifier": code_verifier,
    }
    with httpx.Client() as client:
        token_resp = client.post(
            GOOGLE_TOKEN_URL,
            data=token_payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=10,
        )
    if token_resp.status_code != 200:
        return {"error": "Token exchange failed", "detail": token_resp.text}, 400
    token_data = token_resp.json()
    access_token = token_data.get("access_token")
    if not access_token:
        return {"error": "No access token"}, 400

    with httpx.Client() as client:
        user_resp = client.get(
            GOOGLE_USERINFO_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=10,
        )
    if user_resp.status_code != 200:
        return {"error": "Userinfo failed"}, 400
    user = user_resp.json()

    app_id = session.get("app_id") or ensure_default_application()
    email_lower = (user.get("email") or "").strip().lower()
    if email_lower and "@" in email_lower:
        existing = get_user_by_email(email_lower, app_id)
        if existing:
            methods = list(existing.get("auth_methods") or [])
            if "google" not in methods:
                methods.append("google")
                update_user(email_lower, app_id=app_id, auth_methods=methods)
        else:
            create_user(
                email_lower,
                name=(user.get("name") or "").strip() or email_lower.split("@")[0],
                auth_methods=["google"],
                app_id=app_id,
            )

    session["app_id"] = app_id
    session["email"] = email_lower
    session.permanent = True
    frontend_url = _frontend_url().rstrip("/")
    next_path = _safe_next_path(session.pop("oauth_next", None))
    redirect_url = f"{frontend_url}/api/auth/session-callback?next={quote(next_path)}"
    # Return 200 + HTML with client redirect so the browser persists the session cookie.
    # Many browsers ignore Set-Cookie on 302 when the redirect target is another origin.
    html = (
        '<!DOCTYPE html><html><head><meta charset="utf-8">'
        f'<script>window.location.href = {repr(redirect_url)};</script>'
        "</head><body>Signing you in&hellip;</body></html>"
    )
    return make_response(html, 200)


# --- Verified login (platform-hosted: client does Google OAuth with their keys, sends signed token) ---


def _verified_login_secret() -> Optional[str]:
    """Secret shared with the client app to sign verified-login tokens. Platform sets this; client gets it when registering their app."""
    return (os.getenv("VERIFIED_LOGIN_SECRET") or os.getenv("Logeral_VERIFIED_LOGIN_SECRET") or "").strip() or None


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _b64url_decode(s: str) -> bytes:
    s2 = s + "=" * (-len(s) % 4)
    return base64.urlsafe_b64decode(s2.encode())


def _verify_verified_login_token(token: str, secret_override: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Verify token signed by client. Use secret_override (app's verified_login_secret) or env VERIFIED_LOGIN_SECRET."""
    secret = secret_override or _verified_login_secret()
    if not secret or not token or "." not in token:
        return None
    try:
        payload_b64, sig_b64 = token.rsplit(".", 1)
        payload_bytes = _b64url_decode(payload_b64)
        payload = json.loads(payload_bytes.decode("utf-8"))
        if not isinstance(payload.get("email"), str) or not payload["email"].strip():
            return None
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        expected_sig = _b64url_encode(hmac.new(secret.encode(), payload_b64.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig_b64, expected_sig):
            return None
        return payload
    except Exception:
        return None


def _is_allowed_redirect_uri(redirect_uri: str) -> bool:
    """Allow redirect only to FRONTEND_URL or ALLOWED_REDIRECT_ORIGINS (comma-separated)."""
    if not redirect_uri or not redirect_uri.startswith(("http://", "https://")):
        return False
    frontend = (_env_optional("FRONTEND_URL") or "").rstrip("/")
    allowed = [frontend] if frontend else []
    origins_env = _env_optional("ALLOWED_REDIRECT_ORIGINS") or ""
    allowed.extend(o.strip().rstrip("/") for o in origins_env.split(",") if o.strip())
    parsed = urlparse(redirect_uri)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    return any(origin == a or redirect_uri.startswith(a + "/") for a in allowed)


@auth_bp.route("/verified-login", methods=["GET"])
def auth_verified_login():
    """
    Platform-hosted flow: client does Google OAuth (BYOK) and sends a signed token.
    Identify app via X-Logeral-Secret or Authorization: Bearer sk_xxx. Token must be signed with that app's verified_login_secret.
    Query: token=..., redirect_uri=...
    """
    token = (request.args.get("token") or "").strip()
    redirect_uri = (request.args.get("redirect_uri") or "").strip()

    if not redirect_uri or not _is_allowed_redirect_uri(redirect_uri):
        return {"error": "Invalid or disallowed redirect_uri"}, 400

    app = _get_app_from_request()
    if not app:
        return {"error": "Application not found"}, 400
    app_secret = app.get("verified_login_secret")
    payload = _verify_verified_login_token(token, secret_override=app_secret)
    if not payload:
        return {"error": "Invalid or expired token"}, 400

    email_lower = (payload.get("email") or "").strip().lower()
    if not email_lower or "@" not in email_lower:
        return {"error": "Invalid payload"}, 400

    name = (payload.get("name") or "").strip() or email_lower.split("@")[0]
    picture = (payload.get("picture") or "").strip()
    app_id = app["id"]

    existing = get_user_by_email(email_lower, app_id)
    if existing:
        methods = list(existing.get("auth_methods") or [])
        if "google" not in methods:
            methods.append("google")
            update_user(email_lower, app_id=app_id, auth_methods=methods)
    else:
        create_user(
            email_lower,
            name=name,
            password_hash=None,
            auth_methods=["google"],
            app_id=app_id,
            avatar_url=picture or None,
        )

    session["app_id"] = app_id
    session["email"] = email_lower
    session.permanent = True

    html = (
        "<!DOCTYPE html><html><head><meta charset=\"utf-8\">"
        f"<script>window.location.href = {json.dumps(redirect_uri)};</script>"
        "</head><body>Signing you in&hellip;</body></html>"
    )
    return make_response(html, 200)


# --- Email registration & login (users.db SQLite) ---


@auth_bp.route("/register", methods=["POST"])
@_rate_limit("5 per minute")
def auth_register():
    """
    Register with email and password. App from X-Logeral-Secret / X-Logeral-Client-Id or default.
    """
    app = _get_app_from_request()
    app_id = app["id"] if app else ensure_default_application()
    data = request.get_json(force=True, silent=True) or {}
    email_raw = (data.get("email") or "").strip()
    email = email_raw.lower() if email_raw else ""
    password = data.get("password") or ""
    name = (data.get("name") or "").strip() or (email_raw.split("@")[0] if email_raw else "")

    if not email or "@" not in email:
        return {"error": "Valid email required"}, 400
    if not password or len(password) < 6:
        return {"error": "Password must be at least 6 characters"}, 400

    if get_user_by_email(email, app_id):
        return {"error": "Email already registered"}, 400

    create_user(
        email,
        password_hash=generate_password_hash(password, method="scrypt"),
        name=name,
        auth_methods=["password"],
        app_id=app_id,
    )
    session["app_id"] = app_id
    session["email"] = email
    session.permanent = True
    return {"user": {"email": email, "name": name}}, 201


@auth_bp.route("/login", methods=["POST"])
@_rate_limit("10 per minute")
def auth_login():
    """Login with email and password. App from X-Logeral-Secret / X-Logeral-Client-Id or default."""
    app = _get_app_from_request()
    app_id = app["id"] if app else ensure_default_application()
    data = request.get_json(force=True, silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not email or "@" not in email or not password:
        return {"error": "Email and password required"}, 400

    user = get_user_by_email(email, app_id)
    if not user or not check_password_hash(user.get("password_hash", ""), password):
        return {"error": "Invalid email or password"}, 401

    session["app_id"] = app_id
    session["email"] = email
    session.permanent = True
    return {
        "user": {
            "email": user.get("email", ""),
            "name": user.get("name", "") or email.split("@")[0],
        }
    }, 200


@auth_bp.route("/logout", methods=["POST"])
def auth_logout():
    """Clear server-side session. Client should clear local state and redirect."""
    session.clear()
    return {"ok": True}, 200


@auth_bp.route("/me", methods=["GET", "PATCH"])
def auth_me():
    """GET/PATCH current user. Scoped by session app_id."""
    email = get_current_user_email()
    app_id = get_current_app_id()
    if not email:
        return {"error": "Not logged in"}, 401
    user = get_user_by_email(email, app_id)
    if not user:
        session.clear()
        return {"error": "User not found"}, 401

    if request.method == "PATCH":
        data = request.get_json(force=True, silent=True) or {}
        name = (data.get("name") or "").strip()
        if not name:
            return {"error": "name required"}, 400
        update_user(email, app_id=app_id, name=name)
        user = get_user_by_email(email, app_id)

    return {
        "user": {
            "email": user.get("email", ""),
            "name": user.get("name", "") or email.split("@")[0],
            "avatar_url": user.get("avatar_url") or "",
        }
    }, 200


@auth_bp.route("/connections", methods=["GET"])
def auth_connections():
    """Return linked login methods for the logged-in user. Scoped by app_id."""
    email = get_current_user_email()
    app_id = get_current_app_id()
    if not email:
        return {"error": "Login required"}, 401

    user = get_user_by_email(email, app_id)
    if not user:
        return {"auth_methods": []}, 200

    methods = user.get("auth_methods")
    if methods is not None and isinstance(methods, list):
        return {"auth_methods": [m for m in methods if isinstance(m, str)]}, 200
    if user.get("password_hash"):
        return {"auth_methods": ["password"]}, 200
    return {"auth_methods": []}, 200


@auth_bp.route("/change-password", methods=["POST"])
@_rate_limit("5 per minute")
def auth_change_password():
    """
    Change password for the logged-in user (session). Body: { "current_password", "new_password" }.
    Returns: 200 { "ok": true } or 400/401.
    """
    email = get_current_user_email()
    if not email:
        return {"error": "Login required"}, 401

    data = request.get_json(force=True, silent=True) or {}
    current_password = data.get("current_password") or ""
    new_password = data.get("new_password") or ""

    if not current_password:
        return {"error": "Current password required"}, 400
    if not new_password or len(new_password) < 6:
        return {"error": "New password must be at least 6 characters"}, 400

    app_id = get_current_app_id()
    user = get_user_by_email(email, app_id)
    if not user:
        return {"error": "Account not found."}, 400
    if not user.get("password_hash"):
        return {"error": "This account uses Google sign-in. Password cannot be changed here."}, 400

    if not check_password_hash(user.get("password_hash", ""), current_password):
        return {"error": "Current password is incorrect"}, 401

    update_user(email, app_id=app_id, password_hash=generate_password_hash(new_password, method="scrypt"))
    return {"ok": True}, 200


# --- Set password for Google users (email verification) ---

def _set_password_token_secret() -> str:
    return _env_optional("FLASK_SECRET_KEY") or _env_optional("SET_PASSWORD_TOKEN_SECRET") or "dev-set-password-secret"


def _make_set_password_token(email: str, name: str = "") -> str:
    """Create signed token: base64(email|expiry|name).hmac."""
    email_lower = (email or "").strip().lower()
    expiry = int(time.time()) + 3600  # 1 hour
    payload = f"{email_lower}|{expiry}|{(name or '')[:200]}"
    payload_b64 = base64.urlsafe_b64encode(payload.encode()).decode().rstrip("=")
    sig = hmac.new(
        _set_password_token_secret().encode(),
        payload_b64.encode(),
        hashlib.sha256,
    ).hexdigest()
    return f"{payload_b64}.{sig}"


def _verify_set_password_token(token: Optional[str]) -> Optional[Tuple[str, str]]:
    """Verify token; return (email, name) or None."""
    if not token or "." not in token:
        return None
    payload_b64_raw, sig = token.rsplit(".", 1)
    expected = hmac.new(
        _set_password_token_secret().encode(),
        payload_b64_raw.encode(),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        payload_b64 = payload_b64_raw + "=="[: (4 - len(payload_b64_raw) % 4) % 4]
        raw = base64.urlsafe_b64decode(payload_b64.encode())
        parts = raw.decode().split("|", 2)
        if len(parts) < 2:
            return None
        email_lower = parts[0]
        expiry = int(parts[1])
        name = parts[2] if len(parts) > 2 else ""
        if time.time() > expiry or not email_lower or "@" not in email_lower:
            return None
        return (email_lower, name)
    except Exception:
        return None


def _send_set_password_email(to_email: str, link: str) -> bool:
    """Send email with set-password link if SMTP configured. Return True if sent."""
    host = _env_optional("SMTP_HOST")
    port = int(_env_optional("SMTP_PORT") or "587")
    user = _env_optional("SMTP_USER")
    password = _env_optional("SMTP_PASSWORD")
    from_addr = _env_optional("EMAIL_FROM") or user
    if not all((host, user, password, from_addr)):
        return False
    try:
        import smtplib
        from email.mime.text import MIMEText
        from email.mime.multipart import MIMEMultipart
        msg = MIMEMultipart("alternative")
        msg["Subject"] = "Set your password - BizMind.ai"
        msg["From"] = from_addr
        msg["To"] = to_email
        text = f"Click to set your password: {link}"
        msg.attach(MIMEText(text, "plain"))
        with smtplib.SMTP(host, port) as server:
            server.starttls()
            server.login(user, password)
            server.sendmail(from_addr, [to_email], msg.as_string())
        return True
    except Exception:
        return False


@auth_bp.route("/request-set-password", methods=["POST"])
@_rate_limit("3 per minute")
def auth_request_set_password():
    """
    Request a set-password link for an email (e.g. Google user adding email login).
    Body: { "email": "...", "name": "..." (optional) }
    If email already has a password, returns 400.
    Sends verification email if SMTP configured; else returns verification_link in response (for dev).
    """
    data = request.get_json(force=True, silent=True) or {}
    email = (data.get("email") or "").strip()
    name = (data.get("name") or "").strip() or email.split("@")[0] if email else ""

    if not email or "@" not in email:
        return {"error": "Valid email required"}, 400

    app_id = get_current_app_id()
    existing = get_user_by_email(email, app_id)
    if existing and existing.get("password_hash"):
        return {"error": "This email already has a password. Use change password or log in with password."}, 400

    token = _make_set_password_token(email, name)
    frontend = _frontend_url().rstrip("/")
    link = f"{frontend}/profile?set_password_token={quote(token)}"

    sent = _send_set_password_email(email, link)
    if sent:
        return {"ok": True, "message": "Verification email sent. Check your inbox."}, 200
    return {"ok": True, "verification_link": link, "message": "Email not configured. Use the link below to set your password."}, 200


@auth_bp.route("/confirm-set-password", methods=["POST"])
@_rate_limit("5 per minute")
def auth_confirm_set_password():
    """
    Set password using token from verification link (for Google users adding email login).
    Body: { "token": "...", "new_password": "..." }
    """
    data = request.get_json(force=True, silent=True) or {}
    token = (data.get("token") or "").strip()
    new_password = data.get("new_password") or ""

    if not token:
        return {"error": "Token required"}, 400
    if not new_password or len(new_password) < 6:
        return {"error": "New password must be at least 6 characters"}, 400

    parsed = _verify_set_password_token(token)
    if not parsed:
        return {"error": "Invalid or expired link. Request a new one."}, 400

    email, name = parsed
    app_id = get_current_app_id()

    existing = get_user_by_email(email, app_id)
    if existing and existing.get("password_hash"):
        return {"error": "This email already has a password. Use change password instead."}, 400

    pw_hash = generate_password_hash(new_password, method="scrypt")
    if existing:
        methods = list(existing.get("auth_methods") or [])
        if "password" not in methods:
            methods.append("password")
        update_user(
            email,
            app_id=app_id,
            password_hash=pw_hash,
            name=(name or existing.get("name") or "").strip() or None,
            auth_methods=methods,
        )
    else:
        create_user(
            email,
            password_hash=pw_hash,
            name=name or email.split("@")[0],
            auth_methods=["google", "password"],
            app_id=app_id,
        )
    return {"ok": True, "message": "Password set. You can now log in with email and password."}, 200
