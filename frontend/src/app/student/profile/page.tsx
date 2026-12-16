"use client";

/**
 * "My profile" page: the student edits their academic details and skills,
 * and adds or removes projects, internships and certifications.
 */

import { Trash2 } from "lucide-react";
import { useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { MobileSection, MobileTabs } from "@/components/mobile-view";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, type Department, type StudentProfile } from "@/lib/api";
import { useApi } from "@/lib/use-api";

export default function ProfilePage() {
  const profile = useApi<StudentProfile>("/students/me");
  const departments = useApi<Department[]>("/departments");
  // Phones and tablets show one part of the profile at a time, picked from the tabs.
  const [tab, setTab] = useState("details");

  if (profile.loading || departments.loading) return <p className="p-8 text-muted-foreground">Loading…</p>;
  if (!profile.data) return <p className="p-8 text-destructive">Could not load your profile: {profile.error}</p>;

  return (
    <>
      <PageHeader title="My profile" subtitle="Recruiters and the placement cell see these details. Keep them accurate." />
      <div className="flex max-w-4xl flex-col gap-6 p-8">
        <MobileTabs
          tabs={[
            { key: "details", label: "Details and skills" },
            { key: "projects", label: `Projects (${profile.data.projects.length})` },
            { key: "experience", label: `Experience (${profile.data.experiences.length})` },
            { key: "certifications", label: `Certifications (${profile.data.certifications.length})` },
          ]}
          active={tab}
          onChange={setTab}
        />
        <MobileSection id="details" active={tab}>
          {/* `key` resets the form when fresh data arrives after saving. */}
          <DetailsForm key={JSON.stringify(profile.data)} profile={profile.data} departments={departments.data ?? []} onSaved={profile.reload} />
        </MobileSection>

        <MobileSection id="projects" active={tab}>
          <ItemSection
            title="Projects"
            description="Academic or personal projects, with the technologies used."
            endpoint="/students/me/projects"
            items={profile.data.projects.map((p) => ({
              id: p.project_id,
              primary: p.title,
              secondary: [p.tech_stack, p.description].filter(Boolean).join(" · "),
            }))}
            fields={[
              { name: "title", label: "Title", required: true },
              { name: "tech_stack", label: "Technologies" },
              { name: "description", label: "Short description" },
            ]}
            onChange={profile.reload}
          />

        </MobileSection>

        <MobileSection id="experience" active={tab}>
          <ItemSection
            title="Internships and experience"
            description="Leave the end date empty if it is ongoing."
            endpoint="/students/me/experiences"
            items={profile.data.experiences.map((e) => ({
              id: e.experience_id,
              primary: `${e.role_title}, ${e.organization}`,
              secondary: e.start_date ? `${e.start_date} to ${e.end_date ?? "present"}` : "",
            }))}
            fields={[
              { name: "organization", label: "Organisation", required: true },
              { name: "role_title", label: "Role", required: true },
              { name: "start_date", label: "Start date", type: "date" },
              { name: "end_date", label: "End date", type: "date" },
            ]}
            onChange={profile.reload}
          />

        </MobileSection>

        <MobileSection id="certifications" active={tab}>
          <ItemSection
            title="Certifications"
            endpoint="/students/me/certifications"
            items={profile.data.certifications.map((c) => ({
              id: c.certification_id,
              primary: c.name,
              secondary: [c.issuer, c.issue_date].filter(Boolean).join(" · "),
            }))}
            fields={[
              { name: "name", label: "Name", required: true },
              { name: "issuer", label: "Issued by" },
              { name: "issue_date", label: "Issue date", type: "date" },
            ]}
            onChange={profile.reload}
          />
        </MobileSection>
      </div>
    </>
  );
}

// --- Academic details and skills ---------------------------------------------

