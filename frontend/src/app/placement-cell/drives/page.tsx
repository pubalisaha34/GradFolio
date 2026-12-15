"use client";

/**
 * Placement drives (FR-P3, FR-P4): create a drive for a company and academic year,
 * set its institution-level eligibility rules, attach the company's jobs, and move it
 * from draft to active to closed.
 */

import { useState } from "react";

import { PageHeader } from "@/components/app-shell";
import {
  EmptyState,
  ErrorText,
  Field,
  JobStatusBadge,
  Pill,
  Select,
  StageBadge,
  TextArea,
  shortDate,
} from "@/components/dashboard/bits";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api, type Department } from "@/lib/api";
import { jsonInit, type AttachableJob, type CompanyRow, type DriveOut, type DriveStatus } from "@/lib/dashboard-api";
import { useApi } from "@/lib/use-api";

interface DriveForm {
  company_id: string;
  title: string;
  academic_year: string;
  status: DriveStatus;
  drive_date: string;
  venue: string;
  notes: string;
  min_cgpa: string;
  max_active_backlogs: string;
  eligible_grad_year: string;
  department_ids: number[];
}

function thisSeason(): string {
  const now = new Date();
  const start = now.getMonth() >= 6 ? now.getFullYear() : now.getFullYear() - 1; // July to June
  return `${start}-${start + 1}`;
}

const EMPTY: DriveForm = {
  company_id: "",
  title: "",
  academic_year: thisSeason(),
  status: "draft",
  drive_date: "",
  venue: "",
  notes: "",
  min_cgpa: "",
  max_active_backlogs: "",
  eligible_grad_year: "",
  department_ids: [],
};

function toForm(d: DriveOut): DriveForm {
  return {
    company_id: String(d.company_id),
    title: d.title,
    academic_year: d.academic_year,
    status: d.status,
    drive_date: d.drive_date ?? "",
    venue: d.venue ?? "",
    notes: d.notes ?? "",
    min_cgpa: d.min_cgpa ?? "",
    max_active_backlogs: d.max_active_backlogs === null ? "" : String(d.max_active_backlogs),
    eligible_grad_year: d.eligible_grad_year === null ? "" : String(d.eligible_grad_year),
    department_ids: d.departments.map((x) => x.department_id),
  };
}

/** The request body: empty boxes mean "no rule". */
function toBody(f: DriveForm) {
  const orNull = (v: string) => (v.trim() === "" ? null : v.trim());
  return {
    company_id: Number(f.company_id),
    title: f.title.trim(),
    academic_year: f.academic_year.trim(),
    status: f.status,
    drive_date: orNull(f.drive_date),
    venue: orNull(f.venue),
    notes: orNull(f.notes),
    min_cgpa: orNull(f.min_cgpa),
    max_active_backlogs: f.max_active_backlogs === "" ? null : Number(f.max_active_backlogs),
    eligible_grad_year: f.eligible_grad_year === "" ? null : Number(f.eligible_grad_year),
    department_ids: f.department_ids,
  };
}

export default function DrivesPage() {
  const drives = useApi<DriveOut[]>("/placement/drives");
  const companies = useApi<CompanyRow[]>("/placement/companies");
  const departments = useApi<Department[]>("/departments");
  const [creating, setCreating] = useState(false);

  return (
    <>
      <PageHeader
        title="Placement drives"
        subtitle="Each drive's rules apply on top of the job's own rules: a student must pass both."
        actions={<Button onClick={() => setCreating((c) => !c)}>{creating ? "Cancel" : "Create drive"}</Button>}
      />
      <div className="flex flex-col gap-6 p-8">
        {creating && companies.data && departments.data && (
          <DriveEditor
            title="New drive"
            initial={EMPTY}
            companies={companies.data}
            departments={departments.data}
            onCancel={() => setCreating(false)}
            onSubmit={async (form) => {
              await api("/placement/drives", jsonInit("POST", toBody(form)));
              setCreating(false);
              drives.reload();
            }}
          />
        )}
        {drives.loading && <p className="text-muted-foreground">Loading…</p>}
        <ErrorText>{drives.error}</ErrorText>
        {drives.data?.length === 0 && (
          <EmptyState title="No drives yet">Create a drive, set who is eligible, then attach the company&apos;s jobs.</EmptyState>
        )}
        {drives.data?.map((d) => (
          <DriveCard
            key={d.drive_id}
            drive={d}
            companies={companies.data ?? []}
            departments={departments.data ?? []}
            onChanged={drives.reload}
          />
        ))}
      </div>
    </>
  );
}

