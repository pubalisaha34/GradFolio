"use client";

/** User management (FR-A1): every account, create accounts of any role, disable or re-enable them. */

import { useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { ErrorText, Field, Pill, Select } from "@/components/dashboard/bits";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api, type Role, type User } from "@/lib/api";
import { ROLE_LABEL, useAuth } from "@/lib/auth";
import { jsonInit } from "@/lib/dashboard-api";
import { useApi } from "@/lib/use-api";

export default function AdminHome() {
  const { user: me } = useAuth();
  const { data, error, loading, reload } = useApi<User[]>("/admin/users");
  const [roleFilter, setRoleFilter] = useState<Role | "">("");
  const [adding, setAdding] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  async function setActive(u: User, is_active: boolean) {
    setActionError(null);
    try {
      await api(`/admin/users/${u.user_id}`, jsonInit("PUT", { is_active }));
      reload();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Could not save");
    }
  }

  const shown = data?.filter((u) => !roleFilter || u.role === roleFilter) ?? [];

  return (
    <>
      <PageHeader
        title="Administration"
        subtitle="User accounts and roles"
        actions={<Button onClick={() => setAdding((a) => !a)}>{adding ? "Cancel" : "Create account"}</Button>}
      />
      <div className="flex flex-col gap-6 p-8">
        {adding && (
          <NewUserForm
            onCreated={() => {
              setAdding(false);
              reload();
            }}
          />
        )}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between gap-4">
            <CardTitle className="text-lg">Users ({shown.length})</CardTitle>
            <Select className="w-48" value={roleFilter} onChange={(e) => setRoleFilter(e.target.value as Role | "")} aria-label="Role">
              <option value="">All roles</option>
              {(Object.keys(ROLE_LABEL) as Role[]).map((r) => (
                <option key={r} value={r}>
                  {ROLE_LABEL[r]}
                </option>
              ))}
            </Select>
          </CardHeader>
          <CardContent>
            {loading && <p className="text-muted-foreground">Loading…</p>}
            <ErrorText>{error || actionError}</ErrorText>
            <ul className="divide-y">
              {shown.map((u) => (
                <li key={u.user_id} className="flex flex-wrap items-center gap-x-4 gap-y-2 py-3">
                  <div className="min-w-48 flex-1">
                    <p className="font-medium">{u.display_name}</p>
                    <p className="text-sm break-all text-muted-foreground">{u.email}</p>
                  </div>
                  <Badge variant="secondary">{ROLE_LABEL[u.role]}</Badge>
                  {u.is_active ? <Pill tone="green">Active</Pill> : <Pill tone="red">Disabled</Pill>}
                  {u.user_id !== me?.user_id && (
                    <Button variant="outline" size="sm" className="w-24" onClick={() => setActive(u, !u.is_active)}>
                      {u.is_active ? "Disable" : "Enable"}
                    </Button>
                  )}
                  {u.user_id === me?.user_id && <span className="w-24 text-center text-sm text-muted-foreground">You</span>}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>
    </>
  );
}

function NewUserForm({ onCreated }: { onCreated: () => void }) {
  const [form, setForm] = useState({ full_name: "", email: "", password: "", role: "placement_cell" as Role, company_name: "" });
  const [error, setError] = useState<string | null>(null);
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm({ ...form, [k]: e.target.value });

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">New account</CardTitle>
      </CardHeader>
      <CardContent>
        <form
          className="grid gap-3 md:grid-cols-3"
          onSubmit={async (e) => {
            e.preventDefault();
            setError(null);
            try {
              await api(
                "/admin/users",
                jsonInit("POST", { ...form, company_name: form.role === "recruiter" ? form.company_name : null }),
              );
              onCreated();
            } catch (err) {
              setError(err instanceof Error ? err.message : "Could not create the account");
            }
          }}
        >
          <Field label="Role">
            <Select value={form.role} onChange={set("role")}>
              {(Object.keys(ROLE_LABEL) as Role[]).map((r) => (
                <option key={r} value={r}>
                  {ROLE_LABEL[r]}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Full name">
            <Input required value={form.full_name} onChange={set("full_name")} />
          </Field>
          <Field label="Email">
            <Input required type="email" value={form.email} onChange={set("email")} />
          </Field>
          <Field label="First password (at least 8 characters)">
            <Input required minLength={8} type="password" value={form.password} onChange={set("password")} />
          </Field>
          {form.role === "recruiter" && (
            <Field label="Company (created if new)">
              <Input required value={form.company_name} onChange={set("company_name")} />
            </Field>
          )}
          <div className="flex items-center gap-3 md:col-span-3">
            <Button type="submit">Create account</Button>
            <ErrorText>{error}</ErrorText>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
