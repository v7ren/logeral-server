"""CSRF check: state-changing requests must echo the session's token in X-CSRF-Token."""
import secrets

from flask import request, session

# These only act on application/json bodies, so a cross-site caller needs a CORS preflight.
# Logout has no body; the worst a forged call can do is sign the user out.
EXEMPT_PATHS = {"/auth/login", "/auth/register", "/auth/logout", "/auth/me"}


def _is_exempt() -> bool:
    # /v1/applications authenticates with a secret header, not the session.
    path = request.path.rstrip("/")
    return path in EXEMPT_PATHS or path == "/v1/applications" or path.startswith("/v1/applications/")


def ensure_csrf_token_in_session() -> str:
    if not session.get("csrf_token"):
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


def validate_csrf():
    """Return an error response, or None when the request may proceed."""
    if request.method not in ("POST", "PUT", "PATCH", "DELETE") or _is_exempt():
        return None
    sent = request.headers.get("X-CSRF-Token", "")
    if not secrets.compare_digest(sent.encode(), session["csrf_token"].encode()):
        return {"error": "Invalid or missing CSRF token"}, 403
    return None