function DetailsForm({
  profile,
  departments,
  onSaved,
}: {
  profile: StudentProfile;
  departments: Department[];
  onSaved: () => void;
}) {
  // Form fields are kept as text and converted when saving.
  const [form, setForm] = useState({
    full_name: profile.full_name,
    department_id: profile.department?.department_id?.toString() ?? "",
    roll_number: profile.roll_number ?? "",
    cgpa: profile.cgpa ? String(Number(profile.cgpa)) : "",
    graduation_year: profile.graduation_year?.toString() ?? "",
    active_backlogs: profile.active_backlogs.toString(),
    skills: profile.skills.map((s) => s.canonical_name).join(", "),
  });
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const [saving, setSaving] = useState(false);

  const update = (field: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm({ ...form, [field]: e.target.value });

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSaving(true);
    setMessage(null);
    try {
      await api("/students/me", {
        method: "PUT",
        body: JSON.stringify({
          full_name: form.full_name,
          department_id: form.department_id ? Number(form.department_id) : null,
          roll_number: form.roll_number || null,
          cgpa: form.cgpa || null,
          graduation_year: form.graduation_year ? Number(form.graduation_year) : null,
          active_backlogs: Number(form.active_backlogs || 0),
          skills: form.skills.split(",").map((s) => s.trim()).filter(Boolean),
        }),
      });
      setMessage({ ok: true, text: "Saved." });
      onSaved();
    } catch (err) {
      setMessage({ ok: false, text: err instanceof Error ? err.message : "Could not save" });
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">Academic details</CardTitle>
        <CardDescription>{profile.email}</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={handleSubmit} className="grid gap-4 sm:grid-cols-2">
          <Field label="Full name" id="full_name">
            <Input id="full_name" required value={form.full_name} onChange={update("full_name")} />
          </Field>
          <Field label="Department" id="department_id">
            <select
              id="department_id"
              value={form.department_id}
              onChange={update("department_id")}
              className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm shadow-xs"
            >
              <option value="">Select…</option>
              {departments.map((d) => (
                <option key={d.department_id} value={d.department_id}>
                  {d.name}
                </option>
              ))}
            </select>
          </Field>
          <Field label="Roll number" id="roll_number">
            <Input id="roll_number" value={form.roll_number} onChange={update("roll_number")} />
          </Field>
          <Field label="CGPA (out of 10)" id="cgpa">
            <Input id="cgpa" type="number" step="0.01" min="0" max="10" value={form.cgpa} onChange={update("cgpa")} />
          </Field>
          <Field label="Graduation year" id="graduation_year">
            <Input id="graduation_year" type="number" min="2000" max="2100" value={form.graduation_year} onChange={update("graduation_year")} />
          </Field>
          <Field label="Active backlogs" id="active_backlogs">
            <Input id="active_backlogs" type="number" min="0" value={form.active_backlogs} onChange={update("active_backlogs")} />
          </Field>
          <div className="sm:col-span-2">
            <Field label="Skills (separate with commas)" id="skills">
              <Input id="skills" placeholder="Python, SQL, React" value={form.skills} onChange={update("skills")} />
            </Field>
            <div className="mt-2 flex flex-wrap gap-2">
              {profile.skills.map((s) => (
                <Badge key={s.skill_id} variant="secondary">
                  {s.canonical_name}
                </Badge>
              ))}
            </div>
          </div>
          <div className="flex items-center gap-4 sm:col-span-2">
            <Button type="submit" disabled={saving}>
              {saving ? "Saving…" : "Save details"}
            </Button>
            {message && <p className={message.ok ? "text-sm text-success" : "text-sm text-destructive"}>{message.text}</p>}
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

function Field({ label, id, children }: { label: string; id: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-2">
      <Label htmlFor={id}>{label}</Label>
      {children}
    </div>
  );
}

// --- A list of items with an "add" form (projects, experience, certifications) ---

interface FieldSpec {
  name: string;
  label: string;
  type?: string;
  required?: boolean;
}

function ItemSection({
  title,
  description,
  endpoint,
  items,
  fields,
  onChange,
}: {
  title: string;
  description?: string;
  endpoint: string;
  items: { id: number; primary: string; secondary: string }[];
  fields: FieldSpec[];
  onChange: () => void;
}) {
  const emptyForm = Object.fromEntries(fields.map((f) => [f.name, ""]));
  const [form, setForm] = useState<Record<string, string>>(emptyForm);
  const [error, setError] = useState<string | null>(null);

  async function handleAdd(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    // Send empty optional fields as null rather than "".
    const body = Object.fromEntries(Object.entries(form).map(([k, v]) => [k, v === "" ? null : v]));
    try {
      await api(endpoint, { method: "POST", body: JSON.stringify(body) });
      setForm(emptyForm);
      onChange();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add");
    }
  }

  async function handleDelete(id: number) {
    await api(`${endpoint}/${id}`, { method: "DELETE" });
    onChange();
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">{title}</CardTitle>
        {description && <CardDescription>{description}</CardDescription>}
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {items.length > 0 && (
          <ul className="divide-y rounded-lg border">
            {items.map((item) => (
              <li key={item.id} className="flex items-center gap-4 px-4 py-3">
                <div className="min-w-0 flex-1">
                  <p className="font-medium">{item.primary}</p>
                  {item.secondary && <p className="truncate text-sm text-muted-foreground">{item.secondary}</p>}
                </div>
                <Button variant="ghost" size="icon" onClick={() => handleDelete(item.id)} aria-label={`Remove ${item.primary}`}>
                  <Trash2 />
                </Button>
              </li>
            ))}
          </ul>
        )}
        <form onSubmit={handleAdd} className="grid items-end gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {fields.map((f) => (
            <Field key={f.name} label={f.label} id={`${endpoint}-${f.name}`}>
              <Input
                id={`${endpoint}-${f.name}`}
                type={f.type ?? "text"}
                required={f.required}
                value={form[f.name]}
                onChange={(e) => setForm({ ...form, [f.name]: e.target.value })}
              />
            </Field>
          ))}
          <Button type="submit" variant="outline">
            Add
          </Button>
        </form>
        {error && <p className="text-sm text-destructive">{error}</p>}
      </CardContent>
    </Card>
  );
}
