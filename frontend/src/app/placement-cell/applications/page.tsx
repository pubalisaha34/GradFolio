"use client";

/**
 * Application monitoring (FR-P5): every application, selection and offer across all
 * companies, with filters, plus the list of offers.
 */

import { useState } from "react";

import { PageHeader } from "@/components/app-shell";
import {
  APPLICATION_STATUS_LABEL,
  ApplicationStatusBadge,
  EmptyState,
  ErrorText,
  OfferStatusBadge,
  Select,
  TableWrap,
  Td,
  Th,
  num,
  shortDate,
} from "@/components/dashboard/bits";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { ApplicationStatus, Department } from "@/lib/api";
import {
  downloadFile,
  type ApplicationMonitorRow,
  type CompanyRow,
  type DriveOut,
  type PlacementOfferRow,
} from "@/lib/dashboard-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

export default function ApplicationsPage() {
  const [tab, setTab] = useState<"applications" | "offers">("applications");
  return (
    <>
      <PageHeader title="Applications and offers" subtitle="Monitor every company's hiring in one place." />
      <div className="flex flex-col gap-6 p-8">
        <div className="flex gap-2">
          {(["applications", "offers"] as const).map((t) => (
            <Button key={t} variant={tab === t ? "default" : "outline"} size="sm" onClick={() => setTab(t)}>
              {t === "applications" ? "Applications" : "Selections and offers"}
            </Button>
          ))}
        </div>
        {tab === "applications" ? <Applications /> : <Offers />}
      </div>
    </>
  );
}

function Applications() {
  const companies = useApi<CompanyRow[]>("/placement/companies");
  const drives = useApi<DriveOut[]>("/placement/drives");
  const departments = useApi<Department[]>("/departments");
  const [filters, setFilters] = useState({ status: "", company_id: "", drive_id: "", department_id: "" });

  const params = new URLSearchParams(Object.entries(filters).filter(([, v]) => v));
  const list = useApi<ApplicationMonitorRow[]>(`/placement/applications?${params}`);
  const set = (k: keyof typeof filters) => (e: React.ChangeEvent<HTMLSelectElement>) =>
    setFilters({ ...filters, [k]: e.target.value });

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">Applications ({list.data?.length ?? 0})</CardTitle>
        <div className="mt-3 grid gap-3 md:grid-cols-4">
          <Select value={filters.status} onChange={set("status")} aria-label="Status">
            <option value="">All statuses</option>
            {(Object.keys(APPLICATION_STATUS_LABEL) as ApplicationStatus[]).map((s) => (
              <option key={s} value={s}>
                {APPLICATION_STATUS_LABEL[s]}
              </option>
            ))}
          </Select>
          <Select value={filters.company_id} onChange={set("company_id")} aria-label="Company">
            <option value="">All companies</option>
            {companies.data?.map((c) => (
              <option key={c.company_id} value={c.company_id}>
                {c.name}
              </option>
            ))}
          </Select>
          <Select value={filters.drive_id} onChange={set("drive_id")} aria-label="Drive">
            <option value="">All drives</option>
            {drives.data?.map((d) => (
              <option key={d.drive_id} value={d.drive_id}>
                {d.title}
              </option>
            ))}
          </Select>
          <Select value={filters.department_id} onChange={set("department_id")} aria-label="Department">
            <option value="">All departments</option>
            {departments.data?.map((d) => (
              <option key={d.department_id} value={d.department_id}>
                {d.code}
              </option>
            ))}
          </Select>
        </div>
      </CardHeader>
      <CardContent>
        <ErrorText>{list.error}</ErrorText>
        {list.data?.length === 0 && <EmptyState title="No applications match these filters" />}
        {!!list.data?.length && (
          <TableWrap>
            <thead className="bg-muted/60">
              <tr>
                <Th>Student</Th>
                <Th>Job</Th>
                <Th>Applied</Th>
                <Th>Match</Th>
                <Th>Rounds cleared</Th>
                <Th>Status</Th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {list.data.map((a) => (
                <tr key={a.application_id}>
                  <Td>
                    <p className="font-semibold">{a.student_name}</p>
                    <p className="text-muted-foreground">{a.department_code ?? "–"}</p>
                  </Td>
                  <Td>
                    <p className="font-medium">{a.job_title}</p>
                    <p className="text-muted-foreground">
                      {a.company_name}
                      {a.drive_title && ` · ${a.drive_title}`}
                    </p>
                  </Td>
                  <Td>{shortDate(a.applied_at)}</Td>
                  <Td>{num(a.match_score)}</Td>
                  <Td>{a.rounds_passed}</Td>
                  <Td>
                    <div className="flex flex-wrap gap-1">
                      <ApplicationStatusBadge status={a.status} />
                      {a.offer_status && <OfferStatusBadge status={a.offer_status} />}
                    </div>
                  </Td>
                </tr>
              ))}
            </tbody>
          </TableWrap>
        )}
      </CardContent>
    </Card>
  );
}

function Offers() {
  const { data, error } = useApi<PlacementOfferRow[]>("/placement/offers");
  const [downloadError, setDownloadError] = useState<string | null>(null);
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between">
        <CardTitle className="text-lg">Selections and offers ({data?.length ?? 0})</CardTitle>
        <button
          className="text-sm font-medium text-primary hover:underline"
          onClick={() => downloadFile("/placement/reports/offers.csv", "offers.csv").catch((e) => setDownloadError(e.message))}
        >
          Download CSV
        </button>
      </CardHeader>
      <CardContent>
        <ErrorText>{error || downloadError}</ErrorText>
        {data?.length === 0 && <EmptyState title="No offers yet" />}
        {!!data?.length && (
          <TableWrap>
            <thead className="bg-muted/60">
              <tr>
                <Th>Student</Th>
                <Th>Company and job</Th>
                <Th>CTC (LPA)</Th>
                <Th>Joining</Th>
                <Th>Status</Th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {data.map((o) => (
                <tr key={o.offer_id} className={cn(o.status === "declined" && "text-muted-foreground")}>
                  <Td>
                    <p className="font-semibold">{o.student_name}</p>
                    <p className="text-muted-foreground">{o.department_code ?? "–"}</p>
                  </Td>
                  <Td>
                    <p className="font-medium">{o.company_name}</p>
                    <p className="text-muted-foreground">{o.job_title}</p>
                  </Td>
                  <Td>{num(o.ctc_lpa)}</Td>
                  <Td>{shortDate(o.joining_date)}</Td>
                  <Td>
                    <OfferStatusBadge status={o.status} />
                  </Td>
                </tr>
              ))}
            </tbody>
          </TableWrap>
        )}
      </CardContent>
    </Card>
  );
}
