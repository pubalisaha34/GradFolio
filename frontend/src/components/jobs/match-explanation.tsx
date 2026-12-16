"use client";

/**
 * The explanation behind a Job Match Score (DFD step 6.6): the score parts and their
 * weights, matched / related / missing skills, relevant projects and suggestions.
 */

import { CheckCircle2, CircleAlert, CircleDashed, Lightbulb } from "lucide-react";

import { ScoreRing } from "@/components/score-ring";
import { Badge } from "@/components/ui/badge";
import { Progress } from "@/components/ui/progress";
import { WhyThisJobMatches } from "@/components/jobs/why-match";
import type { WhyMatch } from "@/lib/insights";
import type { Match } from "@/lib/jobs";

/** `why`, when given (the student view), replaces the plain score table with per-factor points. */
export function MatchExplanation({ match, why }: { match: Match; why?: WhyMatch | null }) {
  if (!match.is_eligible) {
    return (
      <div className="rounded-lg bg-danger-soft p-4 text-sm text-destructive">
        <p className="font-semibold">Not eligible, so no match score is calculated.</p>
        <ul className="mt-2 list-disc pl-5">
          {match.ineligibility_reasons.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      </div>
    );
  }
  const explanation = match.explanation;
  const score = match.overall_score === null ? null : Number(match.overall_score);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center gap-5">
        <ScoreRing value={score} size={96} />
        <div>
          <p className="text-lg font-semibold">Job Match Score</p>
          <p className="text-sm text-muted-foreground">
            Weighted from the parts below. A guide for you, not a hiring decision.
          </p>
        </div>
      </div>

      {why && <WhyThisJobMatches why={why} />}

      {explanation && !why && (
        <section>
          <h3 className="mb-3 font-semibold">How the score is made</h3>
          <ul className="flex flex-col gap-3">
            {explanation.components.map((c) => (
              <li key={c.id} className="text-sm">
                <div className="flex items-baseline justify-between gap-4">
                  <span className="font-medium">
                    {c.label} <span className="text-xs text-muted-foreground">(weight {c.weight})</span>
                  </span>
                  <span className="text-muted-foreground">
                    {c.applies ? `${c.score} / 100 → +${c.contribution}` : "not used for this job"}
                  </span>
                </div>
                {c.applies && <Progress value={c.score ?? 0} className="mt-1 h-1.5" />}
                <p className="mt-1 text-xs text-muted-foreground">{c.detail}</p>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="grid gap-4 md:grid-cols-3">
        <SkillList
          title="Matched"
          icon={<CheckCircle2 className="size-4 text-success" />}
          items={match.matched_skills.map((m) => ({
            skill: m.skill,
            type: m.type,
            note: m.written_as && m.match === "alias" ? `as "${m.written_as}", ${m.source}` : m.source,
          }))}
        />
        <SkillList
          title="Partly matched"
          icon={<CircleDashed className="size-4 text-warning" />}
          items={match.partial_skills.map((p) => ({ skill: p.skill, type: p.type, note: p.reason }))}
        />
        <SkillList
          title="Missing"
          icon={<CircleAlert className="size-4 text-destructive" />}
          items={match.missing_skills.map((m) => ({ skill: m.skill, type: m.type, note: null }))}
        />
      </section>

      {explanation && (
        <section>
          <h3 className="mb-2 font-semibold">Relevant projects</h3>
          {explanation.relevant_projects.length === 0 ? (
            <p className="text-sm text-muted-foreground">None of your projects is closely related to this job yet.</p>
          ) : (
            <ul className="flex flex-col gap-2 text-sm">
              {explanation.relevant_projects.map((p) => (
                <li key={p.title} className="flex flex-wrap items-center gap-2">
                  <span className="font-medium">{p.title}</span>
                  <Badge variant="secondary">{p.relevance}% relevant</Badge>
                  {p.job_skills_used.length > 0 && (
                    <span className="text-muted-foreground">uses {p.job_skills_used.join(", ")}</span>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      {explanation && explanation.suggestions.length > 0 && (
        <section className="rounded-lg bg-secondary p-4">
          <h3 className="mb-2 flex items-center gap-2 font-semibold">
            <Lightbulb className="size-4 text-brand" /> How to improve this match
          </h3>
          <ul className="list-disc pl-5 text-sm">
            {explanation.suggestions.map((s) => (
              <li key={s} className="mb-1">
                {s}
              </li>
            ))}
          </ul>
        </section>
      )}

      {explanation && (
        <p className="text-xs text-muted-foreground">
          Meaning compared with: {explanation.method_label}. Weights version {match.weights_version}.
        </p>
      )}
    </div>
  );
}

function SkillList({
  title,
  icon,
  items,
}: {
  title: string;
  icon: React.ReactNode;
  items: { skill: string; type: string; note: string | null }[];
}) {
  return (
    <div className="rounded-lg border p-3">
      <p className="mb-2 flex items-center gap-2 text-sm font-semibold">
        {icon} {title} ({items.length})
      </p>
      {items.length === 0 ? (
        <p className="text-xs text-muted-foreground">None</p>
      ) : (
        <ul className="flex flex-col gap-1.5 text-sm">
          {items.map((item) => (
            <li key={item.skill}>
              <span className="font-medium">{item.skill}</span>
              {item.type === "preferred" && <span className="text-xs text-muted-foreground"> (preferred)</span>}
              {item.note && <p className="text-xs text-muted-foreground">{item.note}</p>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
