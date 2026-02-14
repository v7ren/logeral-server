"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function NewAppRedirect() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/dashboard?create=1");
  }, [router]);
  return (
    <div className="flex min-h-screen items-center justify-center bg-zinc-50">
      <p className="text-sm text-zinc-500">Redirecting to dashboard…</p>
    </div>
  );
}
