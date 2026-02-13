"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";

const BACKEND = process.env.NEXT_PUBLIC_GENIN_BACKEND_URL || "https://3001.v7ren.com";

type App = {
  id: string;
  name: string;
  publishable_key: string;
  oauth_mode: string;
  google_client_id?: string | null;
  google_callback_url?: string | null;
  created_at?: string | null;
};

function setFormFromApp(
  data: App,
  setName: (v: string) => void,
  setOauthMode: (v: "byok" | "hosted") => void,
  setGoogleClientId: (v: string) => void,
  setGoogleCallbackUrl: (v: string) => void
) {
  setName(data.name || "");
  setOauthMode((data.oauth_mode || "byok") as "byok" | "hosted");
  setGoogleClientId(data.google_client_id || "");
  setGoogleCallbackUrl(data.google_callback_url || "");
}

export default function AppSettingsPage() {
  const params = useParams();
  const id = params.id as string;
  const [secret, setSecret] = useState("");
  const [app, setApp] = useState<App | null>(null);
  const [loadedByPlatform, setLoadedByPlatform] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  const [name, setName] = useState("");
  const [oauthMode, setOauthMode] = useState<"byok" | "hosted">("byok");
  const [googleClientId, setGoogleClientId] = useState("");
  const [googleClientSecret, setGoogleClientSecret] = useState("");
  const [googleCallbackUrl, setGoogleCallbackUrl] = useState("");

  // Load app by id via dashboard API (platform secret) when opening from apps list
  useEffect(() => {
    if (!id || app || secret) return;
    setLoading(true);
    setError(null);
    fetch(`/api/applications/${encodeURIComponent(id)}`)
      .then((r) => {
        if (!r.ok) return r.json().then((d) => Promise.reject(new Error(d.error || "Failed to load")));
        return r.json();
      })
      .then((data) => {
        setApp(data);
        setFormFromApp(data, setName, setOauthMode, setGoogleClientId, setGoogleCallbackUrl);
        setLoadedByPlatform(true);
      })
      .catch(() => {
        // Not found or server error – user can enter secret instead
      })
      .finally(() => setLoading(false));
  }, [id]);

  // Load app by secret when user enters secret (e.g. from create-app page or direct link)
  useEffect(() => {
    if (!secret || !id) return;
    setLoading(true);
    setError(null);
    fetch(`${BACKEND}/v1/applications/me`, {
      headers: { "X-Genin-Secret": secret },
    })
      .then((r) => {
        if (!r.ok) return r.json().then((d) => Promise.reject(new Error(d.error || "Invalid secret or app not found")));
        return r.json();
      })
      .then((data) => {
        setApp(data);
        setFormFromApp(data, setName, setOauthMode, setGoogleClientId, setGoogleCallbackUrl);
        setLoadedByPlatform(false);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [id, secret]);

  async function handleLoad(e: React.FormEvent) {
    e.preventDefault();
    if (!secret.trim()) return;
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${BACKEND}/v1/applications/me`, {
        headers: { "X-Genin-Secret": secret.trim() },
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Invalid secret");
      setApp(data);
      setFormFromApp(data, setName, setOauthMode, setGoogleClientId, setGoogleCallbackUrl);
      setLoadedByPlatform(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load");
    } finally {
      setLoading(false);
    }
  }

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      if (loadedByPlatform && id) {
        const res = await fetch(`/api/applications/${encodeURIComponent(id)}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: name || undefined,
            oauth_mode: oauthMode,
            google_client_id: oauthMode === "hosted" ? googleClientId || undefined : undefined,
            google_client_secret: oauthMode === "hosted" && googleClientSecret ? googleClientSecret : undefined,
            google_callback_url: oauthMode === "hosted" ? googleCallbackUrl || undefined : undefined,
          }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Failed to save");
        setApp(data);
        setFormFromApp(data, setName, setOauthMode, setGoogleClientId, setGoogleCallbackUrl);
      } else {
        if (!secret.trim()) throw new Error("Enter your app secret to save");
        const res = await fetch(`${BACKEND}/v1/applications/me`, {
          method: "PATCH",
          headers: {
            "Content-Type": "application/json",
            "X-Genin-Secret": secret.trim(),
          },
          body: JSON.stringify({
            name: name || undefined,
            oauth_mode: oauthMode,
            google_client_id: oauthMode === "hosted" ? googleClientId || undefined : undefined,
            google_client_secret: oauthMode === "hosted" && googleClientSecret ? googleClientSecret : undefined,
            google_callback_url: oauthMode === "hosted" ? googleCallbackUrl || undefined : undefined,
          }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Failed to save");
        setApp(data);
        setFormFromApp(data, setName, setOauthMode, setGoogleClientId, setGoogleCallbackUrl);
      }
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save");
    } finally {
      setLoading(false);
    }
  }

  if (!app && !secret) {
    return (
      <div className="min-h-screen bg-zinc-50 p-6 dark:bg-zinc-950">
        <div className="mx-auto max-w-md">
          <h1 className="mb-6 text-2xl font-semibold text-zinc-900 dark:text-zinc-100">App settings</h1>
          {id && loading ? (
            <p className="mb-4 text-sm text-zinc-500">Loading…</p>
          ) : (
            <>
          <p className="mb-4 text-sm text-zinc-500">
            Enter your application secret key (sk_xxx) to load and edit settings. Get it from the create-app success page.
          </p>
          <form onSubmit={handleLoad} className="space-y-4">
            <input
              type="password"
              value={secret}
              onChange={(e) => setSecret(e.target.value)}
              placeholder="sk_..."
              className="w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 font-mono text-sm dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100"
            />
            {error && <p className="text-sm text-red-600">{error}</p>}
            <button
              type="submit"
              disabled={loading || !secret.trim()}
              className="rounded-lg bg-zinc-900 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800 disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
            >
              {loading ? "Loading…" : "Load"}
            </button>
          </form>
            </>
          )}
          <Link href="/dashboard" className="mt-6 inline-block text-sm text-zinc-500 underline">
            Back to dashboard
          </Link>
        </div>
      </div>
    );
  }

  if (!app && secret) {
    return (
      <div className="min-h-screen bg-zinc-50 p-6 dark:bg-zinc-950">
        <div className="mx-auto max-w-md">
          {loading ? (
            <p className="text-zinc-500">Loading…</p>
          ) : (
            <>
              {error && <p className="mb-4 text-sm text-red-600">{error}</p>}
              <button
                type="button"
                onClick={() => { setApp(null); setSecret(""); }}
                className="rounded-lg border border-zinc-300 px-4 py-2 text-sm dark:border-zinc-700"
              >
                Enter a different secret
              </button>
            </>
          )}
          <Link href="/dashboard" className="mt-6 inline-block text-sm text-zinc-500 underline">
            Back to dashboard
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-zinc-50 p-6 dark:bg-zinc-950">
      <div className="mx-auto max-w-2xl">
        <div className="mb-6 flex items-center justify-between">
          <h1 className="text-2xl font-semibold text-zinc-900 dark:text-zinc-100">{app!.name}</h1>
          <Link href="/dashboard" className="text-sm text-zinc-500 underline">
            Dashboard
          </Link>
        </div>

        <form onSubmit={handleSave} className="space-y-6">
          <div>
            <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Name</label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="mt-1 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300">OAuth mode</label>
            <div className="mt-2 flex gap-4">
              <label className="flex items-center gap-2">
                <input
                  type="radio"
                  name="oauth_mode"
                  checked={oauthMode === "byok"}
                  onChange={() => setOauthMode("byok")}
                />
                <span>BYOK</span>
                <span className="text-xs text-zinc-500">Bring your own keys (client app holds Google OAuth)</span>
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="radio"
                  name="oauth_mode"
                  checked={oauthMode === "hosted"}
                  onChange={() => setOauthMode("hosted")}
                />
                <span>Hosted</span>
                <span className="text-xs text-zinc-500">Store Google OAuth on Genin</span>
              </label>
            </div>
          </div>

          {oauthMode === "hosted" && (
            <>
              <div>
                <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Google Client ID</label>
                <input
                  type="text"
                  value={googleClientId}
                  onChange={(e) => setGoogleClientId(e.target.value)}
                  placeholder="xxx.apps.googleusercontent.com"
                  className="mt-1 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 font-mono text-sm dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Google Client Secret</label>
                <input
                  type="password"
                  value={googleClientSecret}
                  onChange={(e) => setGoogleClientSecret(e.target.value)}
                  placeholder="Leave blank to keep existing"
                  className="mt-1 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 font-mono text-sm dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-zinc-700 dark:text-zinc-300">Google Callback URL</label>
                <input
                  type="url"
                  value={googleCallbackUrl}
                  onChange={(e) => setGoogleCallbackUrl(e.target.value)}
                  placeholder="https://auth.genin.com/oauth/google/callback"
                  className="mt-1 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 font-mono text-sm dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100"
                />
              </div>
            </>
          )}

          {error && <p className="text-sm text-red-600">{error}</p>}
          {saved && <p className="text-sm text-green-600">Saved.</p>}
          <button
            type="submit"
            disabled={loading}
            className="rounded-lg bg-zinc-900 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800 disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
          >
            {loading ? "Saving…" : "Save"}
          </button>
        </form>

        <div className="mt-8 rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-900">
          <p className="text-xs font-medium text-zinc-500">Publishable key</p>
          <p className="mt-1 font-mono text-sm">{app!.publishable_key}</p>
        </div>
      </div>
    </div>
  );
}
