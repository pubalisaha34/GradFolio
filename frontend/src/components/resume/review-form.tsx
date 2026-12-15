"use client";

/**
 * The "Extracted information" form (mockup 2, left side).
 *
 * It starts with what the parser found. Every field can be edited, items can be
 * added or removed, and each field shows how sure the parser was. When the student
 * presses "Confirm and calculate scores", the corrected data is sent to the backend,
 * saved to the profile and scored.
 */

import { Plus, Trash2 } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { ParsedResume, VerifiedResume } from "@/lib/api";
import { cn } from "@/lib/utils";

// --- Turning parser output into form data ------------------------------------

/** The form's starting values: the student's earlier corrections if any, otherwise the parser's guesses. */
export function initialForm(parsed: ParsedResume): VerifiedResume {
  if (parsed.verified) return parsed.verified;
  return {
    contact: withoutConfidence(parsed.contact),
    summary: parsed.summary,
    education: parsed.education.map(withoutConfidence),
    skills: parsed.skills.map((s) => s.name),
    projects: parsed.projects.map(withoutConfidence),
    experience: parsed.experience.map(withoutConfidence),
    certifications: parsed.certifications.map(withoutConfidence),
    achievements: parsed.achievements.map((a) => a.text),
  };
}

/** A copy of `item` without its `confidence` value (the API does not take it back). */
function withoutConfidence<T extends { confidence: unknown }>(item: T): Omit<T, "confidence"> {
  const copy: Partial<T> = { ...item };
  delete copy.confidence;
  return copy as Omit<T, "confidence">;
}

// --- Confidence badge --------------------------------------------------------

/** "High / Medium / Low confidence" pill. `null` means the student added this item. */
export function ConfidenceBadge({ value }: { value: number | null | undefined }) {
  if (value === null || value === undefined) return null;
  const level = value >= 0.85 ? "High" : value >= 0.65 ? "Medium" : "Low";
  const style = {
    High: "bg-success-soft text-success",
    Medium: "bg-amber-50 text-warning",
    Low: "bg-danger-soft text-destructive",
  }[level];
  return (
    <span className={cn("shrink-0 rounded-full px-2.5 py-0.5 text-xs font-semibold", style)}>
      {value === 0 ? "Not found" : `${level} confidence`}
    </span>
  );
}

// --- The form ----------------------------------------------------------------

