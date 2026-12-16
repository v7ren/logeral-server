from typing import Optional

from flask import session


def get_current_user_email() -> Optional[str]:
    """Email of the logged-in user. The session is the only source; never take it from the request."""
    return session.get("email") or None


def get_current_app_id() -> str:
    return session.get("app_id") or "default"


def start_session(email: str, app_id: str) -> None:
    session.clear()
    session["app_id"] = app_id
    session["email"] = email
    session.permanent = True
