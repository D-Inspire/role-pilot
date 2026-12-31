"use client";

import { useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { MailboxesPanel } from "@/components/mail/MailboxesPanel";
import { PageHeader } from "@/components/ui/Card";

const ERRORS: Record<string, string> = {
  authorization_cancelled: "Connecting was cancelled.", access_denied: "Permission wasn't granted, so nothing was connected.",
  invalid_oauth_state: "That sign-in link expired. Choose Connect again.",
};

function Mailboxes() {
  const params = useSearchParams();
  const connected = params.get("connected");
  const error = params.get("error");
  const banner = connected
    ? { tone: "success" as const, text: `Connected ${params.get("email") ?? connected}. Nothing was sent.` }
    : error ? { tone: "danger" as const, text: params.get("message") ?? ERRORS[error] ?? `Couldn't connect (${error}).` } : null;
  return (
    <>
      <PageHeader title="Mailboxes" description="Connect your own email account so RolePilot can send applications from it — only after you confirm each one." />
      <MailboxesPanel banner={banner} />
    </>
  );
}

export default function MailboxesPage() {
  return <Suspense><Mailboxes /></Suspense>;
}
