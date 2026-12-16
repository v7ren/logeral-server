"""Run with: python -m unittest"""
import base64
import hashlib
import hmac
import json
import os
import tempfile
import time
import unittest
from unittest import mock

os.environ.update(
    DATA_DIR=tempfile.mkdtemp(),
    FLASK_SECRET_KEY="test-" * 8,
    LOGERAL_PLATFORM_SECRET="platform-secret",
    FRONTEND_URL="https://app.example",
    ALLOWED_ORIGINS="",
    LOGERAL_VERIFIED_LOGIN_SECRET="",
    COOKIE_DOMAIN="",
    COOKIE_SECURE="0",
    COOKIE_SAMESITE="",
    PROXY_COUNT="",
    SMTP_HOST="",
)

import app_db
import auth
from app import app
from limiter import limiter

limiter.enabled = False
PLATFORM = {"X-Logeral-Platform-Secret": "platform-secret"}
PASSWORD = "correct horse"


def make_app(**changes):
    created = app.test_client().post("/v1/applications", json={"name": "Test"}, headers=PLATFORM).get_json()
    app_db.update_application(created["id"], **changes)
    return created


def make_hosted_app():
    return make_app(oauth_mode="hosted", google_client_id="id", google_client_secret="secret")


def key(tenant):
    return {"X-Logeral-Client-Id": tenant["publishable_key"]}


def verified_login(client, tenant, email, secret=None, exp=60, redirect_uri="https://app.example/done"):
    claims = json.dumps({"email": email, "exp": time.time() + exp}).encode()
    payload = base64.urlsafe_b64encode(claims).decode().rstrip("=")
    secret = secret or tenant["verified_login_secret"]
    signature = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).digest()
    token = f"{payload}.{base64.urlsafe_b64encode(signature).decode().rstrip('=')}"
    query = {"pk": tenant["publishable_key"], "token": token, "redirect_uri": redirect_uri}
    return client.get("/auth/verified-login", query_string=query)


def csrf(client):
    return {"X-CSRF-Token": client.get("/api/csrf-token").get_json()["csrf_token"]}


def register(client, tenant, email):
    return client.post("/auth/register", json={"email": email, "password": PASSWORD}, headers=key(tenant))


