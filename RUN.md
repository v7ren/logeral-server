# Run the Genin platform (full stack)

One-time setup, then one command to run backend + dashboard.

## 1. Backend (.env)

```bash
cd genin-server/backend
cp .env.example .env
```

Edit `backend/.env` and set at least:

- **FLASK_SECRET_KEY** – long random string (e.g. `openssl rand -hex 32`)
- **FRONTEND_URL** – e.g. `https://v7ren.com` (user app) or `http://localhost:3000` (local)
- **GENIN_PLATFORM_SECRET** – long random string (same as dashboard, for creating apps)
- **GENIN_ENCRYPTION_KEY** (optional) – long random string to encrypt stored Google OAuth secrets (defaults to FLASK_SECRET_KEY)

Optional for global or Hosted Google OAuth:

- GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_CALLBACK_URL (= `https://3001.v7ren.com/auth/oauth/google/callback`)

## 2. Python backend deps

```bash
cd genin-server/backend
pip install -r requirements.txt
```

## 3. Dashboard (.env.local)

```bash
cd genin-server
cp .env.example .env.local
```

Edit `.env.local`:

- **GENIN_BACKEND_URL** – `https://3001.v7ren.com`
- **NEXT_PUBLIC_GENIN_BACKEND_URL** – `https://3001.v7ren.com` (for app settings page)
- **GENIN_PLATFORM_SECRET** – same value as in `backend/.env`

## 4. Run everything

From **genin-server** root:

```bash
npm install
npm run dev:all
```

- Backend: https://3001.v7ren.com (production) or http://localhost:3001 (local)  
- Dashboard: https://3002.v7ren.com (production) or http://localhost:3002 (local)  

Or run separately:

- Terminal 1: `npm run backend` (backend on 3001)
- Terminal 2: `npm run dev` (Next.js on 3002)

## 5. Use the dashboard

1. Open https://3002.v7ren.com (or http://localhost:3002) → **Open dashboard**
2. **Create application** → copy **publishable key** (pk_), **secret** (sk_), **verified login secret**
3. In **App settings** (paste sk_ to load): choose **BYOK** or **Hosted**
   - **Hosted**: add Google Client ID, Client Secret, Callback URL = `https://3001.v7ren.com/auth/oauth/google/callback` (add this URI in Google Cloud Console)

## 6. Stored Google OAuth (encryption)

- Google client **secret** is encrypted at rest with **Fernet** (AES + HMAC) using **GENIN_ENCRYPTION_KEY** (or FLASK_SECRET_KEY).
- A **SHA-256 hash** of the plaintext secret is stored for integrity; decryption is verified against it.
- Client ID and callback URL are stored in plain text (non-secret).
