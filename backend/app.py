import os

from dotenv import load_dotenv

load_dotenv()

from flask import Flask
from flask_cors import CORS
from werkzeug.middleware.proxy_fix import ProxyFix

from apps_api import apps_bp
from auth import auth_bp, trusted_origins
from csrf_helpers import ensure_csrf_token_in_session, validate_csrf
from limiter import limiter

SESSION_LIFETIME = 86400 * 7


def _flag(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes"}


app = Flask(__name__)

app.secret_key = os.getenv("FLASK_SECRET_KEY", "").strip()
if len(app.secret_key) < 32:
    raise RuntimeError("Set FLASK_SECRET_KEY to a random string of at least 32 characters (openssl rand -hex 32).")

samesite = os.getenv("COOKIE_SAMESITE", "").strip().capitalize() or "Lax"
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE=samesite,
    # Browsers reject SameSite=None cookies that are not Secure.
    SESSION_COOKIE_SECURE=samesite == "None" or _flag("COOKIE_SECURE"),
    SESSION_COOKIE_DOMAIN=os.getenv("COOKIE_DOMAIN", "").strip() or None,
    PERMANENT_SESSION_LIFETIME=SESSION_LIFETIME,
)

# Without this, every client behind a reverse proxy shares one rate limit.
proxy_count = int(os.getenv("PROXY_COUNT") or 0)
if proxy_count:
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=proxy_count, x_proto=proxy_count)

limiter.init_app(app)
CORS(
    app,
    origins=trusted_origins(),
    supports_credentials=True,
    allow_headers=["Content-Type", "X-CSRF-Token", "X-Logeral-Client-Id"],
)


@app.before_request
def check_csrf():
    ensure_csrf_token_in_session()
    return validate_csrf()


@app.after_request
def set_csrf_cookie(response):
    response.set_cookie(
        "XSRF-TOKEN",
        ensure_csrf_token_in_session(),
        max_age=SESSION_LIFETIME,
        samesite=app.config["SESSION_COOKIE_SAMESITE"],
        secure=app.config["SESSION_COOKIE_SECURE"],
        domain=app.config["SESSION_COOKIE_DOMAIN"],
    )
    return response


app.register_blueprint(auth_bp)
app.register_blueprint(apps_bp)


@app.route("/api/csrf-token")
def csrf_token():
    return {"csrf_token": ensure_csrf_token_in_session()}


@app.route("/health")
def health():
    return {"ok": True}


if __name__ == "__main__":
    app.run(host=os.getenv("HOST") or "127.0.0.1", port=int(os.getenv("PORT") or 3001), debug=_flag("FLASK_DEBUG"))
