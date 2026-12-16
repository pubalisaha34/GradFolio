"use client";

/**
 * Domain readiness page (report section 6.5, module 5).
 *
 * Left: the nine career domains with their indicative readiness scores.
 * Right: the chosen domain's competency-wise bars, the evidence found for each
 * competency, strengths, gaps and suggested next steps.
 *
 * The scores only reflect evidence documented in the profile and resume; the page
 * says so at the top. "Save snapshot" stores the current result so the history
 * shows progress (a snapshot is also saved every time a resume is verified).
 */

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { BackToList } from "@/components/mobile-view";
import { ScoreRing, scoreColor } from "@/components/score-ring";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { SOURCE_LABEL, type CompetencyResult, type DomainReadiness, type DomainResult } from "@/lib/domain-readiness";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";
import { revealDetail } from "@/lib/reveal";

export default function ReadinessPage() {
  return (
    <>
      <PageHeader
        title="Domain readiness"
        subtitle="How much evidence your profile and resume document for nine career domains"
      />
      {/* useSearchParams (the ?domain= link) needs a Suspense boundary in Next.js. */}
      <Suspense fallback={<p className="p-8 text-muted-foreground">Loading…</p>}>
        <Readiness />
      </Suspense>
    </>
  );
}

function Readiness() {
  const { data, error, loading, reload } = useApi<DomainReadiness>("/students/me/domain-readiness");
  const searchParams = useSearchParams();
  const router = useRouter();
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);

  if (loading && !data) return <p className="p-8 text-muted-foreground">Loading your readiness…</p>;
  if (error || !data) return <p className="p-8 text-destructive">Could not load readiness: {error}</p>;

  const selected = data.domains.find((d) => d.slug === searchParams.get("domain")) ?? data.domains[0];
  // Phones and tablets show the domain list and the chosen domain as two screens.
  const detailOpen = searchParams.has("domain");

  async function saveSnapshot() {
    setSaving(true);
    setSaveError(null);
    try {
      await api("/students/me/domain-readiness", { method: "POST" });
      await reload();
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Could not save");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="flex flex-col gap-6 p-8">
      {/* The disclaimer required by the project report: evidence, not competence. */}
      <p className={cn("rounded-lg bg-secondary px-4 py-3 text-sm text-muted-foreground", detailOpen && "max-lg:hidden")}>
        {data.disclaimer}
      </p>

      <div className="grid gap-6 xl:grid-cols-3">
        {/* --- Domain list --- */}
        <Card className={cn("self-start", detailOpen && "max-lg:hidden")}>
          <CardHeader>
            <CardTitle className="text-lg">Career domains</CardTitle>
            <CardDescription>Choose a domain to see the details</CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="flex flex-col gap-1">
              {data.domains.map((domain) => (
                <li key={domain.slug}>
                  <button
                    type="button"
                    onClick={() => {
                      router.replace(`/student/readiness?domain=${domain.slug}`, { scroll: false });
                      revealDetail("domain-detail");
                    }}
                    className={cn(
                      "w-full rounded-lg px-3 py-2 text-left transition-colors hover:bg-secondary",
                      domain.slug === selected.slug && "bg-secondary",
                    )}
                  >
                    <div className="flex justify-between text-sm">
                      <span className="font-medium">{domain.name}</span>
                      <span className="text-muted-foreground">{Math.round(domain.score)}</span>
                    </div>
                    <Bar value={domain.score} />
                  </button>
                </li>
              ))}
            </ul>
            <div className="mt-4 flex flex-col gap-2 border-t pt-4">
              <Button variant="outline" onClick={saveSnapshot} disabled={saving}>
                {saving ? "Saving…" : "Save snapshot"}
              </Button>
              <p className="text-xs text-muted-foreground">
                {data.last_saved_at
                  ? `Last saved ${new Date(data.last_saved_at).toLocaleString()}`
                  : "No snapshot saved yet"}
                {" · "}Framework {data.config_version}
              </p>
              {saveError && <p className="text-xs text-destructive">{saveError}</p>}
            </div>
          </CardContent>
        </Card>

        {/* --- Selected domain --- */}
        <div id="domain-detail" className={cn("flex scroll-mt-20 flex-col gap-6 xl:col-span-2", !detailOpen && "max-lg:hidden")}>
          <BackToList label="All domains" onClick={() => router.replace("/student/readiness", { scroll: false })} />
          <DomainDetail domain={selected} />
        </div>
      </div>
    </div>
  );
}

