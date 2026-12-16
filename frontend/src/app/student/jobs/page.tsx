"use client";

/**
 * "Jobs and matches" for students (DFD 6.0).
 *
 * Left: open jobs. The eligibility check is shown on its own (a badge with the reason),
 * separately from the Job Match Score, which only exists for eligible jobs.
 * Right: the selected job with the full match explanation and the Apply button.
 * The selected job is kept in the address (?job=3) so it can be linked from the dashboard.
 */

import { MapPin, Route } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { BackToList } from "@/components/mobile-view";
import { MatchExplanation } from "@/components/jobs/match-explanation";
import { FactorStrip } from "@/components/jobs/why-match";
import { scoreColor } from "@/components/score-ring";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { formatCtc, type StudentJobCard, type StudentJobDetail } from "@/lib/jobs";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";
import { revealDetail } from "@/lib/reveal";

export default function StudentJobsPage() {
  return (
    <>
      <PageHeader
        title="Jobs and matches"
        subtitle="Eligibility is checked first. Eligible jobs are ranked by your Job Match Score."
      />
      {/* useSearchParams needs a Suspense boundary (it reads the address at runtime). */}
      <Suspense fallback={<p className="p-8 text-muted-foreground">Loading jobs…</p>}>
        <JobsBrowser />
      </Suspense>
    </>
  );
}

function JobsBrowser() {
  const jobs = useApi<StudentJobCard[]>("/jobs");
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();

  if (jobs.loading && !jobs.data) return <p className="p-8 text-muted-foreground">Loading jobs…</p>;
  if (!jobs.data) return <p className="p-8 text-destructive">Could not load jobs: {jobs.error}</p>;
  if (jobs.data.length === 0) return <p className="p-8 text-muted-foreground">No open jobs right now. Check back soon.</p>;

  const selectedId = Number(params.get("job")) || jobs.data[0].job_id;
  // Phones and tablets show the list and the chosen job as two screens; picking a job opens it.
  const detailOpen = params.has("job");
  const select = (id: number) => {
    router.replace(`${pathname}?job=${id}`, { scroll: false });
    revealDetail("job-detail");
  };

  return (
    <div className="grid gap-6 p-8 xl:grid-cols-5">
      <ul className={cn("flex flex-col gap-3 xl:col-span-2", detailOpen && "max-lg:hidden")}>
        {jobs.data.map((job) => (
          <li key={job.job_id}>
            <button
              onClick={() => select(job.job_id)}
              className={cn(
                "w-full rounded-xl border bg-card p-4 text-left transition-colors hover:border-primary",
                job.job_id === selectedId && "border-primary ring-1 ring-primary",
              )}
            >
              <div className="flex items-start gap-3">
                <div className="min-w-0 flex-1">
                  <p className="truncate font-semibold">{job.title}</p>
                  <p className="truncate text-sm text-muted-foreground">
                    {[job.company_name, job.location, formatCtc(job.ctc_lpa)].filter(Boolean).join(" · ")}
                  </p>
                </div>
                {job.match_score !== null && (
                  <span className="text-xl font-bold" style={{ color: scoreColor(Number(job.match_score)) }}>
                    {Math.round(Number(job.match_score))}
                    <span className="text-xs font-normal text-muted-foreground">/100</span>
                  </span>
                )}
              </div>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                {job.is_eligible ? (
                  <Badge className="bg-success-soft text-success">Eligible</Badge>
                ) : (
                  <Badge className="bg-danger-soft text-destructive">Not eligible: {job.ineligibility_reasons.join(", ")}</Badge>
                )}
                {job.is_eligible && (
                  <span className="text-xs text-muted-foreground">
                    {job.matched_count} skills matched · {job.partial_count} related · {job.missing_count} missing
                  </span>
                )}
                {job.application && <Badge variant="secondary">You applied: {job.application.status}</Badge>}
              </div>
              {job.is_eligible && <FactorStrip factors={job.factors} />}
            </button>
          </li>
        ))}
      </ul>

      <div
        id="job-detail"
        className={cn("scroll-mt-20 max-lg:flex max-lg:flex-col max-lg:gap-3 xl:col-span-3", !detailOpen && "max-lg:hidden")}
      >
        <BackToList label="All jobs" onClick={() => router.replace(pathname, { scroll: false })} />
        {/* `key` reloads the panel when another job is picked. */}
        <JobPanel key={selectedId} jobId={selectedId} onApplied={jobs.reload} />
      </div>
    </div>
  );
}

