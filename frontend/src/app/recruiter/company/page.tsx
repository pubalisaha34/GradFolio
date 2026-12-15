"use client";

/** Company profile (FR-R1): the recruiter keeps the company's details up to date. */

import { useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { ErrorText, Field, TextArea } from "@/components/dashboard/bits";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";
import { jsonInit, type CompanyProfile } from "@/lib/dashboard-api";
import { useApi } from "@/lib/use-api";

export default function CompanyPage() {
  const { data, error, loading, reload } = useApi<CompanyProfile>("/recruiter/company");

  return (
    <>
      <PageHeader title="Company profile" subtitle="Students see these details on your jobs." />
      <div className="max-w-3xl p-8">
        {loading && <p className="text-muted-foreground">Loading…</p>}
        <ErrorText>{error}</ErrorText>
        {data && <CompanyForm key={JSON.stringify(data)} company={data} onSaved={reload} />}
      </div>
    </>
  );
}

function CompanyForm({ company, onSaved }: { company: CompanyProfile; onSaved: () => void }) {
  const [form, setForm] = useState({
    industry: company.industry ?? "",
    website: company.website ?? "",
    location: company.location ?? "",
    description: company.description ?? "",
  });
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const set = (field: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
    setForm({ ...form, [field]: e.target.value });

  async function save(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setMessage(null);
    try {
      // Empty boxes are saved as "no value".
      const body = Object.fromEntries(Object.entries(form).map(([k, v]) => [k, v.trim() || null]));
      await api("/recruiter/company", jsonInit("PUT", body));
      setMessage("Saved.");
      onSaved();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save");
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">{company.name}</CardTitle>
        <CardDescription>The company name is managed by the placement cell.</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={save} className="grid gap-4 sm:grid-cols-2">
          <Field label="Industry">
            <Input value={form.industry} onChange={set("industry")} placeholder="e.g. Software" />
          </Field>
          <Field label="Location">
            <Input value={form.location} onChange={set("location")} placeholder="e.g. Kolkata, Bengaluru" />
          </Field>
          <Field label="Website" className="sm:col-span-2">
            <Input value={form.website} onChange={set("website")} placeholder="https://" />
          </Field>
          <Field label="About the company" className="sm:col-span-2">
            <TextArea value={form.description} onChange={set("description")} rows={5} />
          </Field>
          <div className="flex items-center gap-3 sm:col-span-2">
            <Button type="submit" disabled={saving}>
              {saving ? "Saving…" : "Save profile"}
            </Button>
            {message && <span className="text-sm text-success">{message}</span>}
            <ErrorText>{error}</ErrorText>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
