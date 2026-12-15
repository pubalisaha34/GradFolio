"use client";

/** Post a new job. */

import { useRouter } from "next/navigation";

import { PageHeader } from "@/components/app-shell";
import { JobFormCard } from "@/components/jobs/job-form";
import { api } from "@/lib/api";
import type { JobForm } from "@/lib/jobs";

export default function NewJobPage() {
  const router = useRouter();

  async function create(form: JobForm) {
    await api("/recruiter/jobs", { method: "POST", body: JSON.stringify(form) });
    router.push("/recruiter/jobs");
  }

  return (
    <>
      <PageHeader title="Post a job" subtitle="Save as a draft first if you are not ready to publish it." />
      <div className="p-8">
        <JobFormCard onSubmit={create} submitLabel="Save job" />
      </div>
    </>
  );
}
