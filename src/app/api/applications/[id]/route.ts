import { NextRequest, NextResponse } from "next/server";

const BACKEND = process.env.logeral_BACKEND_URL || process.env.NEXT_PUBLIC_logeral_BACKEND_URL || "https://3001.v7ren.com";
const PLATFORM_SECRET = process.env.logeral_PLATFORM_SECRET || process.env.NEXT_PUBLIC_logeral_PLATFORM_SECRET;

export async function GET(
  request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  if (!PLATFORM_SECRET) {
    return NextResponse.json({ error: "logeral_PLATFORM_SECRET not configured" }, { status: 503 });
  }
  const { id } = await params;
  if (!id) {
    return NextResponse.json({ error: "Application id required" }, { status: 400 });
  }
  const res = await fetch(`${BACKEND}/v1/applications/${encodeURIComponent(id)}`, {
    headers: { "X-logeral-Platform-Secret": PLATFORM_SECRET },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    return NextResponse.json(data, { status: res.status });
  }
  return NextResponse.json(data);
}

export async function PATCH(
  request: NextRequest,
  { params }: { params: Promise<{ id: string }> }
) {
  if (!PLATFORM_SECRET) {
    return NextResponse.json({ error: "logeral_PLATFORM_SECRET not configured" }, { status: 503 });
  }
  const { id } = await params;
  if (!id) {
    return NextResponse.json({ error: "Application id required" }, { status: 400 });
  }
  const body = await request.json().catch(() => ({}));
  const res = await fetch(`${BACKEND}/v1/applications/${encodeURIComponent(id)}`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      "X-logeral-Platform-Secret": PLATFORM_SECRET,
    },
    body: JSON.stringify({
      name: body.name,
      oauth_mode: body.oauth_mode,
      google_client_id: body.google_client_id,
      google_client_secret: body.google_client_secret,
    }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    return NextResponse.json(data, { status: res.status });
  }
  return NextResponse.json(data);
}
