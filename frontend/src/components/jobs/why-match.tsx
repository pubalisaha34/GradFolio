"use client";

/**
 * "Why this job matches": how many of the 100 points each factor adds to the Job Match Score.
 *
 * Each row is one factor. The grey track is the most that factor can add for this job
 * (its share of the weights), the blue fill is what it adds now, so the empty part is
 * the points still on the table. Rows share one scale, so a long track means a factor
 * that counts for a lot. Only the student's own profile is shown; there is no
 * comparison with other students.
 */

import { ThumbsUp, TrendingUp } from "lucide-react";

import { formatPoints, type MatchFactor, type WhyMatch } from "@/lib/insights";

export function WhyThisJobMatches({ why }: { why: WhyMatch }) {
  const applying = why.factors.filter((f) => f.applies);
  const scale = Math.max(...applying.map((f) => f.max_points), 1);
  const unused = why.factors.filter((f) => !f.applies);

  return (
    <section aria-labelledby="why-match">
      <h3 id="why-match" className="font-semibold">
        Why this job matches
      </h3>
      <p className="mb-4 text-sm text-muted-foreground">{why.headline}</p>

      <ul className="flex flex-col gap-3">
        {applying.map((factor) => (
          <FactorRow key={factor.id} factor={factor} scale={scale} />
        ))}
      </ul>
      {unused.length > 0 && (
        <p className="mt-2 text-xs text-muted-foreground">
          Not used for this job: {unused.map((f) => `${f.label} (${f.detail})`).join("; ")}
        </p>
      )}

      {(why.strengths.length > 0 || why.gaps.length > 0) && (
        <div className="mt-4 grid gap-3 md:grid-cols-2">
          {why.strengths.length > 0 && (
            <SummaryBox icon={<ThumbsUp className="size-4 text-success" />} title="Working for you" lines={why.strengths} />
          )}
          {why.gaps.length > 0 && (
            <SummaryBox icon={<TrendingUp className="size-4 text-warning" />} title="Most room to grow" lines={why.gaps} />
          )}
        </div>
      )}
    </section>
  );
}

function FactorRow({ factor, scale }: { factor: MatchFactor; scale: number }) {
  const track = (factor.max_points / scale) * 100;
  const fill = factor.max_points ? (factor.points / factor.max_points) * 100 : 0;
  const label = `${factor.label}: adds ${formatPoints(factor.points)} of ${formatPoints(factor.max_points)} points`;
  return (
    <li className="text-sm" title={`${label}. ${factor.detail}`}>
      <div className="flex items-baseline justify-between gap-4">
        <span className="font-medium">{factor.label}</span>
        <span className="tabular-nums text-muted-foreground">
          <span className="font-semibold text-foreground">+{formatPoints(factor.points)}</span> of{" "}
          {formatPoints(factor.max_points)} pts
        </span>
      </div>
      <div
        role="meter"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={factor.max_points}
        aria-valuenow={factor.points}
        className="mt-1 h-2 overflow-hidden rounded-full bg-secondary"
        style={{ width: `${track}%` }}
      >
        <div className="h-full rounded-full bg-primary" style={{ width: `${fill}%` }} />
      </div>
      <p className="mt-1 text-xs text-muted-foreground">{factor.detail}</p>
    </li>
  );
}

function SummaryBox({ icon, title, lines }: { icon: React.ReactNode; title: string; lines: string[] }) {
  return (
    <div className="rounded-lg border p-3 text-sm">
      <p className="mb-1 flex items-center gap-2 font-semibold">
        {icon} {title}
      </p>
      <ul className="flex flex-col gap-1 text-muted-foreground">
        {lines.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
    </div>
  );
}

/**
 * Compact version for a job card: one bar out of 100 made of the factors' points
 * (separated by small gaps; hover a segment for its name), plus the two factors that
 * add the most, in words.
 */
export function FactorStrip({ factors }: { factors: MatchFactor[] }) {
  const applying = factors.filter((f) => f.applies && f.points > 0);
  if (applying.length === 0) return null;
  const top = [...applying].sort((a, b) => b.points - a.points).slice(0, 2);
  return (
    <div className="mt-3">
      <div className="flex h-1.5 gap-0.5 overflow-hidden rounded-full bg-secondary" aria-hidden>
        {applying.map((f) => (
          <div
            key={f.id}
            className="h-full bg-primary first:rounded-l-full"
            style={{ width: `${f.points}%` }}
            title={`${f.label}: +${formatPoints(f.points)} of ${formatPoints(f.max_points)} pts`}
          />
        ))}
      </div>
      <p className="mt-1 text-xs text-muted-foreground">
        Biggest boost: {top.map((f) => `${f.label} +${formatPoints(f.points)}`).join(", ")}
      </p>
    </div>
  );
}
