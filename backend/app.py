"""
Main Flask app: auth (Google OAuth + email/password), session, CSRF, CORS.
User data is stored in users.db in this directory.
"""
import os

from dotenv import load_dotenv
load_dotenv()

from flask import Flask
from flask_cors import CORS

from csrf_helpers import ensure_csrf_token_in_session, validate_csrf
from auth import auth_bp
from apps_api import apps_bp

app = Flask(__name__)

# Session and CORS
app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-change-in-production")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["PERMANENT_SESSION_LIFETIME"] = 86400 * 7  # 7 days

# Cookie settings: support cross-origin (e.g. frontend v7ren.com, backend 3001.v7ren.com)
_cookie_samesite = (os.getenv("COOKIE_SAMESITE", "Lax") or "Lax").strip()
if _cookie_samesite.lower() == "none":
    _cookie_samesite = "None"
    app.config["SESSION_COOKIE_SECURE"] = True  # SameSite=None requires Secure
else:
    app.config["SESSION_COOKIE_SECURE"] = os.getenv("COOKIE_SECURE", "0").strip().lower() in {"1", "true", "yes"}
app.config["SESSION_COOKIE_SAMESITE"] = _cookie_samesite
_domain = (os.getenv("COOKIE_DOMAIN", "") or "").strip()
if _domain:
    app.config["SESSION_COOKIE_DOMAIN"] = _domain
else:
    # When frontend and backend are on different ports (e.g. 3000 vs 3001), the session cookie
    # must have Domain=localhost so the browser sends it to both. Otherwise middleware on 3000
    # never sees the cookie and redirects logged-in users to sign-in.
    _frontend = (os.getenv("FRONTEND_URL", "") or "").strip().lower()
    if "localhost" in _frontend or "127.0.0.1" in _frontend:
        app.config["SESSION_COOKIE_DOMAIN"] = "localhost"

frontend_origin = os.getenv("FRONTEND_URL", "https://v7ren.com").rstrip("/")
CORS(
    app,
    origins=[frontend_origin, "http://127.0.0.1:3000", "http://localhost:3000", "http://127.0.0.1:3002", "http://localhost:3002", "https://v7ren.com", "https://3001.v7ren.com", "https://3002.v7ren.com"],
    supports_credentials=True,
    allow_headers=["Content-Type", "X-CSRF-Token", "Authorization", "X-logeral-Secret", "X-logeral-Client-Id", "X-logeral-Platform-Secret"],
)

# CSRF: ensure token in session and set cookie; validate on state-changing requests
@app.before_request
def before_request():
    ensure_csrf_token_in_session()
    err = validate_csrf()
    if err is not None:
        return err[0], err[1]


@app.after_request
def after_request(response):
    # Expose CSRF token in cookie for frontend (XSRF-TOKEN)
    token = ensure_csrf_token_in_session()
    if token and frontend_origin:
        kwargs = {
            "samesite": app.config["SESSION_COOKIE_SAMESITE"],
            "secure": app.config["SESSION_COOKIE_SECURE"],
            "max_age": 86400 * 7,
        }
        if app.config.get("SESSION_COOKIE_DOMAIN"):
            kwargs["domain"] = app.config["SESSION_COOKIE_DOMAIN"]
        response.set_cookie("XSRF-TOKEN", token, **kwargs)
    return response


# Auth routes: /auth/google, /auth/oauth/google/callback, /auth/login, /auth/register, /auth/logout, /auth/me, etc.
app.register_blueprint(auth_bp)
# Applications API: /v1/applications (create, list, get/update me)
app.register_blueprint(apps_bp)


@app.route("/api/csrf-token", methods=["GET"])
def csrf_token():
    """Return current CSRF token for the frontend (e.g. to send in X-CSRF-Token header)."""
    return {"csrf_token": ensure_csrf_token_in_session()}


@app.route("/health", methods=["GET"])
def health():
    return {"ok": True}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 3001)), debug=os.getenv("FLASK_ENV") != "production")
