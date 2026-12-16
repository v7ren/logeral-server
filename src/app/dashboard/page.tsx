"use client";

import { useEffect, useId, useState } from "react";
import { ArrowLeft, Check, Copy, Plus } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

type OAuthMode = "byok" | "hosted";

type App = {
  id: string;
  name: string;
  publishable_key: string;
  oauth_mode: OAuthMode;
  google_client_id: string | null;
  google_redirect_uri: string;
  google_client_secret_configured: boolean;
  users_count: number;
};

type CreatedApp = {
  name: string;
  publishable_key: string;
  secret: string;
  verified_login_secret: string;
};

async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const res = await fetch(`/api/applications${path}`, {
    method,
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

const listApps = () => api<{ applications: App[] }>("").then((data) => data.applications);
const message = (err: unknown) => (err instanceof Error ? err.message : "Request failed");
const modeLabel = (mode: OAuthMode) => (mode === "hosted" ? "Hosted" : "BYOK");

export default function DashboardPage() {
  const [apps, setApps] = useState<App[] | null>(null);
  const [created, setCreated] = useState<CreatedApp | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    listApps().then(setApps, (err) => setError(message(err)));
  }, []);

  const selected = apps?.find((app) => app.id === selectedId);

  const create = async (name: string) => {
    setCreated(await api<CreatedApp>("", "POST", { name }));
    setApps(await listApps());
  };

  const replace = (updated: App) =>
    setApps((prev) => prev && prev.map((app) => (app.id === updated.id ? updated : app)));

  return (
    <main className="mx-auto max-w-3xl space-y-6 px-4 py-10">
      <h1 className="text-xl font-semibold">Logeral</h1>
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
      {!apps && !error && <p className="text-sm text-muted-foreground">Loading…</p>}
      {created ? (
        <NewKeys app={created} onDone={() => setCreated(null)} />
      ) : selected ? (
        <AppSettings key={selected.id} app={selected} onSaved={replace} onBack={() => setSelectedId(null)} />
      ) : (
        apps && (
          <>
            <CreateForm onCreate={create} />
            <AppList apps={apps} onSelect={setSelectedId} />
          </>
        )
      )}
    </main>
  );
}

function CreateForm({ onCreate }: { onCreate: (name: string) => Promise<void> }) {
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await onCreate(name);
      setName("");
    } catch (err) {
      setError(message(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-2">
      <Label htmlFor="new-app">New application</Label>
      <div className="flex gap-2">
        <Input id="new-app" required placeholder="Name" value={name} onChange={(e) => setName(e.target.value)} />
        <Button type="submit" disabled={busy}>
          <Plus /> Create
        </Button>
      </div>
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
    </form>
  );
}

function AppList({ apps, onSelect }: { apps: App[]; onSelect: (id: string) => void }) {
  if (apps.length === 0) return <p className="text-sm text-muted-foreground">No applications yet.</p>;
  return (
    <ul className="divide-y rounded-lg border">
      {apps.map((app) => (
        <li key={app.id}>
          <button
            type="button"
            onClick={() => onSelect(app.id)}
            className="flex w-full items-center gap-4 px-4 py-3 text-left text-sm hover:bg-muted"
          >
            <span className="min-w-0 flex-1 truncate font-medium">{app.name}</span>
            <span className="text-muted-foreground">
              {app.users_count} {app.users_count === 1 ? "user" : "users"}
            </span>
            <Badge variant="secondary">{modeLabel(app.oauth_mode)}</Badge>
          </button>
        </li>
      ))}
    </ul>
  );
}

function CopyField({ label, value }: { label: string; value: string }) {
  const id = useId();
  const [copied, setCopied] = useState(false);

  const copy = async () => {
    await navigator.clipboard.writeText(value);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="space-y-1.5">
      <Label htmlFor={id}>{label}</Label>
      <div className="flex gap-2">
        <Input id={id} readOnly value={value} className="font-mono" />
        <Button type="button" variant="outline" onClick={copy} aria-label={`Copy ${label}`}>
          {copied ? <Check /> : <Copy />} {copied ? "Copied" : "Copy"}
        </Button>
      </div>
    </div>
  );
}

function NewKeys({ app, onDone }: { app: CreatedApp; onDone: () => void }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Keys for {app.name}</CardTitle>
        <CardDescription>Copy both secrets now. They are not shown again.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <CopyField label="Publishable key" value={app.publishable_key} />
        <CopyField label="Secret key" value={app.secret} />
        <CopyField label="Verified login secret" value={app.verified_login_secret} />
        <Button onClick={onDone}>I have saved them</Button>
      </CardContent>
    </Card>
  );
}