function DriveCard({
  drive: d,
  companies,
  departments,
  onChanged,
}: {
  drive: DriveOut;
  companies: CompanyRow[];
  departments: Department[];
  onChanged: () => void;
}) {
  const [editing, setEditing] = useState(false);
  const [attaching, setAttaching] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (editing) {
    return (
      <DriveEditor
        title={`Edit ${d.title}`}
        initial={toForm(d)}
        companies={companies}
        departments={departments}
        onCancel={() => setEditing(false)}
        onSubmit={async (form) => {
          await api(`/placement/drives/${d.drive_id}`, jsonInit("PUT", toBody(form)));
          setEditing(false);
          onChanged();
        }}
      />
    );
  }

  async function remove() {
    if (!confirm(`Delete the draft drive "${d.title}"?`)) return;
    try {
      await api(`/placement/drives/${d.drive_id}`, { method: "DELETE" });
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete");
    }
  }

  return (
    <Card>
      <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-4">
        <div>
          <CardTitle className="flex items-center gap-3 text-lg">
            {d.company_name} <StageBadge stage={d.stage} status={d.status} />
          </CardTitle>
          <CardDescription>
            {d.title} · {d.academic_year} · {d.drive_date ? shortDate(d.drive_date) : "Date not fixed"}
            {d.venue && ` · ${d.venue}`}
          </CardDescription>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => setAttaching((a) => !a)}>
            Attach jobs
          </Button>
          <Button variant="outline" size="sm" onClick={() => setEditing(true)}>
            Edit
          </Button>
          {d.status === "draft" && (
            <Button variant="ghost" size="sm" onClick={remove}>
              Delete
            </Button>
          )}
        </div>
      </CardHeader>
      <CardContent className="flex flex-col gap-4 text-sm">
        <ErrorText>{error}</ErrorText>
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-medium">Eligibility:</span>
          <span className="text-muted-foreground">{d.eligibility}</span>
        </div>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {[
            ["Eligible students", d.eligible_students],
            ["Applied", d.applied],
            ["Shortlisted", d.shortlisted],
            ["Offers", d.offers],
          ].map(([label, value]) => (
            <div key={label} className="rounded-lg bg-muted/60 p-3">
              <p className="text-muted-foreground">{label}</p>
              <p className="text-xl font-semibold">{value}</p>
            </div>
          ))}
        </div>
        <div>
          <p className="mb-1 font-medium">Jobs in this drive</p>
          {d.jobs.length === 0 ? (
            <p className="text-muted-foreground">No jobs attached yet.</p>
          ) : (
            <ul className="divide-y">
              {d.jobs.map((j) => (
                <li key={j.job_id} className="flex items-center gap-3 py-2">
                  <span className="flex-1 font-medium">{j.title}</span>
                  <span className="text-muted-foreground">{j.applicants} applicants</span>
                  <JobStatusBadge status={j.status} />
                </li>
              ))}
            </ul>
          )}
        </div>
        {d.notes && <p className="text-muted-foreground">{d.notes}</p>}
        {attaching && (
          <AttachJobs
            drive={d}
            onDone={() => {
              setAttaching(false);
              onChanged();
            }}
          />
        )}
      </CardContent>
    </Card>
  );
}

function AttachJobs({ drive, onDone }: { drive: DriveOut; onDone: () => void }) {
  const { data, error } = useApi<AttachableJob[]>(`/placement/drives/${drive.drive_id}/attachable-jobs`);
  const [chosen, setChosen] = useState<number[] | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const selected = chosen ?? drive.jobs.map((j) => j.job_id);

  return (
    <div className="rounded-lg border p-4">
      <p className="mb-2 font-medium">Jobs of {drive.company_name}</p>
      <ErrorText>{error || saveError}</ErrorText>
      {data?.length === 0 && <p className="text-muted-foreground">This company has no jobs yet.</p>}
      <div className="flex flex-col gap-2">
        {data?.map((j) => (
          <label key={j.job_id} className="flex items-center gap-2">
            <input
              type="checkbox"
              checked={selected.includes(j.job_id)}
              onChange={(e) =>
                setChosen(e.target.checked ? [...selected, j.job_id] : selected.filter((x) => x !== j.job_id))
              }
            />
            <span className="flex-1">{j.title}</span>
            {j.drive_id && j.drive_id !== drive.drive_id && <Pill tone="amber">In another drive</Pill>}
            <JobStatusBadge status={j.status} />
          </label>
        ))}
      </div>
      <Button
        size="sm"
        className="mt-3"
        onClick={async () => {
          setSaveError(null);
          try {
            await api(`/placement/drives/${drive.drive_id}/jobs`, jsonInit("PUT", { job_ids: selected }));
            onDone();
          } catch (err) {
            setSaveError(err instanceof Error ? err.message : "Could not save");
          }
        }}
      >
        Save jobs
      </Button>
    </div>
  );
}

