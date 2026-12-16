"use client";

/**
 * Student records (FR-P1): search and filter every student, see their applications
 * and offers, correct academic details and mark the record as verified.
 */

import { CheckCircle2 } from "lucide-react";
import { useState } from "react";

import { PageHeader } from "@/components/app-shell";
import {
  ApplicationStatusBadge,
  ErrorText,
  Field,
  OfferStatusBadge,
  Pill,
  Select,
  TableWrap,
  Td,
  Th,
  num,
} from "@/components/dashboard/bits";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api, type Department } from "@/lib/api";
import { jsonInit, type StudentRecord, type StudentRecordDetail } from "@/lib/dashboard-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";
import { revealDetail } from "@/lib/reveal";
import { BackToList } from "@/components/mobile-view";

export default function StudentsPage() {
  const departments = useApi<Department[]>("/departments");
  const [q, setQ] = useState("");
  const [department, setDepartment] = useState("");
  const [placed, setPlaced] = useState("");
  const [verified, setVerified] = useState("");
  const [selected, setSelected] = useState<number | null>(null);

  const params = new URLSearchParams();
  if (q.trim()) params.set("q", q.trim());
  if (department) params.set("department_id", department);
  if (placed) params.set("placed", placed);
  if (verified) params.set("verified", verified);
  const list = useApi<StudentRecord[]>(`/placement/students?${params}`);

  return (
    <>
      <PageHeader title="Students" subtitle="Verify academic records so eligibility is checked against trusted data." />
      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 p-8 xl:grid-cols-[minmax(0,1fr)_420px]">
        {/* Phones and tablets: the list and the chosen student are two screens. */}
        <Card className={cn(selected !== null && "max-lg:hidden")}>
          <CardHeader>
            <CardTitle className="text-lg">Student records ({list.data?.length ?? 0})</CardTitle>
            {/* Filters in one row above the table */}
            <div className="mt-3 grid gap-3 md:grid-cols-4">
              <Input placeholder="Search name, roll number or email" value={q} onChange={(e) => setQ(e.target.value)} />
              <Select value={department} onChange={(e) => setDepartment(e.target.value)} aria-label="Department">
                <option value="">All departments</option>
                {departments.data?.map((d) => (
                  <option key={d.department_id} value={d.department_id}>
                    {d.code}
                  </option>
                ))}
              </Select>
              <Select value={placed} onChange={(e) => setPlaced(e.target.value)} aria-label="Placement">
                <option value="">Placed and not placed</option>
                <option value="true">Placed</option>
                <option value="false">Not placed yet</option>
              </Select>
              <Select value={verified} onChange={(e) => setVerified(e.target.value)} aria-label="Verification">
                <option value="">Verified and not verified</option>
                <option value="true">Verified</option>
                <option value="false">Not verified</option>
              </Select>
            </div>
          </CardHeader>
          <CardContent>
            <ErrorText>{list.error}</ErrorText>
            {list.data && (
              <TableWrap>
                <thead className="bg-muted/60">
                  <tr>
                    <Th>Name</Th>
                    <Th>Roll no.</Th>
                    <Th>Dept</Th>
                    <Th>Batch</Th>
                    <Th>CGPA</Th>
                    <Th>Backlogs</Th>
                    <Th>Applied</Th>
                    <Th>Placement</Th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {list.data.map((s) => (
                    <tr
                      key={s.student_id}
                      onClick={() => {
                        setSelected(s.student_id);
                        revealDetail("student-detail");
                      }}
                      className={cn("cursor-pointer hover:bg-muted/40", s.student_id === selected && "bg-primary/5")}
                    >
                      <Td>
                        <p className="flex items-center gap-1.5 font-semibold">
                          {s.full_name}
                          {s.records_verified && <CheckCircle2 className="size-4 text-success" aria-label="Verified" />}
                        </p>
                        <p className="text-muted-foreground">{s.email}</p>
                      </Td>
                      <Td>{s.roll_number ?? "–"}</Td>
                      <Td>{s.department_code ?? "–"}</Td>
                      <Td>{s.graduation_year ?? "–"}</Td>
                      <Td>{num(s.cgpa)}</Td>
                      <Td>{s.active_backlogs}</Td>
                      <Td>{s.applications}</Td>
                      <Td>
                        {s.placed ? (
                          <Pill tone="green">Placed{s.best_ctc_lpa ? ` · ${num(s.best_ctc_lpa)} LPA` : ""}</Pill>
                        ) : (
                          <Pill>Not yet</Pill>
                        )}
                      </Td>
                    </tr>
                  ))}
                </tbody>
              </TableWrap>
            )}
          </CardContent>
        </Card>

        {selected !== null ? (
          <div id="student-detail" className="min-w-0 scroll-mt-20 max-lg:flex max-lg:flex-col max-lg:gap-3">
            <BackToList label="All students" onClick={() => setSelected(null)} />
            <StudentPanel key={selected} studentId={selected} departments={departments.data ?? []} onSaved={list.reload} />
          </div>
        ) : (
          <Card className="self-start p-6 text-sm text-muted-foreground max-lg:hidden">Select a student to see and verify their record.</Card>
        )}
      </div>
    </>
  );
}

