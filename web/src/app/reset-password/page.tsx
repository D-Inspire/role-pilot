"use client";

import { yupResolver } from "@hookform/resolvers/yup";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useForm } from "react-hook-form";
import * as yup from "yup";

import { BrandMark } from "@/components/ui/BrandMark";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Feedback";
import { PasswordInput } from "@/components/ui/Field";
import { api, errorMessage } from "@/lib/api/client";

const schema = yup.object({
  new_password: yup.string().min(12, "Use at least 12 characters").required("Choose a new password"),
  confirm: yup.string().oneOf([yup.ref("new_password")], "Passwords don't match").required("Repeat the new password"),
});
type Form = yup.InferType<typeof schema>;

function ResetForm() {
  const token = useSearchParams().get("token");
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<string | null>(null);
  const { register, handleSubmit, formState } = useForm<Form>({ resolver: yupResolver(schema) });

  if (!token) {
    return (
      <div className="space-y-4">
        <Notice tone="danger">This reset link is incomplete. Open the link from your email again, or request a new one.</Notice>
        <p className="text-center text-sm"><Link href="/forgot-password">Request a new link</Link></p>
      </div>
    );
  }
  if (done) {
    return (
      <div className="space-y-4">
        <Notice tone="success">{done}</Notice>
        <Link href="/login" className="block text-center text-sm">Sign in</Link>
      </div>
    );
  }

  const onSubmit = async (values: Form) => {
    setError(null);
    try {
      const r = await api.post<{ message: string }>("/auth/password/reset", { token, new_password: values.new_password });
      setDone(r.data.message);
    } catch (e) {
      setError(errorMessage(e, "Couldn't reset your password"));
    }
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
      {error && (
        <Notice tone="danger">{error} <Link href="/forgot-password">Request a new link</Link></Notice>
      )}
      <PasswordInput label="New password" autoComplete="new-password" hint="At least 12 characters"
        {...register("new_password")} error={formState.errors.new_password?.message} />
      <PasswordInput label="Repeat new password" autoComplete="new-password"
        {...register("confirm")} error={formState.errors.confirm?.message} />
      <Button type="submit" className="w-full" loading={formState.isSubmitting}>Set new password</Button>
    </form>
  );
}

export default function ResetPasswordPage() {
  return (
    <main id="main" className="flex min-h-screen items-center justify-center p-4">
      <div className="w-full max-w-sm rounded-lg border border-border bg-surface p-6 shadow-soft">
        <BrandMark size={44} className="mb-4" />
        <h1 className="text-xl font-semibold">Choose a new password</h1>
        <p className="mb-6 mt-1 text-sm text-text-muted">You&apos;ll be signed out everywhere and can sign in with the new password.</p>
        <Suspense><ResetForm /></Suspense>
      </div>
    </main>
  );
}