function DriveEditor({
  title,
  initial,
  companies,
  departments,
  onSubmit,
  onCancel,
}: {
  title: string;
  initial: DriveForm;
  companies: CompanyRow[];
  departments: Department[];
  onSubmit: (form: DriveForm) => Promise<void>;
  onCancel: () => void;
}) {
  const [form, setForm] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const set = (k: keyof DriveForm) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>) =>
    setForm({ ...form, [k]: e.target.value });

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">{title}</CardTitle>
      </CardHeader>
      <CardContent>
        <form
          className="grid gap-4 md:grid-cols-3"
          onSubmit={async (e) => {
            e.preventDefault();
            setError(null);
            try {
              await onSubmit(form);
            } catch (err) {
              setError(err instanceof Error ? err.message : "Could not save");
            }
          }}
        >
          <Field label="Company">
            <Select required value={form.company_id} onChange={set("company_id")}>
              <option value="">Choose…</option>
              {companies.map((c) => (
                <option key={c.company_id} value={c.company_id}>
                  {c.name}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Drive title" className="md:col-span-2">
            <Input required value={form.title} onChange={set("title")} placeholder="e.g. Acme Technologies campus drive" />
          </Field>
          <Field label="Academic year">
            <Input required pattern="\d{4}-\d{4}" value={form.academic_year} onChange={set("academic_year")} placeholder="2026-2027" />
          </Field>
          <Field label="Drive date">
            <Input type="date" value={form.drive_date} onChange={set("drive_date")} />
          </Field>
          <Field label="Status">
            <Select value={form.status} onChange={set("status")}>
              <option value="draft">Draft (not visible yet)</option>
              <option value="active">Active</option>
              <option value="closed">Closed</option>
            </Select>
          </Field>
          <Field label="Venue" className="md:col-span-3">
            <Input value={form.venue} onChange={set("venue")} placeholder="e.g. Seminar Hall 2, or Online" />
          </Field>

          <p className="font-semibold md:col-span-3">Eligibility rules (leave empty for no rule)</p>
          <Field label="Minimum CGPA">
            <Input type="number" step="0.01" min="0" max="10" value={form.min_cgpa} onChange={set("min_cgpa")} />
          </Field>
          <Field label="Maximum active backlogs">
            <Input type="number" min="0" value={form.max_active_backlogs} onChange={set("max_active_backlogs")} />
          </Field>
          <Field label="Graduation year (batch)">
            <Input type="number" value={form.eligible_grad_year} onChange={set("eligible_grad_year")} />
          </Field>
          <div className="md:col-span-3">
            <p className="mb-2 text-sm font-medium">Departments (none ticked = all departments)</p>
            <div className="flex flex-wrap gap-4">
              {departments.map((dep) => (
                <label key={dep.department_id} className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={form.department_ids.includes(dep.department_id)}
                    onChange={(e) =>
                      setForm({
                        ...form,
                        department_ids: e.target.checked
                          ? [...form.department_ids, dep.department_id]
                          : form.department_ids.filter((x) => x !== dep.department_id),
                      })
                    }
                  />
                  {dep.code}
                </label>
              ))}
            </div>
          </div>
          <Field label="Notes" className="md:col-span-3">
            <TextArea rows={2} value={form.notes} onChange={set("notes")} />
          </Field>
          <div className="flex items-center gap-2 md:col-span-3">
            <Button type="submit">Save drive</Button>
            <Button type="button" variant="ghost" onClick={onCancel}>
              Cancel
            </Button>
            <ErrorText>{error}</ErrorText>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
