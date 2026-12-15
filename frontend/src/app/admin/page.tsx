"use client";

import { PageHeader } from "@/components/app-shell";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { User } from "@/lib/api";
import { ROLE_LABEL } from "@/lib/auth";
import { useApi } from "@/lib/use-api";

/** First admin screen: every user account and its role. */
export default function AdminHome() {
  const { data, error, loading } = useApi<User[]>("/admin/users");

  return (
    <>
      <PageHeader title="Administration" subtitle="User accounts and roles" />
      <div className="p-8">
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">Users ({data?.length ?? 0})</CardTitle>
          </CardHeader>
          <CardContent>
            {loading && <p className="text-muted-foreground">Loading…</p>}
            {error && <p className="text-destructive">{error}</p>}
            {data && (
              <ul className="divide-y">
                {data.map((u) => (
                  <li key={u.user_id} className="flex items-center gap-4 py-3">
                    <div className="min-w-0 flex-1">
                      <p className="font-medium">{u.display_name}</p>
                      <p className="text-sm text-muted-foreground">{u.email}</p>
                    </div>
                    <Badge variant="secondary">{ROLE_LABEL[u.role]}</Badge>
                    {!u.is_active && <Badge variant="destructive">Disabled</Badge>}
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
