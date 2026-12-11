"use client";

import { yupResolver } from "@hookform/resolvers/yup";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useForm } from "react-hook-form";
import * as yup from "yup";

import { BrandMark } from "@/components/ui/BrandMark";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Feedback";
import { Input, PasswordInput } from "@/components/ui/Field";
import { api, errorCode, errorDetails, errorMessage } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/store";

const schema = yup.object({
  email: yup.string().email("Enter a valid email").required("Email is required"),
  password: yup.string().required("Password is required"),
});
type Form = yup.InferType<typeof schema>;

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const [error, setError] = useState<string | null>(null);
  const { register, handleSubmit, formState } = useForm<Form>({ resolver: yupResolver(schema) });

  const onSubmit = async (values: Form) => {
    setError(null);
    try {
      const r = await api.post<{ access_token: string }>("/auth/login", { ...values, client: "web" });
      useAuth.getState().setToken(r.data.access_token);
      const next = params.get("next");
      router.replace(next && next.startsWith("/") && !next.startsWith("//") ? next : "/dashboard");
    } catch (e) {
      if (errorCode(e) === "email_not_verified") {
        // The server has just emailed a fresh code — continue on the verification page.
        const details = errorDetails(e) ?? {};
        const q = new URLSearchParams({ email: String(details.email ?? values.email) });
        if (typeof details.dev_verification_code === "string") q.set("dev", details.dev_verification_code);
        router.replace(`/verify-email?${q.toString()}`);
        return;
      }
      setError(errorMessage(e, "Sign-in failed"));
    }
  };

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
      {error && <Notice tone="danger">{error}</Notice>}
      <Input label="Email" type="email" autoComplete="email" {...register("email")} error={formState.errors.email?.message} />
      <PasswordInput label="Password" autoComplete="current-password" {...register("password")}
        error={formState.errors.password?.message} />
      <p className="-mt-2 text-right text-sm"><Link href="/forgot-password">Forgot password?</Link></p>
      <Button type="submit" className="w-full" loading={formState.isSubmitting}>Sign in</Button>
      <p className="text-center text-sm text-text-muted">New here? <Link href="/register">Create your account</Link></p>
    </form>
  );
}

export default function LoginPage() {
  return (
    <main id="main" className="flex min-h-screen items-center justify-center p-4">
      <div className="w-full max-w-sm rounded-lg border border-border bg-surface p-6 shadow-soft">
        <BrandMark size={44} className="mb-4" />
        <h1 className="text-xl font-semibold">Sign in to RolePilot</h1>
        <p className="mb-6 mt-1 text-sm text-text-muted">Your voice and job search, always under your control.</p>
        <Suspense><LoginForm /></Suspense>
      </div>
    </main>
  );
}
