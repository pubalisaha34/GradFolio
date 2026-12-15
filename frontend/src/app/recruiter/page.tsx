"use client";

/**
 * Recruiter overview: headline numbers for the company and its jobs with applicant counts.
 * Each job links to its ranked applicant list.
 */

import Link from "next/link";

import { PageHeader } from "@/components/app-shell";
import { EmptyState, ErrorText, JobStatusBadge, StatTile, TableWrap, Td, Th } from "@/components/dashboard/bits";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAuth } from "@/lib/auth";
import type { RecruiterOverview } from "@/lib/dashboard-api";
import { useApi } from "@/lib/use-api";

export default function RecruiterHome() {
  const { user } = useAuth();
  const { data, error, loading } = useApi<RecruiterOverview>("/recruiter/overview");

  return (
    <>
      <PageHeader title={`Welcome, ${user?.display_name}`} subtitle={data ? `Recruiter · ${data.company_name}` : "Recruiter dashboard"} />
      <div className="flex flex-col gap-6 p-8">
        {loading && <p className="text-muted-foreground">Loading…</p>}
        <ErrorText>{error}</ErrorText>
        {data && (
          <>
            <div className="grid gap-6 sm:grid-cols-2 xl:grid-cols-4">
              <StatTile label="Open jobs" value={data.open_jobs} note={`${data.jobs.length} jobs in total`} />
              <StatTile label="Applicants" value={data.applicants} note={`${data.shortlisted} shortlisted or further`} />
              <StatTile label="Upcoming rounds" value={data.upcoming_rounds} note="Scheduled interview rounds" />
              <StatTile label="Offers" value={data.offers_extended + data.offers_accepted} note={`${data.offers_accepted} accepted`} />
            </div>

            <Card>
              <CardHeader className="flex flex-row items-center justify-between">
                <CardTitle className="text-lg">Your jobs</CardTitle>
                <Link className="text-sm font-medium text-primary hover:underline" href="/recruiter/jobs">
                  Post or edit jobs
                </Link>
              </CardHeader>
              <CardContent>
                {data.jobs.length === 0 ? (
                  <EmptyState title="No jobs yet">Post a job under Jobs; it appears here with its applicants.</EmptyState>
                ) : (
                  <TableWrap>
                    <thead className="bg-muted/60">
                      <tr>
                        <Th>Job</Th>
                        <Th>Status</Th>
                        <Th>Eligibility</Th>
                        <Th>Applicants</Th>
                        <Th>Shortlisted</Th>
                        <Th>Offers</Th>
                        <Th />
                      </tr>
                    </thead>
                    <tbody className="divide-y">
                      {data.jobs.map((job) => (
                        <tr key={job.job_id}>
                          <Td>
                            <p className="font-semibold">{job.title}</p>
                            {job.drive_title && <p className="text-muted-foreground">{job.drive_title}</p>}
                          </Td>
                          <Td>
                            <JobStatusBadge status={job.status} />
                          </Td>
                          <Td className="text-muted-foreground">{job.eligibility}</Td>
                          <Td>{job.applicants}</Td>
                          <Td>{job.shortlisted}</Td>
                          <Td>{job.offers}</Td>
                          <Td className="text-right">
                            <Link className="font-medium text-primary hover:underline" href={`/recruiter/applicants?job=${job.job_id}`}>
                              View applicants
                            </Link>
                          </Td>
                        </tr>
                      ))}
                    </tbody>
                  </TableWrap>
                )}
              </CardContent>
            </Card>
          </>
        )}
      </div>
    </>
  );
}
