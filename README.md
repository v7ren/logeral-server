# logeral-server

A small self-hosted auth server for several apps at once. Each app gets its own API keys and its own user database.

- `backend/`: Flask and SQLite. Email and password login, Google OAuth, cookie sessions.
- `src/`: Next.js dashboard for creating apps and setting up their Google sign-in.

The client SDK and an example app are in [logeral-client](https://github.com/v7ren/logeral-client).

> **Experimental.** This has not had a security audit. Read [Limits](#limits) before using it for real users.

## Run it locally

You need Python 3.10+ and Node 20.9+.

```bash
npm install
pip install -r backend/requirements.txt
cp backend/.env.example backend/.env
cp .env.example .env.local
```

Fill in:

| File | Variable | Value |
|------|----------|-------|
| `backend/.env` | `FLASK_SECRET_KEY` | `openssl rand -hex 32` |
| `backend/.env` and `.env.local` | `LOGERAL_PLATFORM_SECRET` | another random string, the same in both |
| `.env.local` | `DASHBOARD_PASSWORD` | the password for the dashboard |

Then start both:

```bash
npm run dev:all
```

The backend runs on http://localhost:3001 and the dashboard on http://localhost:3002. The browser asks for a login: leave the username empty and enter `DASHBOARD_PASSWORD`.

Run the backend tests with `cd backend && python -m unittest`.

## Google sign-in

Choose a mode per app in the dashboard.

- **Bring your own keys**: your app holds the Google credentials and runs the OAuth flow. It then sends the user to `/auth/verified-login` with a token signed with the app's verified login secret. The SDK does this for you.
- **Hosted**: this server holds the Google credentials, encrypted with Fernet, and runs the flow. Add the redirect URI shown in the dashboard to your Google OAuth client.

## Deploying

- Run the backend with a WSGI server, for example `gunicorn --chdir backend app:app`. `python app.py` is for development.
- Serve everything over HTTPS and set `COOKIE_SECURE=1`.
- Your app and this server must share a parent domain, such as `app.example.com` and `auth.example.com` with `COOKIE_DOMAIN=.example.com`. Otherwise your app's server never receives the session cookie.
- Set `BACKEND_URL` and `FRONTEND_URL`, and list any other frontends in `ALLOWED_ORIGINS`.
- Behind a reverse proxy, set `PROXY_COUNT`, or all visitors share one rate limit.
- Back up the `.db` files and your `.env`. Without the encryption key, stored Google secrets are lost.

All settings are described in [`backend/.env.example`](backend/.env.example).

## Limits

- Registration does not verify the email address. Someone can register an address they don't own, and if the real owner later signs in with Google, both share that account. Don't rely on the email of a password account.
- There is no password reset.
- Hosted Google sign-in always returns to `FRONTEND_URL`, so it suits one frontend per server. Bring your own keys works with several.
- Sessions live in signed cookies for seven days. Logging out clears the cookie but cannot revoke a stolen one, and neither does changing the password.
- API keys cannot be rotated.
- Rate limits are counted per process.

## License

[MIT](LICENSE)
