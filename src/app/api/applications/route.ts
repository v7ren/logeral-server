import { NextRequest, NextResponse } from "next/server";

const BACKEND = process.env.GENIN_BACKEND_URL || process.env.NEXT_PUBLIC_GENIN_BACKEND_URL || "https://3001.v7ren.com";
const PLATFORM_SECRET = process.env.GENIN_PLATFORM_SECRET;

export async function GET(request: NextRequest) {
  if (!PLATFORM_SECRET) {
    return NextResponse.json({ error: "GENIN_PLATFORM_SECRET not configured" }, { status: 503 });
  }
  const limit = request.nextUrl.searchParams.get("limit") || "50";
  const res = await fetch(`${BACKEND}/v1/applications?limit=${limit}`, {
    headers: { "X-Genin-Platform-Secret": PLATFORM_SECRET },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    return NextResponse.json(data, { status: res.status });
  }
  return NextResponse.json(data);
}

export async function POST(request: NextRequest) {
  if (!PLATFORM_SECRET) {
    return NextResponse.json({ error: "GENIN_PLATFORM_SECRET not configured" }, { status: 503 });
  }
  const body = await request.json().catch(() => ({}));
  const res = await fetch(`${BACKEND}/v1/applications`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Genin-Platform-Secret": PLATFORM_SECRET,
    },
    body: JSON.stringify({ name: body.name || "My App" }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    return NextResponse.json(data, { status: res.status });
  }
  return NextResponse.json(data, { status: 201 });
}
