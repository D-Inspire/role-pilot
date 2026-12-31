"use client";

import { CvDesigner } from "@/components/cv/CvDesigner";
import { PageHeader } from "@/components/ui/Card";

export default function CvDesignPage() {
  return (
    <>
      <PageHeader title="CV design" description="Choose how your tailored CVs look: layout, colours, font and which sections appear, in which order." />
      <CvDesigner />
    </>
  );
}