export function ReviewForm({
  parsed,
  saving,
  message,
  onSubmit,
}: {
  parsed: ParsedResume;
  saving: boolean;
  /** Result of the last save, shown right next to the button so it is never missed. */
  message: { ok: boolean; text: string } | null;
  onSubmit: (data: VerifiedResume) => void;
}) {
  const [form, setForm] = useState<VerifiedResume>(() => initialForm(parsed));
  // The skills are edited as one comma-separated text box.
  const [skillsText, setSkillsText] = useState(form.skills.join(", "));
  const [achievementsText, setAchievementsText] = useState(form.achievements.join("\n"));

  // Confidence values from the parser, looked up by position. Items the student adds have none.
  const conf = (list: { confidence: number }[], index: number) => list[index]?.confidence ?? null;
  // Once verified, the parser's per-item values no longer line up with the edited lists.
  const showConfidence = !parsed.verified;

  /** Replace one field of item `index` in list `key`. */
  function updateItem<K extends "education" | "projects" | "experience" | "certifications">(
    key: K,
    index: number,
    field: keyof VerifiedResume[K][number],
    value: string | number | null,
  ) {
    const list = [...form[key]] as VerifiedResume[K][number][];
    list[index] = { ...list[index], [field]: value === "" ? null : value };
    setForm({ ...form, [key]: list });
  }

  function removeItem(key: "education" | "projects" | "experience" | "certifications", index: number) {
    setForm({ ...form, [key]: form[key].filter((_, i) => i !== index) });
  }

  function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    onSubmit({
      ...form,
      skills: skillsText.split(",").map((s) => s.trim()).filter(Boolean),
      achievements: achievementsText.split("\n").map((s) => s.trim()).filter(Boolean),
      // Items need their required fields; drop rows the student left empty.
      projects: form.projects.filter((p) => p.title?.trim()),
      experience: form.experience.filter((e) => e.organization?.trim() && e.role_title?.trim()),
      certifications: form.certifications.filter((c) => c.name?.trim()),
    });
  }

  const contactFields: [keyof VerifiedResume["contact"], string][] = [
    ["name", "Name"],
    ["email", "E-mail"],
    ["phone", "Phone"],
    ["linkedin", "LinkedIn"],
    ["github", "GitHub"],
    ["website", "Website"],
  ];

  return (
    <form onSubmit={handleSubmit} className="flex flex-col gap-6">
      {parsed.warnings.length > 0 && !parsed.verified && (
        <ul className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-warning">
          {parsed.warnings.map((w) => (
            <li key={w}>• {w}</li>
          ))}
        </ul>
      )}

      <Group title="Contact details">
        <div className="grid gap-3 sm:grid-cols-2">
          {contactFields.map(([field, label]) => (
            <FieldRow key={field} label={label} confidence={showConfidence ? parsed.contact.confidence[field] : null}>
              <Input
                value={form.contact[field] ?? ""}
                onChange={(e) => setForm({ ...form, contact: { ...form.contact, [field]: e.target.value || null } })}
              />
            </FieldRow>
          ))}
        </div>
      </Group>

      <Group
        title="Education"
        onAdd={() =>
          setForm({
            ...form,
            education: [
              ...form.education,
              { institution: "", degree: "", start_year: null, end_year: null, score: null, score_type: null },
            ],
          })
        }
      >
        {form.education.map((e, i) => (
          <Item key={i} confidence={showConfidence ? conf(parsed.education, i) : null} onRemove={() => removeItem("education", i)}>
            <div className="grid gap-3 sm:grid-cols-2">
              <FieldRow label="Institution">
                <Input value={e.institution ?? ""} onChange={(ev) => updateItem("education", i, "institution", ev.target.value)} />
              </FieldRow>
              <FieldRow label="Degree / class">
                <Input value={e.degree ?? ""} onChange={(ev) => updateItem("education", i, "degree", ev.target.value)} />
              </FieldRow>
              <FieldRow label="Start year">
                <Input type="number" value={e.start_year ?? ""} onChange={(ev) => updateItem("education", i, "start_year", ev.target.value ? Number(ev.target.value) : null)} />
              </FieldRow>
              <FieldRow label="End year">
                <Input type="number" value={e.end_year ?? ""} onChange={(ev) => updateItem("education", i, "end_year", ev.target.value ? Number(ev.target.value) : null)} />
              </FieldRow>
              <FieldRow label="CGPA or percentage">
                <Input type="number" step="0.01" value={e.score ?? ""} onChange={(ev) => updateItem("education", i, "score", ev.target.value ? Number(ev.target.value) : null)} />
              </FieldRow>
              <FieldRow label="Score type">
                <select
                  value={e.score_type ?? ""}
                  onChange={(ev) => updateItem("education", i, "score_type", ev.target.value || null)}
                  className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-sm shadow-xs"
                >
                  <option value="">–</option>
                  <option value="cgpa">CGPA (out of 10)</option>
                  <option value="percentage">Percentage</option>
                </select>
              </FieldRow>
            </div>
          </Item>
        ))}
      </Group>

      <Group title="Skills">
        <FieldRow label="Separate skills with commas. Known spellings are tidied up when saved (e.g. “reactjs” becomes “React”).">
          <textarea
            value={skillsText}
            onChange={(e) => setSkillsText(e.target.value)}
            rows={3}
            className="w-full rounded-md border border-input bg-transparent px-3 py-2 text-sm shadow-xs"
          />
        </FieldRow>
        {showConfidence && parsed.skills.some((s) => s.confidence < 0.85) && (
          <p className="text-xs text-muted-foreground">
            Check these:{" "}
            {parsed.skills
              .filter((s) => s.confidence < 0.85)
              .map((s) => `${s.name} (${s.source === "mentioned" ? "found in your projects, not your skills list" : "not a skill we know"})`)
              .join(", ")}
          </p>
        )}
      </Group>

      <Group
        title="Projects"
        onAdd={() => setForm({ ...form, projects: [...form.projects, { title: "", description: null, tech_stack: null }] })}
      >
        {form.projects.map((p, i) => (
          <Item key={i} confidence={showConfidence ? conf(parsed.projects, i) : null} onRemove={() => removeItem("projects", i)}>
            <div className="grid gap-3 sm:grid-cols-2">
              <FieldRow label="Title">
                <Input value={p.title} onChange={(ev) => updateItem("projects", i, "title", ev.target.value)} />
              </FieldRow>
              <FieldRow label="Technologies">
                <Input value={p.tech_stack ?? ""} onChange={(ev) => updateItem("projects", i, "tech_stack", ev.target.value)} />
              </FieldRow>
            </div>
            <FieldRow label="Description (one point per line)">
              <textarea
                value={p.description ?? ""}
                onChange={(ev) => updateItem("projects", i, "description", ev.target.value)}
                rows={3}
                className="w-full rounded-md border border-input bg-transparent px-3 py-2 text-sm shadow-xs"
              />
            </FieldRow>
          </Item>
        ))}
      </Group>

      <Group
        title="Internships and experience"
        onAdd={() =>
          setForm({
            ...form,
            experience: [...form.experience, { organization: "", role_title: "", start_date: null, end_date: null, description: null }],
          })
        }
      >
        {form.experience.map((e, i) => (
          <Item key={i} confidence={showConfidence ? conf(parsed.experience, i) : null} onRemove={() => removeItem("experience", i)}>
            <div className="grid gap-3 sm:grid-cols-2">
              <FieldRow label="Role">
                <Input value={e.role_title} onChange={(ev) => updateItem("experience", i, "role_title", ev.target.value)} />
              </FieldRow>
              <FieldRow label="Organisation">
                <Input value={e.organization} onChange={(ev) => updateItem("experience", i, "organization", ev.target.value)} />
              </FieldRow>
              <FieldRow label="Start (month)">
                <MonthInput value={e.start_date} onChange={(v) => updateItem("experience", i, "start_date", v)} />
              </FieldRow>
              <FieldRow label="End (month, empty if ongoing)">
                <MonthInput value={e.end_date} onChange={(v) => updateItem("experience", i, "end_date", v)} />
              </FieldRow>
            </div>
            <FieldRow label="What you did (one point per line)">
              <textarea
                value={e.description ?? ""}
                onChange={(ev) => updateItem("experience", i, "description", ev.target.value)}
                rows={3}
                className="w-full rounded-md border border-input bg-transparent px-3 py-2 text-sm shadow-xs"
              />
            </FieldRow>
          </Item>
        ))}
      </Group>

      <Group
        title="Certifications"
        onAdd={() => setForm({ ...form, certifications: [...form.certifications, { name: "", issuer: null, issue_date: null }] })}
      >
        {form.certifications.map((c, i) => (
          <Item key={i} confidence={showConfidence ? conf(parsed.certifications, i) : null} onRemove={() => removeItem("certifications", i)}>
            <FieldRow label="Name">
              <Input value={c.name} onChange={(ev) => updateItem("certifications", i, "name", ev.target.value)} />
            </FieldRow>
            <div className="grid gap-3 sm:grid-cols-2">
              <FieldRow label="Issued by">
                <Input value={c.issuer ?? ""} onChange={(ev) => updateItem("certifications", i, "issuer", ev.target.value)} />
              </FieldRow>
              <FieldRow label="Month">
                <MonthInput value={c.issue_date} onChange={(v) => updateItem("certifications", i, "issue_date", v)} />
              </FieldRow>
            </div>
          </Item>
        ))}
      </Group>

      <Group title="Achievements">
        <FieldRow label="One achievement per line">
          <textarea
            value={achievementsText}
            onChange={(e) => setAchievementsText(e.target.value)}
            rows={4}
            className="w-full rounded-md border border-input bg-transparent px-3 py-2 text-sm shadow-xs"
          />
        </FieldRow>
      </Group>

      <div className="sticky bottom-0 -mx-6 flex flex-col gap-2 border-t bg-card px-6 py-4">
        <div className="flex flex-wrap items-center gap-4">
          <Button type="submit" size="lg" disabled={saving}>
            {saving ? "Saving and scoring…" : "Confirm and calculate scores"}
          </Button>
          <p className="text-sm text-muted-foreground">
            New items are added to your profile. Nothing already in your profile is deleted.
          </p>
        </div>
        {message && (
          <p role="status" className={cn("text-sm font-medium", message.ok ? "text-success" : "text-destructive")}>
            {message.text}
          </p>
        )}
      </div>
    </form>
  );
}

