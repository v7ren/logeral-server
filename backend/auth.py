"""/auth routes: email and password, Google OAuth, and verified login for apps that run OAuth themselves."""
import base64
import hashlib
import hmac
import json
import logging
import os
import secrets
import smtplib
import time
from email.message import EmailMessage
from typing import Any, Dict, List, Optional
from urllib.parse import quote, urlencode, urlparse

import httpx
from flask import Blueprint, current_app, redirect, request, session
from itsdangerous import BadData, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from app_db import (
    ensure_default_application,
    get_application_by_id,
    get_application_by_publishable_key,
    get_google_oauth_config_for_app,
)
from auth_helpers import get_current_app_id, get_current_user_email, start_session
from limiter import limiter
from user_db import create_user, get_user_by_email, update_user

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"

MIN_PASSWORD_LENGTH = 8
SET_PASSWORD_TTL = 3600

log = logging.getLogger(__name__)
auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def _frontend_url() -> str:
    return (os.getenv("FRONTEND_URL") or "http://localhost:3000").rstrip("/")


def trusted_origins() -> List[str]:
    """Frontends that may call this API with cookies and receive login redirects."""
    extra = os.getenv("ALLOWED_ORIGINS", "").split(",")
    return [_frontend_url(), *(o.strip().rstrip("/") for o in extra if o.strip())]


def _app_from_request() -> Optional[Dict[str, Any]]:
    """Application named by its publishable key, or the default one. None when the key is unknown."""
    pk = request.headers.get("X-Logeral-Client-Id", "").strip() or request.args.get("pk", "").strip()
    if pk:
        return get_application_by_publishable_key(pk)
    return get_application_by_id(ensure_default_application())


def _json_strings(*fields: str) -> List[str]:
    """Named fields of the JSON body; anything missing or not a string becomes ''."""
    data = request.get_json(silent=True)
    data = data if isinstance(data, dict) else {}
    return [data[f] if isinstance(data.get(f), str) else "" for f in fields]


def _safe_next_path(value: Optional[str]) -> str:
    path = (value or "/").split("?")[0].split("#")[0]
    if not path.startswith("/") or path.startswith("//") or "\\" in path or not path.isprintable():
        return "/"
    return path


def _sign_in_google_user(app_id: str, email: str, name: str, picture: str) -> None:
    user = get_user_by_email(email, app_id)
    if not user:
        create_user(
            email,
            app_id,
            name=name or email.split("@")[0],
            auth_methods=["google"],
            avatar_url=picture or None,
        )
    elif "google" not in user["auth_methods"]:
        update_user(email, app_id, auth_methods=[*user["auth_methods"], "google"])
    start_session(email, app_id)


# --- Google OAuth run by this server ---


def _google_config(app: Dict[str, Any]) -> Optional[Dict[str, str]]:
    """The app's own credentials if it is hosted, else the server-wide ones from the environment."""
    if app["oauth_mode"] == "hosted":
        return get_google_oauth_config_for_app(app)
    config = {
        "client_id": os.getenv("GOOGLE_CLIENT_ID"),
        "client_secret": os.getenv("GOOGLE_CLIENT_SECRET"),
        "redirect_uri": os.getenv("GOOGLE_CALLBACK_URL"),
    }
    return config if all(config.values()) else None


@auth_bp.route("/google")
def auth_google():
    app = _app_from_request()
    if not app:
        return {"error": "Unknown publishable key"}, 400
    config = _google_config(app)
    if not config:
        return {"error": "Google sign-in is not configured for this application"}, 503

    # Kept apart from session["app_id"]: until Google confirms the user, a live session must not change application.
    pending = session["oauth"] = {
        "app_id": app["id"],
        "state": secrets.token_urlsafe(32),
        "verifier": secrets.token_urlsafe(48),
        "next": _safe_next_path(request.args.get("next")),
    }
    challenge = hashlib.sha256(pending["verifier"].encode()).digest()
    params = {
        "client_id": config["client_id"],
        "redirect_uri": config["redirect_uri"],
        "response_type": "code",
        "scope": "openid email profile",
        "state": pending["state"],
        "code_challenge": base64.urlsafe_b64encode(challenge).decode().rstrip("="),
        "code_challenge_method": "S256",
        "prompt": "select_account",
    }
    return redirect(f"{GOOGLE_AUTH_URL}?{urlencode(params)}")


