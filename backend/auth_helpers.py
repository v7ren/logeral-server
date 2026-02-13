"""
Shared auth: get current user from server-side session only.
Backend must NEVER trust user_email from body/header/query for authorization.
"""
import os
from typing import Optional, Tuple, Any

from flask import session


def get_current_user_email() -> Optional[str]:
    """
    Return the logged-in user's email from session, or None if not logged in.
    Use this for all /api/* and protected auth routes.
    """
    email = (session.get("email") or "").strip().lower()
    if not email or "@" not in email:
        return None
    return email


def get_current_app_id() -> str:
    """Return the current application id from session (tenant scope). Defaults to 'default'."""
    return (session.get("app_id") or "").strip() or "default"


def _admin_emails() -> set:
    """Comma-separated list from env ADMIN_EMAILS (e.g. admin@example.com,other@example.com)."""
    raw = (os.getenv("ADMIN_EMAILS") or "").strip()
    return {e.strip().lower() for e in raw.split(",") if e.strip() and "@" in e.strip()}


def require_user():
    """
    Returns (email, None) if logged in, or (None, (response, status_code)) to return.
    Usage: email, err = require_user(); if err: return err
    """
    email = get_current_user_email()
    if email:
        return email, None
    return None, ({"error": "Login required"}, 401)


def require_admin():
    """
    Returns (email, None) if logged in and email is in ADMIN_EMAILS, else (None, (response, status_code)).
    Use for pipeline config write and admin overview.
    """
    email, err = require_user()
    if err:
        return None, err
    if email not in _admin_emails():
        return None, ({"error": "Admin access required"}, 403)
    return email, None
