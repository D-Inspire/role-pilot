"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { SentMessages } from "@/components/mail/SentMessages";
import { PageHeader } from "@/components/ui/Card";

function Sent() {
  const application = useSearchParams().get("application");
  return (
    <>
      <PageHeader title="Sent messages" description="Application emails RolePilot sent from your mailbox, exactly as they went out. Replies arrive in your own inbox."
        actions={application ? <Link href="/applications/sent" className="inline-flex min-h-11 items-center px-3">Show all</Link> : undefined} />
      <SentMessages applicationId={application} />
    </>
  );
}

export default function SentPage() {
  return <Suspense><Sent /></Suspense>;
}
