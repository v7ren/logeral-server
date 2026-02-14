"use client";

import { useEffect } from "react";
import { useRouter, useParams } from "next/navigation";

export default function AppSettingsRedirect() {
  const router = useRouter();
  const params = useParams();
  const id = params.id as string;
  useEffect(() => {
    if (id) router.replace(`/dashboard?app=${encodeURIComponent(id)}`);
  }, [router, id]);
  return (
    <div className="flex min-h-screen items-center justify-center bg-zinc-50">
      <p className="text-sm text-zinc-500">Redirecting to dashboard…</p>
    </div>
  );
}
