"use client";

/**
 * Skill-gap roadmap: what to learn or build next for a target job or career domain.
 *
 * The student picks a target (an open job or one of the nine domains). The page shows
 * numbered milestones, most useful first, each with skills or profile factors to work
 * on, suggested learning topics, a small project idea and the estimated points it would
 * add. The target is kept in the address (?job=3 or ?domain=devops) so the job page and
 * the readiness page can link straight here.
 *
 * Everything is about the student's own profile. Nothing ranks or compares students.
 */

import { ArrowRight, BookOpen, CheckCircle2, ChevronDown, CircleAlert, CircleDashed, Hammer, TrendingUp } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { ScoreRing } from "@/components/score-ring";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { formatPoints, type Roadmap, type RoadmapItem, type RoadmapTargets } from "@/lib/insights";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

export default function RoadmapPage() {
  return (
    <>
      <PageHeader
        title="Skill roadmap"
        subtitle="Pick a job or a career domain and see what to learn or build next, most useful first"
      />
      {/* useSearchParams needs a Suspense boundary (it reads the address at runtime). */}
      <Suspense fallback={<p className="p-8 text-muted-foreground">Loading…</p>}>
        <RoadmapBrowser />
      </Suspense>
    </>
  );
}

function RoadmapBrowser() {
  const targets = useApi<RoadmapTargets>("/roadmap/targets");
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();

  if (targets.loading && !targets.data) return <p className="p-8 text-muted-foreground">Loading…</p>;
  if (!targets.data) return <p className="p-8 text-destructive">Could not load targets: {targets.error}</p>;

  const job = params.get("job");
  const domain = params.get("domain");
  // Default: the first career domain, so the page is useful even with no open jobs.
  const value = job ? `job:${job}` : `domain:${domain ?? targets.data.domains[0]?.slug ?? ""}`;
  const path = value.startsWith("job:") ? `/roadmap/jobs/${value.slice(4)}` : `/roadmap/domains/${value.slice(7)}`;

  function choose(next: string) {
    const [kind, id] = next.split(":");
    router.replace(`${pathname}?${kind}=${encodeURIComponent(id)}`, { scroll: false });
  }

  return (
    <div className="flex flex-col gap-6 p-8">
      <label className="flex flex-col gap-1.5 text-sm font-medium sm:max-w-md">
        Target
        <select
          value={value}
          onChange={(e) => choose(e.target.value)}
          className="h-10 rounded-md border border-input bg-card px-3 text-sm font-normal"
        >
          {targets.data.jobs.length > 0 && (
            <optgroup label="Open jobs">
              {targets.data.jobs.map((j) => (
                <option key={j.job_id} value={`job:${j.job_id}`}>
                  {j.title} · {j.company_name}
                </option>
              ))}
            </optgroup>
          )}
          <optgroup label="Career domains">
            {targets.data.domains.map((d) => (
              <option key={d.slug} value={`domain:${d.slug}`}>
                {d.name}
              </option>
            ))}
          </optgroup>
        </select>
      </label>
      {/* `key` reloads the plan when another target is picked. */}
      <RoadmapView key={path} path={path} />
    </div>
  );
}

