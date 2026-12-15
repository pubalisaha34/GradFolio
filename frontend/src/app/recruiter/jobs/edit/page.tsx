"use client";

/** Edit a job: /recruiter/jobs/edit?id=3 */

import { useSearchParams } from "next/navigation";
import { Suspense } from "react";

import { PageHeader } from "@/components/app-shell";
import { JobFormCard } from "@/components/jobs/job-form";
import { api } from "@/lib/api";
import type { JobForm, RecruiterJob } from "@/lib/jobs";
import { useApi } from "@/lib/use-api";

export default function EditJobPage() {
  return (
    <>
      <PageHeader title="Edit job" subtitle="Students' match scores update the next time they open their jobs." />
      {/* useSearchParams needs a Suspense boundary (it reads the address at runtime). */}
      <Suspense fallback={<p className="p-8 text-muted-foreground">Loading…</p>}>
        <EditJob />
      </Suspense>
    </>
  );
}

function EditJob() {
  const id = Number(useSearchParams().get("id"));
  const job = useApi<RecruiterJob>(`/recruiter/jobs/${id}`);

  if (job.loading && !job.data) return <p className="p-8 text-muted-foreground">Loading…</p>;
  if (!job.data) return <p className="p-8 text-destructive">Could not load the job: {job.error}</p>;

  async function save(form: JobForm) {
    await api(`/recruiter/jobs/${id}`, { method: "PUT", body: JSON.stringify(form) });
  }

  return (
    <div className="p-8">
      <JobFormCard job={job.data} onSubmit={save} submitLabel="Save changes" />
    </div>
  );
}
