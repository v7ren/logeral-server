"""
REST API for Genin applications (Clerk-style): create app (get API keys), get/update app (BYOK vs hosted OAuth).
- Create: requires GENIN_PLATFORM_SECRET (dashboard only).
- Get/Update: requires X-Genin-Secret or Authorization: Bearer sk_xxx (app secret).
"""
import os
from flask import Blueprint, request, jsonify

from app_db import (
    create_application,
    get_application_by_secret,
    get_application_by_id,
    update_application,
    list_applications,
)

apps_bp = Blueprint("apps", __name__, url_prefix="/v1/applications")


def _platform_secret() -> str:
    return (os.getenv("GENIN_PLATFORM_SECRET") or os.getenv("PLATFORM_SECRET") or "").strip()


def _require_platform_secret():
    """Returns (None, None) if valid, else (response, status)."""
    secret = (
        request.headers.get("X-Genin-Platform-Secret")
        or (request.headers.get("Authorization") or "").replace("Bearer ", "").strip()
    )
    if not secret or secret != _platform_secret():
        return jsonify({"error": "Unauthorized"}), 401
    return None, None


def _require_app_secret():
    """Returns (app_dict, None) or (None, (response, status))."""
    secret = (
        request.headers.get("X-Genin-Secret")
        or (request.headers.get("Authorization") or "").replace("Bearer ", "").strip()
    )
    if not secret or not secret.startswith("sk_"):
        return None, (jsonify({"error": "Missing or invalid X-Genin-Secret or Authorization: Bearer sk_xxx"}), 401)
    app = get_application_by_secret(secret)
    if not app:
        return None, (jsonify({"error": "Invalid secret"}), 401)
    return app, None


@apps_bp.route("", methods=["POST"])
def create_app():
    """
    Create a new application. Requires GENIN_PLATFORM_SECRET (dashboard).
    Body: { "name": "My App" }
    Returns: { "id", "name", "publishable_key", "secret", "verified_login_secret", "oauth_mode" }
    Show secret and verified_login_secret once; they are not returned again.
    """
    err_resp = _require_platform_secret()
    if err_resp[0] is not None:
        return err_resp[0], err_resp[1]
    data = request.get_json(force=True, silent=True) or {}
    name = (data.get("name") or "").strip() or "My App"
    app = create_application(name)
    return jsonify(app), 201


@apps_bp.route("", methods=["GET"])
def list_apps():
    """List applications. Requires GENIN_PLATFORM_SECRET (dashboard)."""
    err_resp = _require_platform_secret()
    if err_resp[0] is not None:
        return err_resp[0], err_resp[1]
    limit = min(100, max(1, int(request.args.get("limit", 50))))
    apps = list_applications(limit=limit)
    return jsonify({"applications": apps})


def _app_to_response(app):
    """Build public app dict (no secret)."""
    return {
        "id": app["id"],
        "name": app["name"],
        "publishable_key": app["publishable_key"],
        "oauth_mode": app.get("oauth_mode") or "byok",
        "google_client_id": app.get("google_client_id") if app.get("oauth_mode") == "hosted" else None,
        "google_callback_url": app.get("google_callback_url") if app.get("oauth_mode") == "hosted" else None,
        "created_at": app.get("created_at"),
    }


@apps_bp.route("/me", methods=["GET"])
def get_current_app():
    """Get current application (by secret). Returns app without secret value."""
    app, err = _require_app_secret()
    if err:
        return err[0], err[1]
    return jsonify(_app_to_response(app))


@apps_bp.route("/me", methods=["PATCH"])
def update_current_app():
    """
    Update current application (by secret).
    Body: { "name", "oauth_mode": "byok"|"hosted", "google_client_id", "google_client_secret", "google_callback_url" }
    """
    app, err = _require_app_secret()
    if err:
        return err[0], err[1]
    data = request.get_json(force=True, silent=True) or {}
    om = data.get("oauth_mode")
    if om is not None and isinstance(om, str):
        om = (om.strip().lower() if om.strip().lower() in ("byok", "hosted") else None)
    update_application(
        app["id"],
        name=data.get("name"),
        oauth_mode=om,
        google_client_id=data.get("google_client_id"),
        google_client_secret=data.get("google_client_secret"),
        google_callback_url=data.get("google_callback_url"),
    )
    updated = get_application_by_id(app["id"])
    return jsonify(_app_to_response(updated))


@apps_bp.route("/<app_id>", methods=["GET"])
def get_app_by_id(app_id):
    """Get application by id. Requires GENIN_PLATFORM_SECRET (dashboard)."""
    err_resp = _require_platform_secret()
    if err_resp[0] is not None:
        return err_resp[0], err_resp[1]
    app = get_application_by_id(app_id)
    if not app:
        return jsonify({"error": "Application not found"}), 404
    return jsonify(_app_to_response(app))


@apps_bp.route("/<app_id>", methods=["PATCH"])
def update_app_by_id(app_id):
    """
    Update application by id. Requires GENIN_PLATFORM_SECRET (dashboard).
    Body: { "name", "oauth_mode", "google_client_id", "google_client_secret", "google_callback_url" }
    """
    err_resp = _require_platform_secret()
    if err_resp[0] is not None:
        return err_resp[0], err_resp[1]
    app = get_application_by_id(app_id)
    if not app:
        return jsonify({"error": "Application not found"}), 404
    data = request.get_json(force=True, silent=True) or {}
    om = data.get("oauth_mode")
    if om is not None and isinstance(om, str):
        om = (om.strip().lower() if om.strip().lower() in ("byok", "hosted") else None)
    update_application(
        app_id,
        name=data.get("name"),
        oauth_mode=om,
        google_client_id=data.get("google_client_id"),
        google_client_secret=data.get("google_client_secret"),
        google_callback_url=data.get("google_callback_url"),
    )
    updated = get_application_by_id(app_id)
    return jsonify(_app_to_response(updated))
