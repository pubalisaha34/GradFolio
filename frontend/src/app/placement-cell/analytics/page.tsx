"use client";

/**
 * Placement analytics (FR-P6): placement rate and readiness for a department and/or
 * batch, the skills jobs ask for against the skills students have, a funnel for each
 * drive, and the students at risk of not being placed, with a one-click nudge that
 * sends them an in-app notification. The whole report downloads as CSV or PDF.
 */

import { Download, Send } from "lucide-react";
import { useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { MobileSection, MobileTabs } from "@/components/mobile-view";
import { FunnelChart, ReadinessChart, SkillsGapChart } from "@/components/dashboard/analytics-charts";
import { DepartmentChart } from "@/components/dashboard/department-chart";
import { EmptyState, ErrorText, Field, Pill, ScoreBar, Select, StatTile, TableWrap, Td, Th, shortDate } from "@/components/dashboard/bits";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api, type Department } from "@/lib/api";
import { downloadFile, jsonInit, type PlacementAnalytics } from "@/lib/dashboard-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

export default function AnalyticsPage() {
  const [department, setDepartment] = useState("");
  const [batch, setBatch] = useState("");
  const params = new URLSearchParams();
  if (department) params.set("department_id", department);
  if (batch) params.set("graduation_year", batch);
  const query = params.toString() ? `?${params}` : "";

  const departments = useApi<Department[]>("/departments");
  const { data, error, loading, reload } = useApi<PlacementAnalytics>(`/placement/analytics${query}`);

  const [driveKey, setDriveKey] = useState("all");
  // Phones and tablets show one section at a time, picked from the tabs at the top.
  const [tab, setTab] = useState("overview");
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const year = new Date().getFullYear();
  const batches = [year - 1, year, year + 1, year + 2];

  const download = (ext: "csv" | "pdf") => {
    setActionError(null);
    downloadFile(`/placement/reports/analytics.${ext}${query}`, `placement-analytics.${ext}`).catch((e) => setActionError(e.message));
  };

  const nudge = async (ids: number[]) => {
    if (!ids.length) return;
    setBusy(true);
    setActionError(null);
    setNotice(null);
    try {
      const result = await api<{ notified: number }>(
        "/placement/analytics/nudge",
        jsonInit("POST", { student_ids: ids, message: message.trim() || null }),
      );
      setNotice(`Reminder sent to ${result.notified} student${result.notified === 1 ? "" : "s"}.`);
      setSelected(new Set());
      await reload();
    } catch (e) {
      setActionError(e instanceof Error ? e.message : "Could not send the reminder");
    } finally {
      setBusy(false);
    }
  };

  const funnel = data?.funnels.find((f) => String(f.drive_id ?? "all") === driveKey) ?? data?.funnels[0];
  const atRisk = data?.at_risk ?? [];
  const allSelected = atRisk.length > 0 && atRisk.every((r) => selected.has(r.student_id));
  const toggle = (id: number) =>
    setSelected((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  return (
    <>
      <PageHeader
        title="Placement analytics"
        subtitle="Placement, readiness and skills for a department or batch, computed live from student and job data."
        actions={
          <div className="flex gap-2">
            <Button variant="outline" onClick={() => download("csv")}>
              <Download className="size-4" /> CSV
            </Button>
            <Button variant="outline" onClick={() => download("pdf")}>
              <Download className="size-4" /> PDF report
            </Button>
          </div>
        }
      />
      <div className="flex flex-col gap-6 p-8">
        <MobileTabs
          tabs={[
            { key: "overview", label: "Overview" },
            { key: "readiness", label: "Readiness" },
            { key: "skills", label: "Skills" },
            { key: "funnel", label: "Drive funnel" },
            { key: "risk", label: `At risk${data ? ` (${atRisk.length})` : ""}` },
          ]}
          active={tab}
          onChange={setTab}
        />
        <div className="flex flex-wrap items-end gap-4">
          <Field label="Department" className="w-64">
            <Select value={department} onChange={(e) => setDepartment(e.target.value)}>
              <option value="">All departments</option>
              {departments.data?.map((d) => (
                <option key={d.department_id} value={d.department_id}>
                  {d.code} · {d.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Batch" className="w-48">
            <Select value={batch} onChange={(e) => setBatch(e.target.value)}>
              <option value="">All batches</option>
              {batches.map((b) => (
                <option key={b} value={b}>
                  {b}
                </option>
              ))}
            </Select>
          </Field>
          {loading && <p className="pb-2 text-sm text-muted-foreground">Updating…</p>}
        </div>

        <ErrorText>{error || actionError}</ErrorText>

        {data && (
          <>
            <MobileSection id="overview" active={tab}>
              <div className="grid gap-6 sm:grid-cols-2 xl:grid-cols-4">
                <StatTile
                  label="Placement rate"
                  value={`${data.summary.placement_rate}%`}
                  note={`${data.summary.placed} of ${data.summary.students} students placed`}
                />
                <StatTile
                  label="Students who applied"
                  value={data.summary.students_applied}
                  note={`${data.summary.students - data.summary.students_applied} have not applied yet`}
                />
                <StatTile
                  label="Average best readiness"
                  value={data.summary.average_best_readiness !== null ? `${data.summary.average_best_readiness}%` : "–"}
                  note="Each student's strongest domain"
                />
                <StatTile label="Students at risk" value={data.summary.at_risk} note="Unplaced, low readiness or no live applications" />
              </div>
            </MobileSection>

            <div className={cn("grid gap-6 xl:grid-cols-2", tab !== "overview" && tab !== "readiness" && "max-lg:hidden")}>
              <MobileSection id="overview" active={tab}>
                <Card>
                  <CardHeader>
                    <CardTitle className="text-lg">Placed, by department</CardTitle>
                    <CardDescription>{data.cohort}</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <DepartmentChart rows={data.departments} />
                  </CardContent>
                </Card>
              </MobileSection>
              <MobileSection id="readiness" active={tab}>
                <Card>
                  <CardHeader>
                    <CardTitle className="text-lg">Average readiness by domain</CardTitle>
                    <CardDescription>From each student&apos;s documented evidence. Hover a bar for the counts.</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <ReadinessChart rows={data.readiness} threshold={data.low_readiness_threshold} />
                  </CardContent>
                </Card>
              </MobileSection>
            </div>

            <div className={cn("grid gap-6 xl:grid-cols-2", tab !== "skills" && tab !== "funnel" && "max-lg:hidden")}>
              <MobileSection id="skills" active={tab}>
                <Card>
                  <CardHeader>
                    <CardTitle className="text-lg">Skills in demand vs. student skills</CardTitle>
                    <CardDescription>
                      The skills most asked for across {data.skills.jobs_considered} published job(s) open to this group.
                    </CardDescription>
                  </CardHeader>
                  <CardContent>
                    <SkillsGapChart rows={data.skills.in_demand} />
                  </CardContent>
                </Card>
              </MobileSection>
              <MobileSection id="funnel" active={tab}>
                <Card>
                  <CardHeader className="flex flex-row items-start justify-between gap-4">
                    <div className="flex flex-col gap-1.5">
                      <CardTitle className="text-lg">Drive funnel</CardTitle>
                      <CardDescription>Distinct students of this group at each stage.</CardDescription>
                    </div>
                    <Select className="w-56" value={driveKey} onChange={(e) => setDriveKey(e.target.value)} aria-label="Drive">
                      {data.funnels.map((f) => (
                        <option key={f.drive_id ?? "all"} value={String(f.drive_id ?? "all")}>
                          {f.company_name ? `${f.company_name}: ${f.title}` : f.title}
                        </option>
                      ))}
                    </Select>
                  </CardHeader>
                  <CardContent>{funnel && <FunnelChart funnel={funnel} />}</CardContent>
                </Card>
              </MobileSection>
            </div>

            <MobileSection id="skills" active={tab}>
              <Card>
                <CardHeader>
                  <CardTitle className="text-lg">Most common student skills</CardTitle>
                  <CardDescription>What students in this group list most, and how many jobs ask for it.</CardDescription>
                </CardHeader>
                <CardContent className="flex flex-wrap gap-2">
                  {data.skills.common.length === 0 && <p className="text-sm text-muted-foreground">No skills listed yet.</p>}
                  {data.skills.common.map((s) => (
                    <span key={s.skill} className="rounded-full border px-3 py-1 text-sm">
                      <span className="font-medium">{s.skill}</span>
                      <span className="text-muted-foreground">
                        {" "}
                        · {s.students_percent}% of students · {s.jobs} job{s.jobs === 1 ? "" : "s"}
                      </span>
                    </span>
                  ))}
                </CardContent>
              </Card>
            </MobileSection>

            <MobileSection id="risk" active={tab}>
              <Card>
                <CardHeader className="flex flex-row flex-wrap items-end justify-between gap-4">
                  <div className="flex flex-col gap-1.5">
                    <CardTitle className="text-lg">Students at risk ({atRisk.length})</CardTitle>
                    <CardDescription>
                      Not placed, and best domain readiness below {data.low_readiness_threshold}% or no live applications.
                      A nudge sends an in-app reminder that points them to jobs or to their readiness page.
                    </CardDescription>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Input
                      className="w-72"
                      placeholder="Optional message (otherwise a suggested one)"
                      value={message}
                      maxLength={500}
                      onChange={(e) => setMessage(e.target.value)}
                    />
                    <Button disabled={busy || selected.size === 0} onClick={() => nudge([...selected])}>
                      <Send className="size-4" /> Nudge selected ({selected.size})
                    </Button>
                  </div>
                </CardHeader>
                <CardContent>
                  {notice && <p className="mb-3 rounded-lg bg-success-soft px-4 py-2 text-sm text-success">{notice}</p>}
                  {atRisk.length === 0 ? (
                    <EmptyState title="No students at risk">Everyone here is placed or has a live application and some readiness evidence.</EmptyState>
                  ) : (
                    <TableWrap>
                      <thead className="bg-muted/60">
                        <tr>
                          <Th>
                            <input
                              type="checkbox"
                              aria-label="Select all"
                              checked={allSelected}
                              onChange={() => setSelected(allSelected ? new Set() : new Set(atRisk.map((r) => r.student_id)))}
                            />
                          </Th>
                          <Th>Student</Th>
                          <Th>Dept · batch</Th>
                          <Th>Best domain</Th>
                          <Th className="text-right">Applications</Th>
                          <Th>Why</Th>
                          <Th>Last nudged</Th>
                          <Th />
                        </tr>
                      </thead>
                      <tbody className="divide-y">
                        {atRisk.map((r) => (
                          <tr key={r.student_id}>
                            <Td>
                              <input
                                type="checkbox"
                                aria-label={`Select ${r.full_name}`}
                                checked={selected.has(r.student_id)}
                                onChange={() => toggle(r.student_id)}
                              />
                            </Td>
                            <Td>
                              <p className="font-semibold">{r.full_name}</p>
                              <p className="text-muted-foreground">{r.roll_number ?? r.email}</p>
                            </Td>
                            <Td>
                              {r.department_code ?? "–"} · {r.graduation_year ?? "–"}
                            </Td>
                            <Td>
                              <p>{r.best_domain ?? "No evidence yet"}</p>
                              <div className="mt-1 flex items-center gap-2">
                                <ScoreBar value={r.best_readiness} />
                                <span className="text-xs text-muted-foreground">{r.best_readiness}%</span>
                              </div>
                            </Td>
                            <Td className="text-right">{r.applications}</Td>
                            <Td>
                              <div className="flex flex-wrap gap-1">
                                {r.reasons.map((reason) => (
                                  <Pill key={reason} tone={reason.startsWith("Low") ? "amber" : "red"}>
                                    {reason}
                                  </Pill>
                                ))}
                              </div>
                            </Td>
                            <Td className="text-muted-foreground">{r.last_nudged_at ? shortDate(r.last_nudged_at) : "Never"}</Td>
                            <Td>
                              <Button size="sm" variant="outline" disabled={busy} onClick={() => nudge([r.student_id])}>
                                <Send className="size-3.5" /> Nudge
                              </Button>
                            </Td>
                          </tr>
                        ))}
                      </tbody>
                    </TableWrap>
                  )}
                </CardContent>
              </Card>
            </MobileSection>
          </>
        )}
      </div>
    </>
  );
}
