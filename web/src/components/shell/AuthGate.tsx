"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";

import { Skeleton } from "@/components/ui/Feedback";
import { refreshAccessToken } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";

/** Restores the session from the httpOnly refresh cookie; redirects to sign-in when there is none. */
export function AuthGate({ children }: { children: React.ReactNode }) {
  const status = useAuth((s) => s.status);
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (status === "unknown") void refreshAccessToken();
    if (status === "anonymous") router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [status, router, pathname]);

  if (status !== "authenticated") {
    return <div className="mx-auto max-w-md p-10"><Skeleton lines={4} /></div>;
  }
  return <>{children}</>;
}
