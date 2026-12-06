"use client";

import { yupResolver } from "@hookform/resolvers/yup";
import Link from "next/link";
import { useState } from "react";
import { useForm } from "react-hook-form";
import * as yup from "yup";

import { BrandMark } from "@/components/ui/BrandMark";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Feedback";
import { Input } from "@/components/ui/Field";
import { api, errorMessage } from "@/lib/api/client";
import type { ForgotPasswordResult } from "@/lib/api/types";

const schema = yup.object({ email: yup.string().email("Enter a valid email").required("Email is required") });
type Form = yup.InferType<typeof schema>;

export default function ForgotPasswordPage() {
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ForgotPasswordResult | null>(null);
  const { register, handleSubmit, formState } = useForm<Form>({ resolver: yupResolver(schema) });

  const onSubmit = async (values: Form) => {
    setError(null);
    try {
      setResult((await api.post<ForgotPasswordResult>("/auth/password/forgot", values)).data);
    } catch (e) {
      setError(errorMessage(e, "Couldn't send the reset link"));
    }
  };

  return (
    <main id="main" className="flex min-h-screen items-center justify-center p-4">
      <div className="w-full max-w-sm rounded-lg border border-border bg-surface p-6 shadow-soft">
        <BrandMark size={44} className="mb-4" />
        <h1 className="text-xl font-semibold">Reset your password</h1>
        <p className="mb-6 mt-1 text-sm text-text-muted">Enter your account email and we&apos;ll send you a link to choose a new password.</p>
        {result ? (
          <div className="space-y-4">
            <Notice tone="success">{result.message}</Notice>
            {result.dev_reset_token && (
              <Notice tone="warning" title="Development mode">
                Email isn&apos;t configured on this server, so here&apos;s the link directly:{" "}
                <Link href={`/reset-password?token=${encodeURIComponent(result.dev_reset_token)}`}>Choose a new password</Link>
              </Notice>
            )}
            <p className="text-center text-sm text-text-muted"><Link href="/login">Back to sign in</Link></p>
          </div>
        ) : (
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
            {error && <Notice tone="danger">{error}</Notice>}
            <Input label="Email" type="email" autoComplete="email" {...register("email")} error={formState.errors.email?.message} />
            <Button type="submit" className="w-full" loading={formState.isSubmitting}>Send reset link</Button>
            <p className="text-center text-sm text-text-muted">Remembered it? <Link href="/login">Sign in</Link></p>
          </form>
        )}
      </div>
    </main>
  );
}
