"use client";

import { useState, useEffect } from "react";
import Link from "next/link";

type App = {
  id: string;
  name: string;
  publishable_key: string;
  oauth_mode: string;
  created_at: string | null;
};

export default function DashboardPage() {
  const [apps, setApps] = useState<App[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetch("/api/applications")
      .then((r) => {
        if (!r.ok) throw new Error(r.status === 401 ? "Unauthorized" : "Failed to load");
        return r.json();
      })
      .then((data) => setApps(data.applications || []))
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <p className="text-zinc-500">Loading applications…</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-4 p-4">
        <p className="text-red-600">{error}</p>
        <p className="text-sm text-zinc-500">
          Set GENIN_PLATFORM_SECRET in .env and pass it as NEXT_PUBLIC_GENIN_PLATFORM_SECRET for the dashboard to list apps.
        </p>
        <Link href="/" className="text-sm text-zinc-600 underline">
          Back
        </Link>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-zinc-50 p-6 dark:bg-zinc-950">
      <div className="mx-auto max-w-3xl">
        <div className="mb-8 flex items-center justify-between">
          <h1 className="text-2xl font-semibold text-zinc-900 dark:text-zinc-100">Applications</h1>
          <Link
            href="/dashboard/apps/new"
            className="rounded-lg bg-zinc-900 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900 dark:hover:bg-zinc-200"
          >
            Create application
          </Link>
        </div>

        {apps.length === 0 ? (
          <div className="rounded-xl border border-zinc-200 bg-white p-8 text-center dark:border-zinc-800 dark:bg-zinc-900">
            <p className="text-zinc-500">No applications yet.</p>
            <Link href="/dashboard/apps/new" className="mt-4 inline-block text-sm font-medium text-zinc-900 dark:text-zinc-100">
              Create your first application
            </Link>
          </div>
        ) : (
          <ul className="space-y-3">
            {apps.map((app) => (
              <li key={app.id}>
                <Link
                  href={`/dashboard/apps/${app.id}`}
                  className="block rounded-xl border border-zinc-200 bg-white p-4 transition hover:border-zinc-300 dark:border-zinc-800 dark:bg-zinc-900 dark:hover:border-zinc-700"
                >
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="font-medium text-zinc-900 dark:text-zinc-100">{app.name}</p>
                      <p className="text-xs text-zinc-500">{app.publishable_key}</p>
                    </div>
                    <span className="rounded bg-zinc-100 px-2 py-0.5 text-xs dark:bg-zinc-800">
                      {app.oauth_mode === "hosted" ? "Hosted OAuth" : "BYOK"}
                    </span>
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        )}

        <p className="mt-8 text-center text-sm text-zinc-500">
          <Link href="/" className="underline">
            Back to platform
          </Link>
        </p>
      </div>
    </div>
  );
}
