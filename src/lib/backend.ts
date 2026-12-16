import { NextResponse } from "next/server";

/** Forward a request to the backend's /v1/applications API with the platform secret. Server only. */
export async function applicationsApi(path: string, init?: { method: string; body: unknown }) {
  const secret = process.env.LOGERAL_PLATFORM_SECRET;
  if (!secret) {
    return NextResponse.json({ error: "LOGERAL_PLATFORM_SECRET is not set" }, { status: 503 });
  }
  const base = process.env.LOGERAL_BACKEND_URL || "http://localhost:3001";
  try {
    const res = await fetch(`${base}/v1/applications${path}`, {
      method: init?.method,
      headers: { "Content-Type": "application/json", "X-Logeral-Platform-Secret": secret },
      body: init && JSON.stringify(init.body),
      cache: "no-store",
    });
    return NextResponse.json(await res.json(), { status: res.status });
  } catch (err) {
    console.error("Backend request failed:", err);
    return NextResponse.json({ error: "Backend unreachable" }, { status: 502 });
  }
}
