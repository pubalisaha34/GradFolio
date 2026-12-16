"use client";

/** Department management (FR-A2): add, rename and remove departments. */

import { Pencil, Trash2 } from "lucide-react";
import { useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { ErrorText, Field } from "@/components/dashboard/bits";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";
import { jsonInit, type DepartmentRow } from "@/lib/dashboard-api";
import { useApi } from "@/lib/use-api";

export default function DepartmentsPage() {
  const { data, error, loading, reload } = useApi<DepartmentRow[]>("/admin/departments");
  const [editing, setEditing] = useState<number | "new" | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  async function remove(d: DepartmentRow) {
    if (!confirm(`Delete ${d.code}?`)) return;
    setActionError(null);
    try {
      await api(`/admin/departments/${d.department_id}`, { method: "DELETE" });
      reload();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not delete");
    }
  }

  return (
    <>
      <PageHeader
        title="Departments"
        subtitle="Used for student profiles, drive eligibility and reports."
        actions={<Button onClick={() => setEditing("new")}>Add department</Button>}
      />
      <div className="max-w-3xl p-8">
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Departments ({data?.length ?? 0})</CardTitle>
            <CardDescription>A department with students cannot be deleted.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-3">
            {loading && <p className="text-muted-foreground">Loading…</p>}
            <ErrorText>{error || actionError}</ErrorText>
            {editing === "new" && (
              <DepartmentForm
                onCancel={() => setEditing(null)}
                onSubmit={async (body) => {
                  await api("/admin/departments", jsonInit("POST", body));
                  setEditing(null);
                  reload();
                }}
              />
            )}
            <ul className="divide-y">
              {data?.map((d) =>
                editing === d.department_id ? (
                  <li key={d.department_id} className="py-3">
                    <DepartmentForm
                      initial={d}
                      onCancel={() => setEditing(null)}
                      onSubmit={async (body) => {
                        await api(`/admin/departments/${d.department_id}`, jsonInit("PUT", body));
                        setEditing(null);
                        reload();
                      }}
                    />
                  </li>
                ) : (
                  <li key={d.department_id} className="flex flex-wrap items-center gap-x-4 gap-y-1 py-3">
                    <span className="w-16 font-semibold">{d.code}</span>
                    <span className="min-w-40 flex-1">{d.name}</span>
                    <span className="text-sm text-muted-foreground">{d.students} students</span>
                    <Button variant="ghost" size="icon-sm" aria-label={`Edit ${d.code}`} onClick={() => setEditing(d.department_id)}>
                      <Pencil className="size-4" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon-sm"
                      aria-label={`Delete ${d.code}`}
                      disabled={d.students > 0}
                      title={d.students > 0 ? "Move its students first" : "Delete"}
                      onClick={() => remove(d)}
                    >
                      <Trash2 className="size-4" />
                    </Button>
                  </li>
                ),
              )}
            </ul>
          </CardContent>
        </Card>
      </div>
    </>
  );
}

function DepartmentForm({
  initial,
  onSubmit,
  onCancel,
}: {
  initial?: { code: string; name: string };
  onSubmit: (body: { code: string; name: string }) => Promise<void>;
  onCancel: () => void;
}) {
  const [code, setCode] = useState(initial?.code ?? "");
  const [name, setName] = useState(initial?.name ?? "");
  const [error, setError] = useState<string | null>(null);
  return (
    <form
      className="grid items-end gap-3 rounded-lg border p-4 sm:grid-cols-[120px_1fr_auto]"
      onSubmit={async (e) => {
        e.preventDefault();
        setError(null);
        try {
          await onSubmit({ code: code.trim(), name: name.trim() });
        } catch (err) {
          setError(err instanceof Error ? err.message : "Could not save");
        }
      }}
    >
      <Field label="Code">
        <Input required value={code} onChange={(e) => setCode(e.target.value)} placeholder="IT" />
      </Field>
      <Field label="Name">
        <Input required value={name} onChange={(e) => setName(e.target.value)} placeholder="Information Technology" />
      </Field>
      <div className="flex gap-2">
        <Button type="submit">Save</Button>
        <Button type="button" variant="ghost" onClick={onCancel}>
          Cancel
        </Button>
      </div>
      <div className="sm:col-span-3">
        <ErrorText>{error}</ErrorText>
      </div>
    </form>
  );
}