function JobPanel({ jobId, onApplied }: { jobId: number; onApplied: () => void }) {
  const detail = useApi<StudentJobDetail>(`/jobs/${jobId}`);
  const [applying, setApplying] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (detail.loading && !detail.data) return <p className="text-muted-foreground">Loading…</p>;
  if (!detail.data) return <p className="text-destructive">Could not load this job: {detail.error}</p>;
  const { job, match, application, can_apply, cannot_apply_reason, why_match } = detail.data;

  async function apply() {
    setApplying(true);
    setError(null);
    try {
      await api(`/jobs/${jobId}/apply`, { method: "POST" });
      await detail.reload();
      onApplied();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not apply");
    } finally {
      setApplying(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-xl">{job.title}</CardTitle>
        <CardDescription className="flex flex-wrap items-center gap-x-3">
          <span>{job.company_name}</span>
          {job.location && (
            <span className="flex items-center gap-1">
              <MapPin className="size-3" /> {job.location}
            </span>
          )}
          {job.ctc_lpa && <span>{formatCtc(job.ctc_lpa)}</span>}
          {job.application_deadline && <span>Apply by {job.application_deadline}</span>}
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-6">
        <div className="flex flex-wrap items-center gap-4">
          <Button onClick={apply} disabled={!can_apply || applying}>
            {applying ? "Applying…" : application && application.status !== "withdrawn" ? "Applied" : "Apply"}
          </Button>
          {cannot_apply_reason && <p className="text-sm text-muted-foreground">{cannot_apply_reason}</p>}
          {error && <p className="text-sm text-destructive">{error}</p>}
          <Link
            href={`/student/roadmap?job=${job.job_id}`}
            className="ml-auto flex items-center gap-1 text-sm font-medium text-primary hover:underline"
          >
            <Route className="size-4" /> Skill-gap roadmap for this job
          </Link>
        </div>

        {/* 1. The hard gate, shown on its own */}
        <section>
          <h3 className="mb-2 font-semibold">Eligibility</h3>
          <ul className="grid gap-1 text-sm text-muted-foreground sm:grid-cols-2">
            <li>Minimum CGPA: {job.min_cgpa ? Number(job.min_cgpa) : "none"}</li>
            <li>Max active backlogs: {job.max_active_backlogs ?? "no limit"}</li>
            <li>Graduation year: {job.eligible_grad_year ?? "any"}</li>
            <li>
              Departments: {job.eligible_departments.length ? job.eligible_departments.map((d) => d.code).join(", ") : "all"}
            </li>
          </ul>
          <p className={cn("mt-2 text-sm font-medium", match.is_eligible ? "text-success" : "text-destructive")}>
            {match.is_eligible ? "You meet every eligibility rule." : `Not eligible: ${match.ineligibility_reasons.join(", ")}`}
          </p>
        </section>

        {/* 2. The match score and why (only for eligible students) */}
        {match.is_eligible && <MatchExplanation match={match} why={why_match} />}

        <section>
          <h3 className="mb-2 font-semibold">About the job</h3>
          {job.description && <p className="text-sm whitespace-pre-line">{job.description}</p>}
          <div className="mt-3 flex flex-wrap gap-2">
            {job.required_skills.map((s) => (
              <Badge key={s}>{s}</Badge>
            ))}
            {job.preferred_skills.map((s) => (
              <Badge key={s} variant="outline">
                {s} (preferred)
              </Badge>
            ))}
          </div>
          {(job.min_experience_months || job.preferred_certifications.length > 0) && (
            <p className="mt-3 text-sm text-muted-foreground">
              {job.min_experience_months ? `Experience wanted: ${job.min_experience_months} months. ` : ""}
              {job.preferred_certifications.length ? `Valued certifications: ${job.preferred_certifications.join(", ")}.` : ""}
            </p>
          )}
        </section>
      </CardContent>
    </Card>
  );
}
