"use client";

/**
 * The "Domain readiness" card on the student dashboard: the top domains as bars,
 * with a link to the full readiness page (/student/readiness).
 */

import Link from "next/link";

import { scoreColor } from "@/components/score-ring";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { DomainReadiness } from "@/lib/domain-readiness";
import { useApi } from "@/lib/use-api";

export function ReadinessSummary({ show = 4 }: { show?: number }) {
  const { data, error, loading } = useApi<DomainReadiness>("/students/me/domain-readiness");

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">Domain readiness</CardTitle>
        <CardDescription>Indicative, based on evidence documented in your profile</CardDescription>
      </CardHeader>
      <CardContent>
        {loading && <p className="text-sm text-muted-foreground">Loading…</p>}
        {error && <p className="text-sm text-destructive">Could not load readiness: {error}</p>}
        {data && data.domains.every((d) => d.score === 0) && (
          <p className="rounded-lg bg-secondary p-4 text-sm text-muted-foreground">
            Add skills, projects, experience or certifications (or verify your resume) to see your readiness for the
            nine career domains.
          </p>
        )}
        {data && data.domains.some((d) => d.score > 0) && (
          <ul className="flex flex-col gap-3">
            {data.domains.slice(0, show).map((domain) => (
              <li key={domain.slug}>
                <Link href={`/student/readiness?domain=${domain.slug}`} className="group block">
                  <div className="flex justify-between text-sm">
                    <span className="font-medium group-hover:text-primary">{domain.name}</span>
                    <span className="text-muted-foreground">{Math.round(domain.score)}</span>
                  </div>
                  <div className="mt-1 h-2 overflow-hidden rounded-full bg-secondary">
                    <div
                      className="h-full rounded-full"
                      style={{ width: `${domain.score}%`, background: scoreColor(domain.score) }}
                    />
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        )}
        {data && (
          <Link href="/student/readiness" className="mt-4 inline-block text-sm text-primary hover:underline">
            See all nine domains, gaps and next steps
          </Link>
        )}
      </CardContent>
    </Card>
  );
}
