import { applicationsApi } from "@/lib/backend";

export function GET() {
  return applicationsApi("?limit=100");
}

export async function POST(request: Request) {
  return applicationsApi("", { method: "POST", body: await request.json().catch(() => ({})) });
}
