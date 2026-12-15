"use client";

/** Companies and recruiters (FR-P2): add and edit companies, and create recruiter logins. */

import { useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { EmptyState, ErrorText, Field, Pill, TextArea } from "@/components/dashboard/bits";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";
import { jsonInit, type CompanyRow } from "@/lib/dashboard-api";
import { useApi } from "@/lib/use-api";

const EMPTY_COMPANY = { name: "", industry: "", website: "", location: "", description: "" };
type CompanyForm = typeof EMPTY_COMPANY;

/** Empty boxes are sent as "no value". */
function companyBody(form: CompanyForm) {
  return Object.fromEntries(Object.entries(form).map(([k, v]) => [k, v.trim() || null]));
}

export default function CompaniesPage() {
  const { data, error, loading, reload } = useApi<CompanyRow[]>("/placement/companies");
  const [adding, setAdding] = useState(false);

  return (
    <>
      <PageHeader
        title="Companies"
        subtitle="Companies visiting the campus and their recruiter accounts."
        actions={<Button onClick={() => setAdding((a) => !a)}>{adding ? "Cancel" : "Add company"}</Button>}
      />
      <div className="flex flex-col gap-6 p-8">
        {adding && (
          <CompanyEditor
            title="New company"
            initial={EMPTY_COMPANY}
            onSubmit={async (form) => {
              await api("/placement/companies", jsonInit("POST", companyBody(form)));
              setAdding(false);
              reload();
            }}
          />
        )}
        {loading && <p className="text-muted-foreground">Loading…</p>}
        <ErrorText>{error}</ErrorText>
        {data?.length === 0 && <EmptyState title="No companies yet" />}
        <div className="grid gap-6 xl:grid-cols-2">
          {data?.map((c) => <CompanyCard key={c.company_id} company={c} onChanged={reload} />)}
        </div>
      </div>
    </>
  );
}

function CompanyCard({ company: c, onChanged }: { company: CompanyRow; onChanged: () => void }) {
  const [editing, setEditing] = useState(false);
  const [addingRecruiter, setAddingRecruiter] = useState(false);

  if (editing) {
    return (
      <CompanyEditor
        title={`Edit ${c.name}`}
        initial={{
          name: c.name,
          industry: c.industry ?? "",
          website: c.website ?? "",
          location: c.location ?? "",
          description: c.description ?? "",
        }}
        onCancel={() => setEditing(false)}
        onSubmit={async (form) => {
          await api(`/placement/companies/${c.company_id}`, jsonInit("PUT", companyBody(form)));
          setEditing(false);
          onChanged();
        }}
      />
    );
  }

  return (
    <Card>
      <CardHeader className="flex flex-row items-start justify-between gap-4">
        <div>
          <CardTitle className="text-lg">{c.name}</CardTitle>
          <CardDescription>{[c.industry, c.location].filter(Boolean).join(" · ") || "No details yet"}</CardDescription>
        </div>
        <Button variant="outline" size="sm" onClick={() => setEditing(true)}>
          Edit
        </Button>
      </CardHeader>
      <CardContent className="flex flex-col gap-4 text-sm">
        {c.description && <p className="text-muted-foreground">{c.description}</p>}
        <div className="flex gap-2">
          <Pill>{c.jobs} jobs</Pill>
          <Pill>{c.drives} drives</Pill>
          <Pill tone={c.offers ? "green" : "neutral"}>{c.offers} offers</Pill>
        </div>
        <div>
          <p className="mb-1 font-medium">Recruiters</p>
          {c.recruiters.length === 0 && <p className="text-muted-foreground">No recruiter account yet.</p>}
          <ul className="divide-y">
            {c.recruiters.map((r) => (
              <li key={r.user_id} className="flex items-center gap-2 py-2">
                <span className="flex-1">
                  <span className="font-medium">{r.full_name}</span>
                  {r.designation && <span className="text-muted-foreground"> · {r.designation}</span>}
                  <span className="block text-muted-foreground">{r.email}</span>
                </span>
                {!r.is_active && <Pill tone="red">Disabled</Pill>}
              </li>
            ))}
          </ul>
        </div>
        {addingRecruiter ? (
          <RecruiterForm
            companyId={c.company_id}
            onDone={() => {
              setAddingRecruiter(false);
              onChanged();
            }}
            onCancel={() => setAddingRecruiter(false)}
          />
        ) : (
          <Button variant="outline" size="sm" className="self-start" onClick={() => setAddingRecruiter(true)}>
            Add recruiter
          </Button>
        )}
      </CardContent>
    </Card>
  );
}

function CompanyEditor({
  title,
  initial,
  onSubmit,
  onCancel,
}: {
  title: string;
  initial: CompanyForm;
  onSubmit: (form: CompanyForm) => Promise<void>;
  onCancel?: () => void;
}) {
  const [form, setForm] = useState(initial);
  const [error, setError] = useState<string | null>(null);
  const set = (k: keyof CompanyForm) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    setForm({ ...form, [k]: e.target.value });

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">{title}</CardTitle>
      </CardHeader>
      <CardContent>
        <form
          className="grid gap-3 sm:grid-cols-2"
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
          <Field label="Name">
            <Input required value={form.name} onChange={set("name")} />
          </Field>
          <Field label="Industry">
            <Input value={form.industry} onChange={set("industry")} />
          </Field>
          <Field label="Location">
            <Input value={form.location} onChange={set("location")} />
          </Field>
          <Field label="Website">
            <Input value={form.website} onChange={set("website")} placeholder="https://" />
          </Field>
          <Field label="About" className="sm:col-span-2">
            <TextArea rows={3} value={form.description} onChange={set("description")} />
          </Field>
          <div className="flex items-center gap-2 sm:col-span-2">
            <Button type="submit">Save</Button>
            {onCancel && (
              <Button type="button" variant="ghost" onClick={onCancel}>
                Cancel
              </Button>
            )}
            <ErrorText>{error}</ErrorText>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}

function RecruiterForm({ companyId, onDone, onCancel }: { companyId: number; onDone: () => void; onCancel: () => void }) {
  const [form, setForm] = useState({ full_name: "", email: "", designation: "", password: "" });
  const [error, setError] = useState<string | null>(null);
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm({ ...form, [k]: e.target.value });

  return (
    <form
      className="grid gap-3 rounded-lg border p-4 sm:grid-cols-2"
      onSubmit={async (e) => {
        e.preventDefault();
        setError(null);
        try {
          await api(
            `/placement/companies/${companyId}/recruiters`,
            jsonInit("POST", { ...form, designation: form.designation.trim() || null }),
          );
          onDone();
        } catch (err) {
          setError(err instanceof Error ? err.message : "Could not create the account");
        }
      }}
    >
      <Field label="Full name">
        <Input required value={form.full_name} onChange={set("full_name")} />
      </Field>
      <Field label="Designation">
        <Input value={form.designation} onChange={set("designation")} />
      </Field>
      <Field label="Email">
        <Input required type="email" value={form.email} onChange={set("email")} />
      </Field>
      <Field label="First password (at least 8 characters)">
        <Input required minLength={8} type="password" value={form.password} onChange={set("password")} />
      </Field>
      <div className="flex items-center gap-2 sm:col-span-2">
        <Button type="submit" size="sm">
          Create recruiter login
        </Button>
        <Button type="button" size="sm" variant="ghost" onClick={onCancel}>
          Cancel
        </Button>
        <ErrorText>{error}</ErrorText>
      </div>
    </form>
  );
}