// --- Small building blocks ---------------------------------------------------

function Group({ title, onAdd, children }: { title: string; onAdd?: () => void; children: React.ReactNode }) {
  return (
    <section className="flex flex-col gap-3">
      <div className="flex items-center justify-between">
        <h3 className="font-semibold">{title}</h3>
        {onAdd && (
          <Button type="button" variant="ghost" size="sm" onClick={onAdd}>
            <Plus /> Add
          </Button>
        )}
      </div>
      {children}
    </section>
  );
}

function Item({
  confidence,
  onRemove,
  children,
}: {
  confidence: number | null;
  onRemove: () => void;
  children: React.ReactNode;
}) {
  const low = confidence !== null && confidence < 0.65;
  return (
    <div className={cn("flex flex-col gap-3 rounded-lg border p-4", low && "border-amber-200 bg-amber-50/50")}>
      <div className="flex items-center justify-end gap-2">
        <ConfidenceBadge value={confidence} />
        <Button type="button" variant="ghost" size="icon-sm" onClick={onRemove} aria-label="Remove">
          <Trash2 />
        </Button>
      </div>
      {children}
    </div>
  );
}

function FieldRow({
  label,
  confidence,
  children,
}: {
  label: string;
  confidence?: number | null;
  children: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center justify-between gap-2">
        <Label className="text-xs text-muted-foreground">{label}</Label>
        <ConfidenceBadge value={confidence} />
      </div>
      {children}
    </div>
  );
}

/** A month picker that stores the first day of the month ("2025-06-01"), as the API expects. */
function MonthInput({ value, onChange }: { value: string | null; onChange: (value: string | null) => void }) {
  return (
    <Input
      type="month"
      value={value ? value.slice(0, 7) : ""}
      onChange={(e) => onChange(e.target.value ? `${e.target.value}-01` : null)}
    />
  );
}