function RoadmapView({ path }: { path: string }) {
  const { data, error, loading } = useApi<Roadmap>(path);
  // Phones and tablets show one step open at a time; tap a step's title to open it.
  const [openStep, setOpenStep] = useState<number | null>(1);
  if (loading && !data) return <p className="text-muted-foreground">Building your roadmap…</p>;
  if (!data) return <p className="text-destructive">Could not load this roadmap: {error}</p>;

  const gain = data.milestones.reduce((sum, m) => sum + m.points, 0);
  const isJob = data.target_type === "job";

  return (
    <div className="grid gap-6 xl:grid-cols-3">
      <div className="flex flex-col gap-6 xl:col-span-2">
        {data.blockers.length > 0 && (
          <div className="rounded-lg bg-danger-soft p-4 text-sm text-destructive">
            <p className="font-semibold">You are not eligible for this job yet, so it has no match score.</p>
            <ul className="mt-1 list-disc pl-5">
              {data.blockers.map((b) => (
                <li key={b}>{b}</li>
              ))}
            </ul>
            <p className="mt-2">The skill gaps below are still worth closing for similar roles.</p>
          </div>
        )}

        {data.milestones.length === 0 ? (
          <Card>
            <CardContent className="py-8 text-center text-sm text-muted-foreground">
              Nothing left to close for this target. Your profile already covers it.
            </CardContent>
          </Card>
        ) : (
          <ol className="flex flex-col gap-4">
            {data.milestones.map((m) => (
              <li key={m.step}>
                <Card>
                  <CardHeader
                    className="flex flex-row items-start gap-4 max-lg:cursor-pointer"
                    onClick={() => setOpenStep((cur) => (cur === m.step ? null : m.step))}
                    aria-expanded={openStep === m.step}
                  >
                    <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-primary text-sm font-semibold text-primary-foreground">
                      {m.step}
                    </span>
                    <div className="min-w-0 flex-1">
                      <CardTitle className="text-lg">{m.title}</CardTitle>
                      <CardDescription>{m.why}</CardDescription>
                    </div>
                    <PointsBadge points={m.points} upTo={!isJob || m.items.some((i) => i.kind !== "skill")} />
                    <ChevronDown
                      className={cn("size-5 shrink-0 text-muted-foreground transition-transform lg:hidden", openStep === m.step && "rotate-180")}
                    />
                  </CardHeader>
                  <CardContent className={cn("flex flex-col gap-4", openStep !== m.step && "max-lg:hidden")}>
                    {m.tip && m.items.every((i) => i.note !== m.tip) && (
                      <p className="text-sm text-muted-foreground">{m.tip}</p>
                    )}
                    {m.items.map((item) => (
                      <Item key={item.name} item={item} showPoints={m.items.length > 1} />
                    ))}
                  </CardContent>
                </Card>
              </li>
            ))}
          </ol>
        )}
      </div>

      {/* On phones and tablets the summary comes first, above the steps. */}
      <div className="flex flex-col gap-6 max-lg:order-first">
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">{data.target_name}</CardTitle>
            <CardDescription>{data.target_detail}</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <div className="flex items-center gap-4">
              <ScoreRing value={data.score} size={80} />
              <div className="text-sm">
                <p className="font-semibold">{data.score_label}</p>
                {data.potential_score !== null && gain > 0 && (
                  <p className="flex items-center gap-1 text-muted-foreground">
                    <TrendingUp className="size-4 text-success" />
                    Up to {formatPoints(data.potential_score)} after this roadmap
                  </p>
                )}
              </div>
            </div>
            <Link
              href={isJob ? `/student/jobs?job=${data.target_id}` : `/student/readiness?domain=${data.target_id}`}
              className="flex items-center gap-1 text-sm font-medium text-primary hover:underline"
            >
              {isJob ? "Open the job and its match details" : "Open the readiness details"}
              <ArrowRight className="size-4" />
            </Link>
          </CardContent>
        </Card>

        {data.strengths.length > 0 && (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 text-lg">
                <CheckCircle2 className="size-5 text-success" /> Already in your profile
              </CardTitle>
            </CardHeader>
            <CardContent className="flex flex-wrap gap-2">
              {data.strengths.map((s) => (
                <Badge key={s} variant="secondary">
                  {s}
                </Badge>
              ))}
            </CardContent>
          </Card>
        )}

        <p className="rounded-lg bg-secondary px-4 py-3 text-xs text-muted-foreground">{data.disclaimer}</p>
      </div>
    </div>
  );
}

function PointsBadge({ points, upTo }: { points: number; upTo: boolean }) {
  return (
    <Badge className="shrink-0 bg-success-soft text-success">
      {upTo ? "up to " : ""}+{formatPoints(points)} pts
    </Badge>
  );
}

const STATUS = {
  missing: { icon: CircleAlert, text: "Not shown yet", className: "text-destructive" },
  partial: { icon: CircleDashed, text: "Related skill shown", className: "text-warning" },
  improve: { icon: TrendingUp, text: "Can be stronger", className: "text-warning" },
} as const;

function Item({ item, showPoints }: { item: RoadmapItem; showPoints: boolean }) {
  const status = STATUS[item.status];
  const Icon = status.icon;
  return (
    <div className="rounded-lg border p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-semibold">{item.name}</span>
        {item.requirement && <Badge variant="outline">{item.requirement}</Badge>}
        <span className={`flex items-center gap-1 text-xs ${status.className}`}>
          <Icon className="size-3.5" /> {status.text}
        </span>
        {showPoints && (
          <span className="ml-auto text-xs tabular-nums text-muted-foreground">+{formatPoints(item.points)} pts</span>
        )}
      </div>
      {item.note && <p className="mt-1 text-sm text-muted-foreground">{item.note}</p>}
      {(item.topics.length > 0 || item.project) && (
        <div className="mt-3 grid gap-3 md:grid-cols-2">
          {item.topics.length > 0 && (
            <div>
              <p className="mb-1 flex items-center gap-1.5 text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                <BookOpen className="size-3.5" /> Learn
              </p>
              <ul className="list-disc pl-5 text-sm">
                {item.topics.map((t) => (
                  <li key={t}>{t}</li>
                ))}
              </ul>
            </div>
          )}
          {item.project && (
            <div>
              <p className="mb-1 flex items-center gap-1.5 text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                <Hammer className="size-3.5" /> Build
              </p>
              <p className="text-sm">{item.project}</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