@auth_bp.route("/oauth/google/callback")
def auth_google_callback():
    pending = session.pop("oauth", None)
    state = request.args.get("state", "")
    if not pending or not hmac.compare_digest(state.encode(), pending["state"].encode()):
        return {"error": "Invalid state"}, 400
    code = request.args.get("code")
    if not code:
        return {"error": "Missing code"}, 400
    app = get_application_by_id(pending["app_id"])
    config = _google_config(app) if app else None
    if not config:
        return {"error": "Google sign-in is not configured for this application"}, 503

    try:
        with httpx.Client(timeout=10) as client:
            token = client.post(
                GOOGLE_TOKEN_URL,
                data={
                    "code": code,
                    "client_id": config["client_id"],
                    "client_secret": config["client_secret"],
                    "redirect_uri": config["redirect_uri"],
                    "grant_type": "authorization_code",
                    "code_verifier": pending["verifier"],
                },
            )
            token.raise_for_status()
            headers = {"Authorization": f"Bearer {token.json()['access_token']}"}
            info = client.get(GOOGLE_USERINFO_URL, headers=headers)
            info.raise_for_status()
            user = info.json()
    except (httpx.HTTPError, KeyError, ValueError):
        log.exception("Google sign-in failed for application %s", app["id"])
        return {"error": "Google sign-in failed"}, 502

    email = (user.get("email") or "").strip().lower()
    if not email or not user.get("verified_email"):
        return {"error": "Google account has no verified email"}, 400

    _sign_in_google_user(app["id"], email, user.get("name") or "", user.get("picture") or "")
    return redirect(f"{_frontend_url()}/api/auth/session-callback?next={quote(pending['next'])}")


# --- Verified login: the app ran Google OAuth itself and vouches for the user with a signed token ---


def _read_verified_login_token(token: str, secret: str) -> Optional[Dict[str, Any]]:
    """Payload of base64url(json).base64url(hmac-sha256), or None if the token is invalid or expired."""
    payload, _, signature = token.rpartition(".")
    expected = base64.urlsafe_b64encode(hmac.new(secret.encode(), payload.encode(), hashlib.sha256).digest())
    if not hmac.compare_digest(signature.encode(), expected.rstrip(b"=")):
        return None
    try:
        data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return data if int(data["exp"]) >= time.time() else None
    except (ValueError, KeyError, TypeError):
        return None


@auth_bp.route("/verified-login")
def auth_verified_login():
    redirect_uri = request.args.get("redirect_uri", "")
    target = urlparse(redirect_uri)
    if "\\" in redirect_uri or f"{target.scheme}://{target.netloc}" not in trusted_origins():
        return {"error": "Invalid or disallowed redirect_uri"}, 400
    app = _app_from_request()
    if not app:
        return {"error": "Unknown publishable key"}, 400

    secret = app["verified_login_secret"]
    if app["id"] == "default":
        secret = os.getenv("LOGERAL_VERIFIED_LOGIN_SECRET") or secret
    payload = _read_verified_login_token(request.args.get("token", ""), secret)
    if not payload:
        return {"error": "Invalid or expired token"}, 400
    email = str(payload.get("email") or "").strip().lower()
    if "@" not in email:
        return {"error": "Token has no email"}, 400

    _sign_in_google_user(app["id"], email, str(payload.get("name") or ""), str(payload.get("picture") or ""))
    return redirect(redirect_uri)


# --- Email and password ---


def _password_error(password: str):
    if len(password) < MIN_PASSWORD_LENGTH:
        return {"error": f"Password must be at least {MIN_PASSWORD_LENGTH} characters"}, 400
    return None


def _public_user(user: Dict[str, Any]) -> Dict[str, str]:
    return {
        "email": user["email"],
        "name": user["name"] or user["email"].split("@")[0],
        "avatar_url": user["avatar_url"] or "",
    }


@auth_bp.route("/register", methods=["POST"])
@limiter.limit("5 per minute")
def auth_register():
    app = _app_from_request()
    if not app:
        return {"error": "Unknown publishable key"}, 400
    email, password, name = _json_strings("email", "password", "name")
    email = email.strip().lower()
    if "@" not in email:
        return {"error": "Valid email required"}, 400
    if err := _password_error(password):
        return err
    created = create_user(
        email,
        app["id"],
        name=name.strip() or email.split("@")[0],
        password_hash=generate_password_hash(password),
        auth_methods=["password"],
    )
    if not created:
        return {"error": "Email already registered"}, 400
    start_session(email, app["id"])
    return {"user": _public_user(get_user_by_email(email, app["id"]))}, 201


