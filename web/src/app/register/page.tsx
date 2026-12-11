"use client";

import { yupResolver } from "@hookform/resolvers/yup";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import * as yup from "yup";

import { BrandMark } from "@/components/ui/BrandMark";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Feedback";
import { Input, PasswordInput } from "@/components/ui/Field";
import { api, errorMessage } from "@/lib/api/client";
import type { RegisterResult } from "@/lib/api/types";
import { useAuth } from "@/lib/auth/store";

const schema = yup.object({
  display_name: yup.string().trim().max(120).required("Your name is required"),
  email: yup.string().email("Enter a valid email").required("Email is required"),
  password: yup.string().min(12, "Use at least 12 characters").required("Password is required"),
});
type Form = yup.InferType<typeof schema>;

export default function RegisterPage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const { register, handleSubmit, formState } = useForm<Form>({ resolver: yupResolver(schema) });

  const onSubmit = async (values: Form) => {
    setError(null);
    try {
      const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
      const user = (await api.post<RegisterResult>("/auth/register", { ...values, timezone })).data;
      if (!user.email_verified) {
        // A 6-digit code is on its way; the account is usable once the email is confirmed.
        const q = new URLSearchParams({ email: user.email });
        if (user.dev_verification_code) q.set("dev", user.dev_verification_code);
        router.replace(`/verify-email?${q.toString()}`);
        return;
      }
      const r = await api.post<{ access_token: string }>("/auth/login", { email: values.email,
        password: values.password, client: "web" });
      useAuth.getState().setToken(r.data.access_token);
      router.replace("/onboarding");
    } catch (e) {
      setError(errorMessage(e, "Registration failed"));
    }
  };

  return (
    <main id="main" className="flex min-h-screen items-center justify-center p-4">
      <div className="w-full max-w-sm rounded-lg border border-border bg-surface p-6 shadow-soft">
        <BrandMark size={44} className="mb-4" />
        <h1 className="text-xl font-semibold">Create your RolePilot account</h1>
        <p className="mb-6 mt-1 text-sm text-text-muted">Nothing is ever published or submitted without your say-so.</p>
        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
          {error && <Notice tone="danger">{error}</Notice>}
          <Input label="Your name" autoComplete="name" {...register("display_name")}
            error={formState.errors.display_name?.message} />
          <Input label="Email" type="email" autoComplete="email" {...register("email")}
            error={formState.errors.email?.message} />
          <PasswordInput label="Password" autoComplete="new-password" hint="At least 12 characters"
            {...register("password")} error={formState.errors.password?.message} />
          <Button type="submit" className="w-full" loading={formState.isSubmitting}>Create account</Button>
          <p className="text-center text-sm text-text-muted">Already registered? <Link href="/login">Sign in</Link></p>
        </form>
      </div>
    </main>
  );
}