function StudentPanel({ studentId, departments, onSaved }: { studentId: number; departments: Department[]; onSaved: () => void }) {
  const { data: s, error, reload } = useApi<StudentRecordDetail>(`/placement/students/${studentId}`);
  if (error) return <Card className="p-6 text-destructive">{error}</Card>;
  if (!s) return <Card className="p-6 text-muted-foreground">Loading…</Card>;
  return (
    <StudentEditor
      key={JSON.stringify(s)}
      s={s}
      departments={departments}
      onSaved={() => {
        reload();
        onSaved();
      }}
    />
  );
}

function StudentEditor({ s, departments, onSaved }: { s: StudentRecordDetail; departments: Department[]; onSaved: () => void }) {
  const [form, setForm] = useState({
    department_id: s.department?.department_id ? String(s.department.department_id) : "",
    roll_number: s.roll_number ?? "",
    cgpa: s.cgpa ?? "",
    graduation_year: s.graduation_year ? String(s.graduation_year) : "",
    active_backlogs: String(s.active_backlogs),
    records_verified: s.records_verified,
  });
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await api(
        `/placement/students/${s.student_id}`,
        jsonInit("PUT", {
          department_id: form.department_id ? Number(form.department_id) : null,
          roll_number: form.roll_number.trim() || null,
          cgpa: form.cgpa || null,
          graduation_year: form.graduation_year ? Number(form.graduation_year) : null,
          active_backlogs: Number(form.active_backlogs || 0),
          records_verified: form.records_verified,
        }),
      );
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card className="self-start">
      <CardHeader>
        <CardTitle className="text-lg">{s.full_name}</CardTitle>
        <CardDescription>
          {s.email} · Resume quality {num(s.resume_quality_score)} · ATS-style {num(s.ats_score)}
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-5">
        <form onSubmit={save} className="grid grid-cols-2 gap-3">
          <Field label="Department">
            <Select value={form.department_id} onChange={(e) => setForm({ ...form, department_id: e.target.value })}>
              <option value="">Not set</option>
              {departments.map((d) => (
                <option key={d.department_id} value={d.department_id}>
                  {d.code}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Roll number">
            <Input value={form.roll_number} onChange={(e) => setForm({ ...form, roll_number: e.target.value })} />
          </Field>
          <Field label="CGPA">
            <Input type="number" step="0.01" min="0" max="10" value={form.cgpa} onChange={(e) => setForm({ ...form, cgpa: e.target.value })} />
          </Field>
          <Field label="Graduation year">
            <Input type="number" value={form.graduation_year} onChange={(e) => setForm({ ...form, graduation_year: e.target.value })} />
          </Field>
          <Field label="Active backlogs">
            <Input type="number" min="0" value={form.active_backlogs} onChange={(e) => setForm({ ...form, active_backlogs: e.target.value })} />
          </Field>
          <label className="flex items-end gap-2 pb-2 text-sm font-medium">
            <input
              type="checkbox"
              checked={form.records_verified}
              onChange={(e) => setForm({ ...form, records_verified: e.target.checked })}
            />
            Record verified
          </label>
          <div className="col-span-2 flex items-center gap-3">
            <Button type="submit" disabled={saving}>
              {saving ? "Saving…" : "Save record"}
            </Button>
            <ErrorText>{error}</ErrorText>
          </div>
        </form>

        {s.skills.length > 0 && (
          <div>
            <p className="mb-2 text-sm font-medium text-muted-foreground">Skills</p>
            <div className="flex flex-wrap gap-1.5">
              {s.skills.map((k) => (
                <Pill key={k}>{k}</Pill>
              ))}
            </div>
          </div>
        )}

        <div>
          <p className="mb-2 text-sm font-medium text-muted-foreground">Applications ({s.application_list.length})</p>
          {s.application_list.length === 0 && <p className="text-sm text-muted-foreground">None yet.</p>}
          <ul className="divide-y text-sm">
            {s.application_list.map((a) => (
              <li key={a.application_id} className="flex items-center gap-2 py-2">
                <span className="flex-1">
                  <span className="font-medium">{a.job_title}</span>
                  <span className="text-muted-foreground"> · {a.company_name}</span>
                </span>
                {a.offer_status ? <OfferStatusBadge status={a.offer_status} /> : <ApplicationStatusBadge status={a.status} />}
              </li>
            ))}
          </ul>
        </div>
      </CardContent>
    </Card>
  );
}
