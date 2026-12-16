"""
/v1/applications: create and configure applications.

Creating, listing and editing by id need the platform secret (the dashboard has it).
/me is for an application editing itself with its own sk_ key.
"""
import os
import secrets

from flask import Blueprint, request

from app_db import (
    create_application,
    get_application_by_id,
    get_application_by_secret,
    get_google_redirect_uri_for_app,
    list_applications,
    update_application,
)
from user_db import count_users

apps_bp = Blueprint("apps", __name__, url_prefix="/v1/applications")

EDITABLE_FIELDS = ("name", "oauth_mode", "google_client_id", "google_client_secret")


def _bearer() -> str:
    return request.headers.get("Authorization", "").removeprefix("Bearer ").strip()


def _platform_error():
    """Return an error response, or None when the platform secret is valid."""
    expected = os.getenv("LOGERAL_PLATFORM_SECRET", "").strip()
    sent = request.headers.get("X-Logeral-Platform-Secret", "").strip() or _bearer()
    if not expected or not secrets.compare_digest(sent.encode(), expected.encode()):
        return {"error": "Unauthorized"}, 401
    return None


def _json_object() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def _to_response(app):
    hosted = app["oauth_mode"] == "hosted"
    return {
        "id": app["id"],
        "name": app["name"],
        "publishable_key": app["publishable_key"],
        "oauth_mode": app["oauth_mode"],
        "google_client_id": app["google_client_id"] if hosted else None,
        "google_redirect_uri": get_google_redirect_uri_for_app(app["id"]),
        "google_client_secret_configured": hosted and bool(app["google_client_secret_enc"]),
        "users_count": count_users(app["id"]),
        "created_at": app["created_at"],
    }


def _update(app_id: str):
    data = _json_object()
    changes = {k: data[k] for k in EDITABLE_FIELDS if data.get(k) is not None}
    if not all(isinstance(v, str) for v in changes.values()):
        return {"error": "Fields must be strings"}, 400
    if changes.get("oauth_mode", "byok") not in ("byok", "hosted"):
        return {"error": "oauth_mode must be byok or hosted"}, 400
    update_application(app_id, **changes)
    return _to_response(get_application_by_id(app_id))


@apps_bp.route("", methods=["POST"])
def create_app():
    """The response is the only time secret and verified_login_secret are returned."""
    if err := _platform_error():
        return err
    return create_application(str(_json_object().get("name") or "")), 201


@apps_bp.route("", methods=["GET"])
def list_apps():
    if err := _platform_error():
        return err
    limit = min(100, max(1, request.args.get("limit", 50, type=int)))
    return {"applications": [_to_response(app) for app in list_applications(limit)]}


@apps_bp.route("/me", methods=["GET", "PATCH"])
def current_app():
    app = get_application_by_secret(request.headers.get("X-Logeral-Secret", "").strip() or _bearer())
    if not app:
        return {"error": "Missing or invalid secret key"}, 401
    return _update(app["id"]) if request.method == "PATCH" else _to_response(app)


@apps_bp.route("/<app_id>", methods=["GET", "PATCH"])
def app_by_id(app_id):
    if err := _platform_error():
        return err
    app = get_application_by_id(app_id)
    if not app:
        return {"error": "Application not found"}, 404
    return _update(app_id) if request.method == "PATCH" else _to_response(app)