const MODES: { value: OAuthMode; title: string; help: string }[] = [
  { value: "byok", title: "Bring your own keys", help: "Your app talks to Google and sends a signed token here." },
  { value: "hosted", title: "Hosted", help: "This server talks to Google with the credentials below." },
];

function AppSettings({ app, onSaved, onBack }: { app: App; onSaved: (app: App) => void; onBack: () => void }) {
  const [name, setName] = useState(app.name);
  const [mode, setMode] = useState(app.oauth_mode);
  const [clientId, setClientId] = useState(app.google_client_id ?? "");
  const [clientSecret, setClientSecret] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<{ error: boolean; text: string } | null>(null);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setStatus(null);
    try {
      const google = mode === "hosted" && {
        google_client_id: clientId,
        // Left out when empty, which keeps the stored secret.
        google_client_secret: clientSecret || undefined,
      };
      onSaved(await api<App>(`/${app.id}`, "PATCH", { name, oauth_mode: mode, ...google }));
      setClientSecret("");
      setStatus({ error: false, text: "Saved" });
    } catch (err) {
      setStatus({ error: true, text: message(err) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <Button variant="ghost" onClick={onBack}>
        <ArrowLeft /> Applications
      </Button>
      <Card>
        <CardHeader>
          <CardTitle>{app.name}</CardTitle>
          <CardDescription>
            {app.users_count} {app.users_count === 1 ? "user" : "users"}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={save} className="space-y-5">
            <CopyField label="Publishable key" value={app.publishable_key} />
            <div className="space-y-1.5">
              <Label htmlFor="name">Name</Label>
              <Input id="name" required value={name} onChange={(e) => setName(e.target.value)} />
            </div>
            <fieldset className="space-y-2">
              <legend className="mb-2 text-sm font-medium">Google sign-in</legend>
              {MODES.map(({ value, title, help }) => (
                <label key={value} className="flex gap-3 rounded-lg border p-3 has-[:checked]:border-primary">
                  <input type="radio" name="mode" checked={mode === value} onChange={() => setMode(value)} />
                  <span>
                    <span className="block font-medium">{title}</span>
                    <span className="text-muted-foreground">{help}</span>
                  </span>
                </label>
              ))}
            </fieldset>
            {mode === "hosted" && (
              <>
                <div className="space-y-1.5">
                  <Label htmlFor="client-id">Google client ID</Label>
                  <Input id="client-id" required value={clientId} onChange={(e) => setClientId(e.target.value)} />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="client-secret">Google client secret</Label>
                  <Input
                    id="client-secret"
                    type="password"
                    autoComplete="off"
                    required={!app.google_client_secret_configured}
                    placeholder={app.google_client_secret_configured ? "Stored. Leave empty to keep it." : ""}
                    value={clientSecret}
                    onChange={(e) => setClientSecret(e.target.value)}
                  />
                </div>
                <CopyField label="Redirect URI to add in Google Cloud Console" value={app.google_redirect_uri} />
              </>
            )}
            <div className="flex items-center gap-3">
              <Button type="submit" disabled={busy}>
                Save
              </Button>
              {status && (
                <p role="status" className={status.error ? "text-destructive" : "text-muted-foreground"}>
                  {status.text}
                </p>
              )}
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