class AuthTest(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    def login(self, tenant, email, password):
        return self.client.post("/auth/login", json={"email": email, "password": password}, headers=key(tenant))

    def test_register_login_logout(self):
        tenant = make_app()
        self.assertEqual(register(self.client, tenant, "A@example.com").status_code, 201)
        self.assertEqual(self.client.get("/auth/me").get_json()["user"]["email"], "a@example.com")
        self.assertEqual(register(self.client, tenant, "a@example.com").status_code, 400)
        self.client.post("/auth/logout")
        self.assertEqual(self.client.get("/auth/me").status_code, 401)
        self.assertEqual(self.login(tenant, "a@example.com", "wrong password").status_code, 401)
        self.assertEqual(self.login(tenant, "a@example.com", PASSWORD).status_code, 200)
        self.assertEqual(self.login(make_app(), "a@example.com", PASSWORD).status_code, 401)

    def test_unknown_publishable_key_is_rejected(self):
        self.assertEqual(register(self.client, {"publishable_key": "pk_nope"}, "a@example.com").status_code, 400)

    def test_old_default_secret_never_works(self):
        app_db.ensure_default_application()
        with app_db._connect() as conn, conn:
            conn.execute(
                "UPDATE applications SET secret_hash = ? WHERE id = 'default'",
                (app_db._hash_secret("sk_default_placeholder"),),
            )
        res = self.client.get("/v1/applications/me", headers={"Authorization": "Bearer sk_default_placeholder"})
        self.assertEqual(res.status_code, 401)

    def test_applications_api_needs_a_secret(self):
        tenant = make_app()
        self.assertEqual(self.client.get("/v1/applications").status_code, 401)
        self.assertEqual(self.client.get("/v1/applications", headers=PLATFORM).status_code, 200)
        with mock.patch.dict(os.environ, LOGERAL_PLATFORM_SECRET=""):
            self.assertEqual(self.client.get("/v1/applications").status_code, 401)
        me = self.client.get("/v1/applications/me", headers={"Authorization": f"Bearer {tenant['secret']}"})
        self.assertEqual(me.get_json()["id"], tenant["id"])

    def test_set_password_needs_the_account_owner(self):
        tenant, other = make_app(), make_app()
        owner = app.test_client()
        self.assertEqual(verified_login(owner, tenant, "g@example.com").status_code, 302)

        res = self.client.post("/auth/request-set-password", json={"email": "g@example.com"}, headers=csrf(self.client))
        self.assertEqual(res.status_code, 401)
        # The link proves the caller reads that mailbox, so outside debug mode it only ever goes there.
        res = owner.post("/auth/request-set-password", json={}, headers=csrf(owner))
        self.assertEqual(res.status_code, 503)
        self.assertNotIn("verification_link", res.get_json())

        links = []
        with mock.patch.object(auth, "_send_set_password_email", lambda to, link: not links.append(link)):
            self.assertEqual(owner.post("/auth/request-set-password", json={}, headers=csrf(owner)).status_code, 200)
        body = {"token": links[0].split("set_password_token=")[1], "new_password": PASSWORD}
        # The link is bound to its application, whatever session opens it.
        register(self.client, other, "x@example.com")
        for expected in (200, 400):
            res = self.client.post("/auth/confirm-set-password", json=body, headers=csrf(self.client))
            self.assertEqual(res.status_code, expected)
        self.assertEqual(self.login(tenant, "g@example.com", PASSWORD).status_code, 200)
        self.assertEqual(self.login(other, "g@example.com", PASSWORD).status_code, 401)

    def test_google_only_user_cannot_use_password_login(self):
        tenant = make_app()
        verified_login(self.client, tenant, "g@example.com")
        self.assertEqual(self.login(tenant, "g@example.com", "").status_code, 401)

    def test_verified_login_checks_token_and_redirect(self):
        tenant = make_app()
        self.assertEqual(verified_login(self.client, tenant, "a@example.com", secret="wrong").status_code, 400)
        self.assertEqual(verified_login(self.client, tenant, "a@example.com", exp=-60).status_code, 400)
        for uri in ("https://evil.example/", "https://app.example.evil.example/", "https://app.example\\@evil.example/"):
            res = verified_login(self.client, tenant, "a@example.com", redirect_uri=uri)
            self.assertEqual(res.status_code, 400, uri)
        self.assertEqual(self.client.get("/auth/me").status_code, 401)

    def test_starting_google_keeps_the_session_in_its_application(self):
        mine, target = make_app(), make_hosted_app()
        register(app.test_client(), target, "victim@example.com")
        register(self.client, mine, "victim@example.com")
        self.client.patch("/auth/me", json={"name": "Attacker"})

        res = self.client.get("/auth/google", query_string={"pk": target["publishable_key"]})
        self.assertEqual(res.status_code, 302)
        self.assertEqual(self.client.get("/auth/me").get_json()["user"]["name"], "Attacker")

    def google_callback(self, tenant, userinfo, state=None):
        self.client.get("/auth/google", query_string={"pk": tenant["publishable_key"], "next": "/profile"})
        with self.client.session_transaction() as s:
            state = state or s["oauth"]["state"]
        with mock.patch("httpx.Client") as http:
            google = http.return_value.__enter__.return_value
            google.post.return_value.json.return_value = {"access_token": "t"}
            google.get.return_value.json.return_value = userinfo
            return self.client.get("/auth/oauth/google/callback", query_string={"state": state, "code": "c"})

    def test_google_callback(self):
        tenant = make_hosted_app()
        user = {"email": "g@example.com", "verified_email": True, "name": "G"}
        self.assertEqual(self.google_callback(tenant, user, state="forged").status_code, 400)
        self.assertEqual(self.google_callback(tenant, {**user, "verified_email": False}).status_code, 400)
        res = self.google_callback(tenant, user)
        self.assertEqual(res.headers["Location"], "https://app.example/api/auth/session-callback?next=/profile")
        self.assertEqual(self.client.get("/auth/me").get_json()["user"]["name"], "G")

    def test_csrf_and_json_only(self):
        tenant = make_app()
        register(self.client, tenant, "a@example.com")
        self.assertEqual(self.client.post("/auth/change-password", json={}).status_code, 403)
        body = json.dumps({"email": "a@example.com", "password": PASSWORD})
        res = self.client.post("/auth/login", data=body, content_type="text/plain", headers=key(tenant))
        self.assertEqual(res.status_code, 401)

    def test_safe_next_path(self):
        self.assertEqual(auth._safe_next_path("/chat?x=1"), "/chat")
        for bad in (None, "", "chat", "//evil.example", "/\\evil.example", "/\t/evil.example", "https://evil.example"):
            self.assertEqual(auth._safe_next_path(bad), "/", bad)

    def test_rate_limit(self):
        limiter.enabled = True
        try:
            codes = [self.client.post("/auth/login", json={}).status_code for _ in range(11)]
        finally:
            limiter.enabled = False
        self.assertEqual(codes[-1], 429)


if __name__ == "__main__":
    unittest.main()
