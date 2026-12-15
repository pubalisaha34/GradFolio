"use client";

/** The student's applications: status, the match score frozen when they applied, and withdraw. */

import Link from "next/link";
import { useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { api } from "@/lib/api";
import type { Application } from "@/lib/jobs";
import { useApi } from "@/lib/use-api";

// Withdrawing is possible until the recruiter moves on to interviews or a decision.
const WITHDRAWABLE = new Set(["applied", "shortlisted"]);

export default function ApplicationsPage() {
  const applications = useApi<Application[]>("/students/me/applications");
  const [error, setError] = useState<string | null>(null);

  async function withdraw(id: number) {
    setError(null);
    try {
      await api(`/students/me/applications/${id}/withdraw`, { method: "POST" });
      applications.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not withdraw");
    }
  }

  return (
    <>
      <PageHeader title="Applications" subtitle="Every job you have applied to, newest first." />
      <div className="flex max-w-4xl flex-col gap-4 p-8">
        {error && <p className="text-sm text-destructive">{error}</p>}
        {applications.loading && !applications.data && <p className="text-muted-foreground">Loading…</p>}
        {applications.data?.length === 0 && (
          <p className="text-muted-foreground">
            No applications yet.{" "}
            <Link href="/student/jobs" className="text-primary hover:underline">
              Browse jobs
            </Link>
          </p>
        )}
        {applications.data?.map((a) => (
          <Card key={a.application_id} className="py-4">
            <CardContent className="flex flex-wrap items-center gap-4">
              <div className="min-w-0 flex-1">
                <Link href={`/student/jobs?job=${a.job_id}`} className="font-semibold hover:underline">
                  {a.job_title}
                </Link>
                <p className="text-sm text-muted-foreground">
                  {a.company_name} · applied {new Date(a.applied_at).toLocaleDateString()}
                  {a.match_score !== null && ` · match score at the time ${Math.round(Number(a.match_score))}`}
                </p>
              </div>
              <Badge variant="secondary" className="capitalize">
                {a.status}
              </Badge>
              {WITHDRAWABLE.has(a.status) && (
                <Button variant="outline" size="sm" onClick={() => withdraw(a.application_id)}>
                  Withdraw
                </Button>
              )}
            </CardContent>
          </Card>
        ))}
      </div>
    </>
  );
}
