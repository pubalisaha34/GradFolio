"use client";

/**
 * Student dashboard (mockup 1).
 *
 * What is live in this version: the welcome header, the indicative Resume Quality and
 * ATS-style scores (from the newest verified resume), profile completeness, active
 * applications, open jobs with the eligibility check, and application status.
 * Domain Readiness (module 5) shows the top domains.
 * Open jobs show the Job Match Score from the matching engine (module 7) and link to the explanation.
 */

import Link from "next/link";

import { PageHeader } from "@/components/app-shell";
import { ReadinessSummary } from "@/components/domain/readiness-summary";
import { ScoreRing } from "@/components/score-ring";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { ApplicationStatus, StudentDashboard } from "@/lib/api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

const STATUS_STYLE: Record<ApplicationStatus, { label: string; dot: string; text: string }> = {
  applied: { label: "Applied", dot: "bg-muted-foreground", text: "text-muted-foreground" },
  shortlisted: { label: "Shortlisted", dot: "bg-success", text: "text-success" },
  interviewing: { label: "Interviewing", dot: "bg-primary", text: "text-primary" },
  selected: { label: "Selected", dot: "bg-success", text: "text-success" },
  rejected: { label: "Not selected", dot: "bg-destructive", text: "text-destructive" },
  withdrawn: { label: "Withdrawn", dot: "bg-muted-foreground", text: "text-muted-foreground" },
};

export default function StudentDashboardPage() {
  const { data, error, loading } = useApi<StudentDashboard>("/students/me/dashboard");

  if (loading) return <p className="p-8 text-muted-foreground">Loading your dashboard…</p>;
  if (error || !data) return <p className="p-8 text-destructive">Could not load the dashboard: {error}</p>;

  const firstName = data.full_name.split(" ")[0];
  const subtitle = [
    data.department_name,
    data.graduation_year && `Batch ${data.graduation_year}`,
    data.cgpa && `CGPA ${Number(data.cgpa)}`,
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <>
      <PageHeader title={`Welcome back, ${firstName}`} subtitle={subtitle || "Complete your profile to get started"} />

      <div className="flex flex-col gap-6 p-8">
        {/* --- Top row: four score cards --- */}
        <div className="grid grid-cols-2 gap-6 xl:grid-cols-4">
          {/* Indicative scores from GradFolio's own rules, not a commercial ATS. */}
          <StatCard
            title="Resume Quality"
            value={data.resume_quality_score === null ? null : Number(data.resume_quality_score)}
            footnote={data.resume_quality_score === null ? "No resume analysed yet" : "Indicative · see suggestions"}
            href="/student/resume"
          />
          <StatCard
            title="ATS-style score"
            value={data.ats_score === null ? null : Number(data.ats_score)}
            footnote={data.ats_score === null ? "Upload your resume to get one" : "Indicative, not a real ATS"}
            href="/student/resume"
          />
          <StatCard
            title="Profile complete"
            value={data.profile_completeness.score}
            ringColor="var(--primary)"
            footnote={
              data.profile_completeness.missing.length
                ? `Add: ${data.profile_completeness.missing[0].toLowerCase()}`
                : "All sections filled in"
            }
          />
          <Card data-stat-tile className="gap-2 py-5">
            <CardHeader className="px-6">
              <CardDescription className="text-base font-medium text-foreground max-sm:text-sm">Active applications</CardDescription>
            </CardHeader>
            <CardContent className="px-6">
              <p className="text-4xl font-bold">{data.active_applications}</p>
              <p className="mt-2 text-sm text-muted-foreground">{data.applications.length} in total</p>
            </CardContent>
          </Card>
        </div>

        <div className="grid gap-6 xl:grid-cols-3">
          {/* --- Open jobs --- */}
          <Card className="xl:col-span-2">
            <CardHeader>
              <CardTitle className="text-lg">Open jobs</CardTitle>
              <CardDescription>Eligibility is checked first; eligible jobs are ranked by match score.</CardDescription>
            </CardHeader>
            <CardContent>
              {data.open_jobs.length === 0 ? (
                <p className="py-6 text-sm text-muted-foreground">No open jobs right now.</p>
              ) : (
                <ul className="divide-y border-t">
                  {data.open_jobs.map((job) => (
                    <li key={job.job_id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-4">
                      <div className="flex size-11 shrink-0 items-center justify-center rounded-lg bg-secondary text-lg font-semibold text-primary">
                        {job.company_name[0]}
                      </div>
                      <Link href={`/student/jobs?job=${job.job_id}`} className="min-w-40 flex-1 hover:underline">
                        <p className="truncate font-semibold">{job.title}</p>
                        <p className="truncate text-sm text-muted-foreground">{job.company_name}</p>
                      </Link>
                      {job.match_score !== null && (
                        <span className="text-sm font-semibold">Match {Math.round(Number(job.match_score))}</span>
                      )}
                      {job.is_eligible ? (
                        <Badge className="bg-success-soft text-success">Eligible</Badge>
                      ) : (
                        <Badge className="bg-danger-soft text-destructive">
                          Not eligible: {job.ineligibility_reasons.join(", ")}
                        </Badge>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          <div className="flex flex-col gap-6">
            {/* --- Domain readiness (module 5): top domains, links to /student/readiness --- */}
            <ReadinessSummary />

            {/* --- Application status --- */}
            <Card>
              <CardHeader>
                <CardTitle className="text-lg">Application status</CardTitle>
              </CardHeader>
              <CardContent>
                {data.applications.length === 0 ? (
                  <p className="text-sm text-muted-foreground">
                    You have not applied anywhere yet.{" "}
                    <Link href="/student/profile" className="text-primary hover:underline">
                      Complete your profile
                    </Link>{" "}
                    first.
                  </p>
                ) : (
                  <ul className="flex flex-col gap-4">
                    {data.applications.map((application) => {
                      const style = STATUS_STYLE[application.status];
                      return (
                        <li key={application.application_id} className="flex items-center gap-3">
                          <span className={cn("size-3 shrink-0 rounded-full", style.dot)} />
                          <span className="min-w-0 flex-1 truncate font-medium">{application.company_name}</span>
                          <span className={cn("text-sm font-medium", style.text)}>{style.label}</span>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </>
  );
}

/** One of the score cards in the top row: title, big number, footnote and a ring. */
function StatCard({
  title,
  value,
  footnote,
  ringColor,
  href,
}: {
  title: string;
  value: number | null;
  footnote: string;
  ringColor?: string;
  /** Makes the whole card a link, e.g. to the resume analysis page. */
  href?: string;
}) {
  const card = (
    <Card data-stat-tile className={cn("py-5", href && "h-full transition-shadow hover:shadow-md")}>
      <CardContent className="flex items-center justify-between gap-4 px-6">
        <div className="min-w-0">
          <p className="font-medium max-sm:text-sm">{title}</p>
          <p className="mt-1 text-4xl font-bold">
            {value === null ? "–" : Math.round(value)}
            <span className="text-base font-normal text-muted-foreground">/100</span>
          </p>
          <p className="mt-2 text-sm text-muted-foreground">{footnote}</p>
        </div>
        {/* The ring repeats the number, so phones leave it out to fit two cards per row. */}
        <div className="shrink-0 max-sm:hidden">
          <ScoreRing value={value} color={ringColor} size={72} />
        </div>
      </CardContent>
    </Card>
  );
  return href ? <Link href={href}>{card}</Link> : card;
}