function DomainDetail({ domain }: { domain: DomainResult }) {
  return (
    <>
      <Card>
        <CardHeader className="flex flex-row items-start justify-between gap-4">
          <div>
            <CardTitle className="text-xl">{domain.name}</CardTitle>
            <CardDescription>{domain.description}</CardDescription>
            <Badge variant="secondary" className="mt-3">
              {domain.level} · indicative
            </Badge>
          </div>
          <ScoreRing value={domain.score} />
        </CardHeader>
        <CardContent className="grid gap-4 sm:grid-cols-2">
          <TagList title="Strengths" items={domain.strengths} empty="No competency has strong evidence yet." good />
          <TagList title="Gaps" items={domain.gaps} empty="No competency is missing evidence." />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Competencies</CardTitle>
          <CardDescription>
            Each bar shows how much evidence was found for that competency. Its weight is its share of the score.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-5">
          {domain.competencies.map((competency) => (
            <Competency key={competency.key} competency={competency} />
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Suggested next steps</CardTitle>
          <CardDescription>
            Where more documented evidence would raise this score most.{" "}
            <Link href={`/student/roadmap?domain=${domain.slug}`} className="font-medium text-primary hover:underline">
              See the full skill-gap roadmap
            </Link>
          </CardDescription>
        </CardHeader>
        <CardContent>
          {domain.next_steps.length === 0 ? (
            <p className="text-sm text-muted-foreground">Every competency is fully evidenced. Well done.</p>
          ) : (
            <ol className="flex flex-col gap-3">
              {domain.next_steps.map((step, index) => (
                <li key={step} className="flex gap-3 text-sm">
                  <span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-secondary text-xs font-semibold text-primary">
                    {index + 1}
                  </span>
                  {step}
                </li>
              ))}
            </ol>
          )}
        </CardContent>
      </Card>
    </>
  );
}

/** One competency: bar, the evidence behind it and the skills not yet shown. */
function Competency({ competency }: { competency: CompetencyResult }) {
  const percent = Math.round(competency.evidence_score * 100);
  return (
    <div>
      <div className="flex justify-between gap-4 text-sm">
        <span className="font-medium">{competency.name}</span>
        <span className="shrink-0 text-muted-foreground">
          {percent}% · weight {Math.round(competency.weight * 100)}%
        </span>
      </div>
      <Bar value={percent} />
      {competency.evidence.length === 0 ? (
        <p className="mt-1 text-xs text-muted-foreground">No evidence found yet.</p>
      ) : (
        <ul className="mt-1 flex flex-col gap-0.5">
          {competency.evidence.map((item, index) => (
            <li key={`${item.source}-${index}`} className="text-xs text-muted-foreground">
              <span className="font-medium text-foreground">{SOURCE_LABEL[item.source]}:</span> {item.label}{" "}
              <span>({item.matched.join(", ")})</span>
            </li>
          ))}
        </ul>
      )}
      {competency.missing_skills.length > 0 && (
        <p className="mt-1 text-xs text-muted-foreground">Not shown yet: {competency.missing_skills.join(", ")}</p>
      )}
    </div>
  );
}

function Bar({ value }: { value: number }) {
  return (
    <div className="mt-1 h-2 overflow-hidden rounded-full bg-secondary">
      <div className="h-full rounded-full" style={{ width: `${value}%`, background: scoreColor(value) }} />
    </div>
  );
}

function TagList({ title, items, empty, good }: { title: string; items: string[]; empty: string; good?: boolean }) {
  return (
    <div>
      <p className="mb-2 text-sm font-medium">{title}</p>
      {items.length === 0 ? (
        <p className="text-xs text-muted-foreground">{empty}</p>
      ) : (
        <div className="flex flex-wrap gap-2">
          {items.map((item) => (
            <Badge key={item} className={good ? "bg-success-soft text-success" : "bg-amber-50 text-warning"}>
              {item}
            </Badge>
          ))}
        </div>
      )}
    </div>
  );
}
