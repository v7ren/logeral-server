"""
CSRF protection: double-submit cookie pattern.
- Session stores csrf_token; same value in cookie XSRF-TOKEN (readable by JS so frontend can send in header).
- State-changing requests (POST/PUT/PATCH/DELETE) must send header X-CSRF-Token matching session.
"""
import secrets
from flask import session, request

# Paths that must NOT require CSRF (redirects, or cookie-based API used cross-origin where frontend can't read XSRF-TOKEN)
# /auth/register and /auth/login are exempt so SDKs and clients can call them without fetching CSRF token first.
CSRF_EXEMPT_PATHS = (
    "/api/pay/return",
    "/auth/oauth/google/callback",
    "/auth/logout",
    "/auth/me",
    "/auth/register",
    "/auth/login",
    "/v1/applications",  # exact (POST/GET list); also exempt all subpaths below
)


def _is_state_changing():
    return request.method in ("POST", "PUT", "PATCH", "DELETE")


def _is_exempt():
    path = (request.path or "").rstrip("/")
    # Entire /v1/applications API is authenticated by X-logeral-Platform-Secret or X-logeral-Secret (no session)
    if path == "/v1/applications" or path.startswith("/v1/applications/"):
        return True
    for exempt in CSRF_EXEMPT_PATHS:
        if path == exempt.rstrip("/") or path.endswith(exempt):
            return True
    return False


def ensure_csrf_token_in_session():
    """Ensure session has a csrf_token (for GET /api/csrf-token and after_request cookie)."""
    if "csrf_token" not in session or not session["csrf_token"]:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


def validate_csrf():
    """
    Return None if CSRF check passes, else (response_dict, status_code).
    Call this in before_request for state-changing requests when not exempt.
    """
    if not _is_state_changing() or _is_exempt():
        return None
    token_from_header = (request.headers.get("X-CSRF-Token") or "").strip()
    token_in_session = (session.get("csrf_token") or "").strip()
    if not token_in_session or not token_from_header or not secrets.compare_digest(token_from_header, token_in_session):
        return ({"error": "Invalid or missing CSRF token"}, 403)
    return None
