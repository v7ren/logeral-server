import { createHash, timingSafeEqual } from "node:crypto";
import { NextRequest, NextResponse } from "next/server";

const digest = (value: string) => createHash("sha256").update(value).digest();

function passwordFrom(header: string | null): string {
  if (!header?.startsWith("Basic ")) return "";
  const credentials = Buffer.from(header.slice(6), "base64").toString();
  return credentials.slice(credentials.indexOf(":") + 1);
}

/** The API routes act with the platform secret, so everything behind this gate is admin access. */
export function proxy(req: NextRequest) {
  const expected = process.env.DASHBOARD_PASSWORD;
  if (!expected) {
    return NextResponse.json({ error: "DASHBOARD_PASSWORD is not set" }, { status: 503 });
  }
  if (!timingSafeEqual(digest(passwordFrom(req.headers.get("authorization"))), digest(expected))) {
    return new NextResponse("Password required", {
      status: 401,
      headers: { "WWW-Authenticate": 'Basic realm="Logeral dashboard"' },
    });
  }
  // Browsers attach Basic credentials to cross-site requests too.
  const site = req.headers.get("sec-fetch-site");
  if (req.method !== "GET" && site && site !== "same-origin") {
    return NextResponse.json({ error: "Cross-site request refused" }, { status: 403 });
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/dashboard/:path*", "/api/:path*"],
};
