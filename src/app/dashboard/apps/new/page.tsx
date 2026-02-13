"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

export default function NewAppPage() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<{
    id: string;
    name: string;
    publishable_key: string;
    secret: string;
    verified_login_secret: string;
    oauth_mode: string;
  } | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await fetch("/api/applications", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: name || "My App" }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Failed to create");
      setCreated(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create");
    } finally {
      setLoading(false);
    }
  }

  if (created) {
    return (
      <div className="min-h-screen bg-zinc-50 p-6 dark:bg-zinc-950">
        <div className="mx-auto max-w-2xl">
          <h1 className="mb-2 text-2xl font-semibold text-zinc-900 dark:text-zinc-100">Application created</h1>
          <p className="mb-6 text-zinc-500">Save these keys. The secret and verified_login_secret are only shown once.</p>
          <div className="space-y-4 rounded-xl border border-amber-200 bg-amber-50/50 p-6 dark:border-amber-800 dark:bg-amber-950/20">
            <div>
              <label className="text-xs font-medium text-zinc-500">Publishable key (safe in frontend)</label>
              <p className="mt-1 font-mono text-sm text-zinc-900 dark:text-zinc-100">{created.publishable_key}</p>
            </div>
            <div>
              <label className="text-xs font-medium text-zinc-500">Secret key (server-side only)</label>
              <p className="mt-1 font-mono text-sm text-zinc-900 dark:text-zinc-100">{created.secret}</p>
            </div>
            <div>
              <label className="text-xs font-medium text-zinc-500">Verified login secret (BYOK: give to client app .env as GENIN_VERIFIED_LOGIN_SECRET)</label>
              <p className="mt-1 font-mono text-sm text-zinc-900 dark:text-zinc-100">{created.verified_login_secret}</p>
            </div>
          </div>
          <div className="mt-6 flex gap-4">
            <Link
              href={`/dashboard/apps/${created.id}`}
              className="rounded-lg bg-zinc-900 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900"
            >
              Open settings
            </Link>
            <Link href="/dashboard" className="rounded-lg border border-zinc-300 px-4 py-2 text-sm dark:border-zinc-700">
              Back to dashboard
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-zinc-50 p-6 dark:bg-zinc-950">
      <div className="mx-auto max-w-md">
        <h1 className="mb-6 text-2xl font-semibold text-zinc-900 dark:text-zinc-100">Create application</h1>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="name" className="block text-sm font-medium text-zinc-700 dark:text-zinc-300">
              Application name
            </label>
            <input
              id="name"
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="My App"
              className="mt-1 w-full rounded-lg border border-zinc-300 bg-white px-3 py-2 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100"
            />
          </div>
          {error && <p className="text-sm text-red-600">{error}</p>}
          <div className="flex gap-3">
            <button
              type="submit"
              disabled={loading}
              className="rounded-lg bg-zinc-900 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800 disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
            >
              {loading ? "Creating…" : "Create"}
            </button>
            <Link href="/dashboard" className="rounded-lg border border-zinc-300 px-4 py-2 text-sm dark:border-zinc-700">
              Cancel
            </Link>
          </div>
        </form>
      </div>
    </div>
  );
}
