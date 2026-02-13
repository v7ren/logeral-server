# Logeral-server

**Logeral platform**: Next.js app + core auth backend (Clerk-style). Run this as the auth provider; user projects use `Logeral-auth` and point here.

- **`backend/`** — Core LogeralAuth server (Flask, SQLite): applications (API keys), session, user DB per app, `/auth/*`, `/v1/applications`.
- **`src/`** — Platform UI: dashboard to create applications (get **pk_** / **sk_** keys), choose **BYOK** or **Hosted** OAuth, and store Google credentials per app.

## Quick run (full platform)

See **[RUN.md](./RUN.md)** for step-by-step setup. Then from `Logeral-server`:

```bash
npm install
npm run dev:all
```

- Backend: https://3001.v7ren.com (production) or http://localhost:3001 (local)  
- Dashboard: https://3002.v7ren.com (production) or http://localhost:3002 (local)  

See [docs/DOMAINS.md](../docs/DOMAINS.md) for the three-domain setup (v7ren.com, 3001.v7ren.com, 3002.v7ren.com).

## Setup (manual)

### Next.js (platform UI)

```bash
npm install
cp .env.example .env.local
# Edit .env.local: Logeral_BACKEND_URL, Logeral_PLATFORM_SECRET
npm run dev
```

Runs at [https://3002.v7ren.com](https://3002.v7ren.com) (production) or http://localhost:3002 (local).

### Backend (core auth server)

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
# Edit .env: FLASK_SECRET_KEY, FRONTEND_URL, Logeral_PLATFORM_SECRET, optional Logeral_ENCRYPTION_KEY, GOOGLE_*
python app.py
```

Backend runs at **https://3001.v7ren.com** (production) or http://localhost:3001 (local). User apps set `NEXT_PUBLIC_AUTH_BASE_URL` to this URL.

## Scripts

- `npm run dev` — Next.js development server
- `npm run build` — Production build
- `npm run start` — Run production Next.js server
- `npm run lint` — ESLint
- `npm run backend` — Run Flask backend from repo root
- `npm run dev:all` — Run backend + Next.js (concurrently)

## Clerk-style flow

1. **Dashboard** (`/dashboard`): Create an application → you get **publishable key** (`pk_xxx`), **secret key** (`sk_xxx`), and **verified login secret** (for BYOK). Save them; the secret is shown once.
2. **BYOK (Bring your own keys)**: In app settings, leave OAuth mode as BYOK. Put `Logeral_PUBLISHABLE_KEY`, `Logeral_VERIFIED_LOGIN_SECRET`, and your Google OAuth keys in the **user's app** .env. The user's app does Google OAuth and sends a signed token to `/auth/verified-login?pk=pk_xxx`.
3. **Hosted OAuth**: In app settings, set OAuth mode to Hosted and add Google Client ID, Secret, and Callback URL. Logeral stores the secret **encrypted** (Fernet) and a **SHA-256 hash** for integrity; the backend runs Google OAuth for that app when you use `/auth/google?pk=pk_xxx`.
4. **User's app** (Logeral-auth): Set `NEXT_PUBLIC_AUTH_BASE_URL` to this backend, `Logeral_PUBLISHABLE_KEY` to `pk_xxx`, and `Logeral_VERIFIED_LOGIN_SECRET` to the value from the dashboard. For login/register, the client sends `X-Logeral-Client-Id: pk_xxx` so the backend scopes the session to that application.