@auth_bp.route("/login", methods=["POST"])
@limiter.limit("10 per minute")
def auth_login():
    app = _app_from_request()
    if not app:
        return {"error": "Unknown publishable key"}, 400
    email, password = _json_strings("email", "password")
    user = get_user_by_email(email, app["id"])
    # Google-only users have no password hash.
    if not user or not check_password_hash(user["password_hash"] or "", password):
        return {"error": "Invalid email or password"}, 401
    start_session(user["email"], app["id"])
    return {"user": _public_user(user)}


@auth_bp.route("/logout", methods=["POST"])
def auth_logout():
    session.clear()
    return {"ok": True}


def _session_user() -> Optional[Dict[str, Any]]:
    email = get_current_user_email()
    return get_user_by_email(email, get_current_app_id()) if email else None


@auth_bp.route("/me", methods=["GET", "PATCH"])
def auth_me():
    user = _session_user()
    if not user:
        return {"error": "Not logged in"}, 401
    if request.method == "PATCH":
        name = _json_strings("name")[0].strip()
        if not name:
            return {"error": "name required"}, 400
        update_user(user["email"], get_current_app_id(), name=name)
        user["name"] = name
    return {"user": _public_user(user)}


@auth_bp.route("/connections")
def auth_connections():
    user = _session_user()
    if not user:
        return {"error": "Login required"}, 401
    return {"auth_methods": user["auth_methods"]}


@auth_bp.route("/change-password", methods=["POST"])
@limiter.limit("5 per minute")
def auth_change_password():
    user = _session_user()
    if not user:
        return {"error": "Login required"}, 401
    if not user["password_hash"]:
        return {"error": "This account has no password yet"}, 400
    current, new = _json_strings("current_password", "new_password")
    if not check_password_hash(user["password_hash"], current):
        return {"error": "Current password is incorrect"}, 401
    if err := _password_error(new):
        return err
    update_user(user["email"], get_current_app_id(), password_hash=generate_password_hash(new))
    return {"ok": True}


# --- Adding a password to a Google account ---


def _set_password_serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.secret_key, salt="set-password")


def _send_set_password_email(to_email: str, link: str) -> bool:
    host, user, password = (os.getenv(k) for k in ("SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD"))
    if not host or not user or not password:
        return False
    msg = EmailMessage()
    msg["Subject"] = "Set your password"
    msg["From"] = os.getenv("EMAIL_FROM") or user
    msg["To"] = to_email
    msg.set_content(f"Open this link to set your password. It expires in one hour.\n\n{link}\n")
    try:
        with smtplib.SMTP(host, int(os.getenv("SMTP_PORT") or 587), timeout=10) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
    except (OSError, smtplib.SMTPException):
        log.exception("Could not send the set-password email")
        return False
    return True


@auth_bp.route("/request-set-password", methods=["POST"])
@limiter.limit("3 per minute")
def auth_request_set_password():
    """Email the logged-in user a link for adding a password. In debug mode, return it when email is not set up."""
    user = _session_user()
    if not user:
        return {"error": "Login required"}, 401
    if user["password_hash"]:
        return {"error": "This account already has a password"}, 400
    token = _set_password_serializer().dumps([user["email"], get_current_app_id()])
    link = f"{_frontend_url()}/profile?set_password_token={quote(token)}"
    if _send_set_password_email(user["email"], link):
        return {"ok": True}
    if current_app.debug:
        return {"ok": True, "verification_link": link}
    return {"error": "Could not send the email"}, 503


@auth_bp.route("/confirm-set-password", methods=["POST"])
@limiter.limit("5 per minute")
def auth_confirm_set_password():
    token, new_password = _json_strings("token", "new_password")
    if err := _password_error(new_password):
        return err
    try:
        email, app_id = _set_password_serializer().loads(token, max_age=SET_PASSWORD_TTL)
    except BadData:
        return {"error": "Invalid or expired link"}, 400
    user = get_user_by_email(email, app_id)
    if not user or user["password_hash"]:
        return {"error": "Invalid or expired link"}, 400
    update_user(
        email,
        app_id,
        password_hash=generate_password_hash(new_password),
        auth_methods=[*user["auth_methods"], "password"],
    )
    return {"ok": True}
