import { applicationsApi } from "@/lib/backend";

export async function PATCH(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return applicationsApi(`/${encodeURIComponent(id)}`, {
    method: "PATCH",
    body: await request.json().catch(() => ({})),
  });
}
