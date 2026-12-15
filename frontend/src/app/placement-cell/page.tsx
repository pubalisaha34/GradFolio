"use client";

/**
 * Placement cell dashboard (mockup 4): headline numbers for the season, placed share
 * by department, application pipeline, and this season's placement drives.
 */

import Link from "next/link";
import { useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { DepartmentChart } from "@/components/dashboard/department-chart";
import {
  APPLICATION_STATUS_LABEL,
  EmptyState,
  ErrorText,
  StageBadge,
  StatTile,
  TableWrap,
  Td,
  Th,
  num,
  shortDate,
} from "@/components/dashboard/bits";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { ApplicationStatus } from "@/lib/api";
import { downloadFile, type PlacementOverview } from "@/lib/dashboard-api";
import { useApi } from "@/lib/use-api";

export default function PlacementCellHome() {
  const { data, error, loading } = useApi<PlacementOverview>("/placement/overview");
  const [downloadError, setDownloadError] = useState<string | null>(null);

  if (loading) return <p className="p-8 text-muted-foreground">Loading…</p>;
  if (error || !data) return <p className="p-8 text-destructive">Could not load the dashboard: {error}</p>;

  const season = data.season.replace("-", "–").replace(/–20(\d\d)$/, "–$1"); // 2026-2027 -> 2026–27
  const pipeline: ApplicationStatus[] = ["applied", "shortlisted", "interviewing", "selected", "rejected"];

  return (
    <>
      <PageHeader title={`Placement season ${season}`} subtitle="Training and Placement Cell" />
      <div className="flex flex-col gap-6 p-8">
        <div className="grid gap-6 sm:grid-cols-2 xl:grid-cols-4">
          <StatTile label="Registered students" value={data.registered_students} note={`Across ${data.departments} departments`} />
          <StatTile label="Active drives" value={data.active_drives} note={`${data.drives_this_week} this week`} />
          <StatTile
            label="Offers made"
            value={data.offers_made}
            note={data.highest_ctc_lpa ? `Highest: ${num(data.highest_ctc_lpa)} LPA` : "No offers yet"}
          />
          <StatTile
            label="Jobs awaiting approval"
            value={data.jobs_awaiting_approval}
            note={data.oldest_pending_days !== null ? `Oldest: ${data.oldest_pending_days} days` : "Nothing waiting"}
          />
        </div>

        <div className="grid gap-6 xl:grid-cols-[3fr_2fr]">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="text-lg">Placed so far, by department</CardTitle>
              <button
                className="text-sm font-medium text-primary hover:underline"
                onClick={() =>
                  downloadFile("/placement/reports/departments.csv", "placement-by-department.csv").catch((e) =>
                    setDownloadError(e.message),
                  )
                }
              >
                Download report
              </button>
            </CardHeader>
            <CardContent>
              <ErrorText>{downloadError}</ErrorText>
              <DepartmentChart rows={data.by_department} />
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-lg">Applications this season</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              {pipeline.map((status) => {
                const count = data.status_counts[status] ?? 0;
                const total = Math.max(1, ...pipeline.map((s) => data.status_counts[s] ?? 0));
                return (
                  <div key={status} className="flex items-center gap-3 text-sm">
                    <span className="w-28 text-muted-foreground">{APPLICATION_STATUS_LABEL[status]}</span>
                    <div className="h-2 flex-1 overflow-hidden rounded-full bg-secondary">
                      <div className="h-full rounded-full bg-primary" style={{ width: `${(100 * count) / total}%` }} />
                    </div>
                    <span className="w-8 text-right font-semibold">{count}</span>
                  </div>
                );
              })}
              <Link href="/placement-cell/applications" className="mt-2 text-sm font-medium text-primary hover:underline">
                Monitor all applications
              </Link>
              {data.jobs_awaiting_approval > 0 && (
                <p className="mt-2 rounded-lg bg-amber-50 px-4 py-3 text-sm text-warning">
                  {data.jobs_awaiting_approval} job(s) are waiting for your approval.
                </p>
              )}
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle className="text-lg">Placement drives</CardTitle>
            <Link href="/placement-cell/drives" className="text-sm font-medium text-primary hover:underline">
              Create drive
            </Link>
          </CardHeader>
          <CardContent>
            {data.drives.length === 0 ? (
              <EmptyState title="No drives this season">Create a drive and attach the company&apos;s jobs to it.</EmptyState>
            ) : (
              <TableWrap>
                <thead className="bg-muted/60">
                  <tr>
                    <Th>Company</Th>
                    <Th>Drive date</Th>
                    <Th>Eligible</Th>
                    <Th>Applied</Th>
                    <Th>Shortlisted</Th>
                    <Th>Stage</Th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {data.drives.map((d) => (
                    <tr key={d.drive_id}>
                      <Td>
                        <p className="font-semibold">{d.company_name}</p>
                        <p className="text-muted-foreground">{d.title}</p>
                      </Td>
                      <Td>{d.drive_date ? shortDate(d.drive_date) : "Not fixed"}</Td>
                      <Td>{d.status === "draft" ? "–" : d.eligible_students}</Td>
                      <Td>{d.status === "draft" ? "–" : d.applied}</Td>
                      <Td>{d.shortlisted || "–"}</Td>
                      <Td>
                        <StageBadge stage={d.stage} status={d.status} />
                      </Td>
                    </tr>
                  ))}
                </tbody>
              </TableWrap>
            )}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
