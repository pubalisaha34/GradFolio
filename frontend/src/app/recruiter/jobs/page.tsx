"use client";

/** The recruiter's job postings: status, applicants, edit, close and delete. */

import { Plus } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { api } from "@/lib/api";
import { formatCtc, type JobForm, type JobStatus, type RecruiterJob } from "@/lib/jobs";
import { useApi } from "@/lib/use-api";

const STATUS_LABEL: Record<JobStatus, string> = {
  draft: "Draft",
  pending_approval: "Waiting for approval",
  open: "Open",
  closed: "Closed",
};

/** The edit form for a job, as the API returned it (used to change only its status). */
function toForm(job: RecruiterJob, status: JobForm["status"]): JobForm {
  return {
    title: job.title,
    description: job.description,
    location: job.location,
    ctc_lpa: job.ctc_lpa,
    application_deadline: job.application_deadline,
    status,
    required_skills: job.required_skills,
    preferred_skills: job.preferred_skills,
    min_cgpa: job.min_cgpa,
    max_active_backlogs: job.max_active_backlogs,
    eligible_grad_year: job.eligible_grad_year,
    eligible_department_ids: job.eligible_departments.map((d) => d.department_id),
    min_experience_months: job.min_experience_months,
    preferred_certifications: job.preferred_certifications,
  };
}

export default function RecruiterJobsPage() {
  const jobs = useApi<RecruiterJob[]>("/recruiter/jobs");
  const [error, setError] = useState<string | null>(null);

  async function run(action: () => Promise<unknown>) {
    setError(null);
    try {
      await action();
      jobs.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    }
  }

  const setStatus = (job: RecruiterJob, status: JobForm["status"]) =>
    run(() => api(`/recruiter/jobs/${job.job_id}`, { method: "PUT", body: JSON.stringify(toForm(job, status)) }));

  return (
    <>
      <PageHeader title="Jobs" subtitle="Post jobs with their skills and eligibility rules." />
      <div className="flex max-w-5xl flex-col gap-4 p-8">
        <div className="flex items-center gap-4">
          <Button asChild>
            <Link href="/recruiter/jobs/new">
              <Plus className="size-4" /> Post a job
            </Link>
          </Button>
          {error && <p className="text-sm text-destructive">{error}</p>}
        </div>

        {jobs.loading && !jobs.data && <p className="text-muted-foreground">Loading…</p>}
        {jobs.error && <p className="text-destructive">{jobs.error}</p>}
        {jobs.data?.length === 0 && <p className="text-muted-foreground">You have not posted any jobs yet.</p>}

        {jobs.data?.map((job) => (
          <Card key={job.job_id} className="py-4">
            <CardContent className="flex flex-wrap items-center gap-4">
              <div className="min-w-56 flex-1">
                <p className="font-semibold">{job.title}</p>
                <p className="text-sm text-muted-foreground">
                  {[job.location, formatCtc(job.ctc_lpa), job.min_cgpa && `CGPA ≥ ${Number(job.min_cgpa)}`]
                    .filter(Boolean)
                    .join(" · ")}
                </p>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {job.required_skills.map((s) => (
                    <Badge key={s} variant="secondary">
                      {s}
                    </Badge>
                  ))}
                </div>
              </div>
              <div className="text-right text-sm">
                <Badge variant={job.status === "open" ? "default" : "outline"}>{STATUS_LABEL[job.status]}</Badge>
                <p className="mt-1 text-muted-foreground">
                  {job.applicant_count} applicant{job.applicant_count === 1 ? "" : "s"}
                </p>
              </div>
              <div className="flex gap-2">
                <Button variant="outline" size="sm" asChild>
                  <Link href={`/recruiter/jobs/edit?id=${job.job_id}`}>Edit</Link>
                </Button>
                {job.status === "open" ? (
                  <Button variant="outline" size="sm" onClick={() => setStatus(job, "closed")}>
                    Close
                  </Button>
                ) : (
                  <Button variant="outline" size="sm" onClick={() => setStatus(job, "open")}>
                    Open
                  </Button>
                )}
                {job.applicant_count === 0 && (
                  <Button
                    variant="ghost"
                    size="sm"
                    className="text-destructive"
                    onClick={() => run(() => api(`/recruiter/jobs/${job.job_id}`, { method: "DELETE" }))}
                  >
                    Delete
                  </Button>
                )}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>
    </>
  );
}
