"use client";

/**
 * The recruiter's job form, used to post a new job and to edit one.
 *
 * Skills and certifications are typed as comma-separated lists. The backend
 * normalises skill spellings through the skill taxonomy ("ReactJS" becomes "React").
 * "Suggest from description" asks the backend which known skills the description mentions.
 */

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, type Department } from "@/lib/api";
import type { Job, JobForm } from "@/lib/jobs";
import { useApi } from "@/lib/use-api";

const list = (text: string) =>
  text
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);

const selectClass = "h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm shadow-xs";

export function JobFormCard({
  job,
  onSubmit,
  submitLabel,
}: {
  /** The job being edited; empty for a new job. */
  job?: Job;
  onSubmit: (form: JobForm) => Promise<void>;
  submitLabel: string;
}) {
  const departments = useApi<Department[]>("/departments");
  // Every field is kept as text while editing and converted when saving.
  const [form, setForm] = useState({
    title: job?.title ?? "",
    description: job?.description ?? "",
    location: job?.location ?? "",
    ctc_lpa: job?.ctc_lpa ? String(Number(job.ctc_lpa)) : "",
    application_deadline: job?.application_deadline ?? "",
    status: (job?.status === "open" || job?.status === "closed" ? job.status : "draft") as JobForm["status"],
    required_skills: job?.required_skills.join(", ") ?? "",
    preferred_skills: job?.preferred_skills.join(", ") ?? "",
    min_cgpa: job?.min_cgpa ? String(Number(job.min_cgpa)) : "",
    max_active_backlogs: job?.max_active_backlogs?.toString() ?? "",
    eligible_grad_year: job?.eligible_grad_year?.toString() ?? "",
    min_experience_months: job?.min_experience_months?.toString() ?? "",
    preferred_certifications: job?.preferred_certifications.join(", ") ?? "",
  });
  const [departmentIds, setDepartmentIds] = useState<number[]>(
    job?.eligible_departments.map((d) => d.department_id) ?? [],
  );
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const [saving, setSaving] = useState(false);
  const [suggesting, setSuggesting] = useState(false);

  const update =
    (field: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
      setForm({ ...form, [field]: e.target.value });

  const toggleDepartment = (id: number) =>
    setDepartmentIds(departmentIds.includes(id) ? departmentIds.filter((d) => d !== id) : [...departmentIds, id]);

  /** Job description processing (DFD 6.1): add the skills the description mentions. */
  async function suggestSkills() {
    setSuggesting(true);
    setMessage(null);
    try {
      const { skills } = await api<{ skills: string[] }>("/recruiter/jobs/extract-skills", {
        method: "POST",
        body: JSON.stringify({ description: form.description }),
      });
      const known = new Set([...list(form.required_skills), ...list(form.preferred_skills)].map((s) => s.toLowerCase()));
      const added = skills.filter((s) => !known.has(s.toLowerCase()));
      setForm({ ...form, required_skills: [...list(form.required_skills), ...added].join(", ") });
      setMessage({
        ok: true,
        text: added.length ? `Added ${added.join(", ")}. Move any nice-to-have ones to "Preferred".` : "No new skills found.",
      });
    } catch (err) {
      setMessage({ ok: false, text: err instanceof Error ? err.message : "Could not read the description" });
    } finally {
      setSuggesting(false);
    }
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSaving(true);
    setMessage(null);
    const num = (text: string) => (text === "" ? null : Number(text));
    try {
      await onSubmit({
        title: form.title,
        description: form.description || null,
        location: form.location || null,
        ctc_lpa: form.ctc_lpa || null,
        application_deadline: form.application_deadline || null,
        status: form.status,
        required_skills: list(form.required_skills),
        preferred_skills: list(form.preferred_skills),
        min_cgpa: form.min_cgpa || null,
        max_active_backlogs: num(form.max_active_backlogs),
        eligible_grad_year: num(form.eligible_grad_year),
        eligible_department_ids: departmentIds,
        min_experience_months: num(form.min_experience_months),
        preferred_certifications: list(form.preferred_certifications),
      });
      setMessage({ ok: true, text: "Saved." });
    } catch (err) {
      setMessage({ ok: false, text: err instanceof Error ? err.message : "Could not save" });
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="flex max-w-4xl flex-col gap-6">
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">About the job</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <Field label="Job title" id="title" wide>
            <Input id="title" required maxLength={200} value={form.title} onChange={update("title")} />
          </Field>
          <Field label="Description" id="description" wide>
            <textarea
              id="description"
              rows={6}
              value={form.description}
              onChange={update("description")}
              placeholder="What the person will do, the technologies used, the team…"
              className="w-full rounded-md border border-input bg-transparent px-3 py-2 text-sm shadow-xs"
            />
          </Field>
          <Field label="Location" id="location">
            <Input id="location" value={form.location} onChange={update("location")} />
          </Field>
          <Field label="CTC (lakh per annum)" id="ctc_lpa">
            <Input id="ctc_lpa" type="number" step="0.01" min="0" value={form.ctc_lpa} onChange={update("ctc_lpa")} />
          </Field>
          <Field label="Application deadline" id="application_deadline">
            <Input id="application_deadline" type="date" value={form.application_deadline} onChange={update("application_deadline")} />
          </Field>
          <Field label="Status" id="status">
            <select id="status" value={form.status} onChange={update("status")} className={selectClass}>
              <option value="draft">Draft (only you can see it)</option>
              <option value="open">Open (students can see and apply)</option>
              <option value="closed">Closed (no new applications)</option>
            </select>
          </Field>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Skills</CardTitle>
          <CardDescription>
            Separate with commas. Required skills count fully in the match score, preferred ones half as much.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4">
          <Field label="Required skills" id="required_skills">
            <Input id="required_skills" placeholder="Python, SQL, React" value={form.required_skills} onChange={update("required_skills")} />
          </Field>
          <Field label="Preferred skills" id="preferred_skills">
            <Input id="preferred_skills" placeholder="Docker, AWS" value={form.preferred_skills} onChange={update("preferred_skills")} />
          </Field>
          <div>
            <Button type="button" variant="outline" onClick={suggestSkills} disabled={suggesting || !form.description.trim()}>
              {suggesting ? "Reading…" : "Suggest skills from the description"}
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Eligibility (hard rules)</CardTitle>
          <CardDescription>
            Students who do not meet these cannot apply and are never scored. Leave a field empty for no rule.
          </CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-3">
          <Field label="Minimum CGPA" id="min_cgpa">
            <Input id="min_cgpa" type="number" step="0.01" min="0" max="10" value={form.min_cgpa} onChange={update("min_cgpa")} />
          </Field>
          <Field label="Max active backlogs" id="max_active_backlogs">
            <Input id="max_active_backlogs" type="number" min="0" value={form.max_active_backlogs} onChange={update("max_active_backlogs")} />
          </Field>
          <Field label="Graduation year" id="eligible_grad_year">
            <Input id="eligible_grad_year" type="number" min="2000" max="2100" value={form.eligible_grad_year} onChange={update("eligible_grad_year")} />
          </Field>
          <div className="sm:col-span-3">
            <p className="text-sm font-medium">Departments</p>
            <p className="mb-2 text-xs text-muted-foreground">None ticked means every department.</p>
            <div className="flex flex-wrap gap-x-5 gap-y-2">
              {(departments.data ?? []).map((d) => (
                <label key={d.department_id} className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={departmentIds.includes(d.department_id)} onChange={() => toggleDepartment(d.department_id)} />
                  {d.name}
                </label>
              ))}
            </div>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Experience and certifications</CardTitle>
          <CardDescription>These raise or lower the match score; they do not block anyone.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <Field label="Experience wanted (months)" id="min_experience_months">
            <Input id="min_experience_months" type="number" min="0" placeholder="0 for freshers" value={form.min_experience_months} onChange={update("min_experience_months")} />
          </Field>
          <Field label="Valued certifications (commas)" id="preferred_certifications">
            <Input id="preferred_certifications" placeholder="AWS Cloud Practitioner" value={form.preferred_certifications} onChange={update("preferred_certifications")} />
          </Field>
        </CardContent>
      </Card>

      <div className="flex items-center gap-4">
        <Button type="submit" disabled={saving}>
          {saving ? "Saving…" : submitLabel}
        </Button>
        {message && <p className={message.ok ? "text-sm text-success" : "text-sm text-destructive"}>{message.text}</p>}
      </div>
    </form>
  );
}

function Field({ label, id, wide, children }: { label: string; id: string; wide?: boolean; children: React.ReactNode }) {
  return (
    <div className={wide ? "flex flex-col gap-2 sm:col-span-2" : "flex flex-col gap-2"}>
      <Label htmlFor={id}>{label}</Label>
      {children}
    </div>
  );
}
