"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import { BrandMark } from "@/components/ui/BrandMark";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Feedback";
import { Input } from "@/components/ui/Field";
import { api, errorMessage } from "@/lib/api/client";
import type { ResendCodeResult } from "@/lib/api/types";
import { useAuth } from "@/lib/auth/store";

const RESEND_SECONDS = 60;

function VerifyForm() {
  const router = useRouter();
  const params = useSearchParams();
  const email = params.get("email") ?? "";
  const [code, setCode] = useState("");
  const [devCode, setDevCode] = useState(params.get("dev"));
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [wait, setWait] = useState(RESEND_SECONDS);

  useEffect(() => {
    if (wait <= 0) return;
    const t = setTimeout(() => setWait((w) => w - 1), 1000);
    return () => clearTimeout(t);
  }, [wait]);

  if (!email) {
    return (
      <div className="space-y-4">
        <Notice tone="danger">We don&apos;t know which email to verify. Sign in again and we&apos;ll send you a new code.</Notice>
        <p className="text-center text-sm"><Link href="/login">Back to sign in</Link></p>
      </div>
    );
  }

  const verify = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!/^\d{6}$/.test(code)) {
      setError("Enter the 6-digit code from the email");
      return;
    }
    setBusy(true);
    try {
      const r = await api.post<{ access_token: string }>("/auth/email/verify", { email, code, client: "web" });
      useAuth.getState().setToken(r.data.access_token);
      router.replace("/onboarding");
    } catch (err) {
      setError(errorMessage(err, "Couldn't verify the code"));
      setBusy(false);
    }
  };

  const resend = async () => {
    setError(null);
    setInfo(null);
    try {
      const r = (await api.post<ResendCodeResult>("/auth/email/resend", { email })).data;
      setInfo(r.message);
      setWait(r.retry_after_seconds || RESEND_SECONDS);
      if (r.dev_verification_code) setDevCode(r.dev_verification_code);
    } catch (err) {
      setError(errorMessage(err, "Couldn't send a new code"));
    }
  };

  return (
    <form onSubmit={verify} className="space-y-4" noValidate>
      <p className="text-sm text-text-muted">We sent a 6-digit code to <strong className="text-text">{email}</strong>. It expires in 15 minutes.</p>
      {error && <Notice tone="danger">{error}</Notice>}
      {info && <Notice tone="success">{info}</Notice>}
      {devCode && (
        <Notice tone="warning" title="Development mode">
          Email isn&apos;t configured on this server, so here&apos;s your code: <strong>{devCode}</strong>
        </Notice>
      )}
      <Input label="Verification code" inputMode="numeric" autoComplete="one-time-code" maxLength={6}
        value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))} />
      <Button type="submit" className="w-full" loading={busy}>Verify email</Button>
      <p className="text-center text-sm text-text-muted">
        Didn&apos;t get it? Check your spam folder, or{" "}
        {wait > 0 ? <span>resend in {wait}s</span> : (
          <button type="button" className="text-primary underline underline-offset-2 hover:decoration-2" onClick={resend}>
            send a new code
          </button>
        )}
      </p>
      <p className="text-center text-sm"><Link href="/login">Back to sign in</Link></p>
    </form>
  );
}

export default function VerifyEmailPage() {
  return (
    <main id="main" className="flex min-h-screen items-center justify-center p-4">
      <div className="w-full max-w-sm rounded-lg border border-border bg-surface p-6 shadow-soft">
        <BrandMark size={44} className="mb-4" />
        <h1 className="mb-2 text-xl font-semibold">Verify your email</h1>
        <Suspense><VerifyForm /></Suspense>
      </div>
    </main>
  );
}
