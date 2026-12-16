"use client";

/**
 * Charts for the placement analytics page. Same look as the department chart: thin
 * bars in the primary blue, recessive grid, the value printed beside each bar, and a
 * tooltip with the counts behind it on hover. The two-series skills chart has a legend,
 * and both series carry their value as a label, so identity never rests on colour alone.
 */

import { useState } from "react";

import type { DomainReadinessRow, DriveFunnel, SkillGapRow } from "@/lib/dashboard-api";
import { cn } from "@/lib/utils";

// Second series colour for the skills chart (orange, checked for colour-blind separation from --primary).
const STUDENTS_COLOR = "#e0821e";

function Tooltip({ children }: { children: React.ReactNode }) {
  return (
    <div className="pointer-events-none absolute top-full left-1/3 z-10 mt-1 w-60 rounded-lg border bg-popover p-3 text-xs shadow-md">
      {children}
    </div>
  );
}

function Empty({ children }: { children: React.ReactNode }) {
  return <p className="py-10 text-center text-sm text-muted-foreground">{children}</p>;
}

/** A 0-100 horizontal track with a bar; `mark` draws a dashed reference line. */
function Track({ value, color, mark, dim }: { value: number; color?: string; mark?: number; dim?: boolean }) {
  return (
    <div className="relative h-3 flex-1">
      <div
        className={cn("absolute inset-y-0 left-0 rounded-r-[4px] transition-opacity", !color && "bg-primary")}
        style={{ width: `${Math.max(0, Math.min(100, value))}%`, background: color, opacity: dim ? 0.55 : 1 }}
      />
      {mark !== undefined && (
        <div className="absolute -inset-y-1 border-l border-dashed border-muted-foreground/60" style={{ left: `${mark}%` }} />
      )}
    </div>
  );
}

/** Average readiness of the cohort in each domain, highest first. */
export function ReadinessChart({ rows, threshold }: { rows: DomainReadinessRow[]; threshold: number }) {
  const [hover, setHover] = useState<string | null>(null);
  if (!rows.length) return <Empty>No students in this group yet.</Empty>;
  return (
    <div className="flex flex-col gap-2.5" role="img" aria-label="Average readiness score in each domain">
      {rows.map((r) => (
        <div
          key={r.slug}
          className="relative flex items-center gap-3 text-sm"
          onMouseEnter={() => setHover(r.slug)}
          onMouseLeave={() => setHover(null)}
        >
          <span className="w-44 shrink-0 truncate text-muted-foreground" title={r.name}>
            {r.name}
          </span>
          <Track value={r.average_score} mark={threshold} dim={hover !== null && hover !== r.slug} />
          <span className="w-12 text-right font-semibold">{Math.round(r.average_score)}%</span>
          {hover === r.slug && (
            <Tooltip>
              <p className="font-semibold">{r.name}</p>
              <p className="mt-1">Average readiness {r.average_score}%</p>
              <p>{r.strong_students} with strong evidence (70+)</p>
              <p>Best-fit domain for {r.best_fit_students} student(s)</p>
            </Tooltip>
          )}
        </div>
      ))}
      <p className="mt-1 flex items-center gap-2 text-xs text-muted-foreground">
        <span className="inline-block h-3 border-l border-dashed border-muted-foreground/60" />
        {threshold}%: below this a student is at the early stage in the domain
      </p>
    </div>
  );
}

/** Share of jobs asking for a skill against the share of students who have it. */
export function SkillsGapChart({ rows }: { rows: SkillGapRow[] }) {
  const [hover, setHover] = useState<string | null>(null);
  if (!rows.length) return <Empty>No published jobs list skills for this group yet.</Empty>;
  return (
    <div className="flex flex-col gap-3">
      <div className="flex gap-5 text-xs text-muted-foreground">
        <span className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-sm bg-primary" /> Jobs asking for it
        </span>
        <span className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-sm" style={{ background: STUDENTS_COLOR }} /> Students who have it
        </span>
      </div>
      {rows.map((r) => (
        <div
          key={r.skill}
          className="relative flex items-center gap-3 text-sm"
          onMouseEnter={() => setHover(r.skill)}
          onMouseLeave={() => setHover(null)}
        >
          <span className="w-28 shrink-0 truncate font-medium" title={r.skill}>
            {r.skill}
          </span>
          <div className="flex flex-1 flex-col gap-0.5">
            {/* 2px gap between the pair */}
            <div className="flex items-center gap-2">
              <Track value={r.jobs_percent} dim={hover !== null && hover !== r.skill} />
              <span className="w-10 text-right text-xs">{r.jobs_percent}%</span>
            </div>
            <div className="flex items-center gap-2">
              <Track value={r.students_percent} color={STUDENTS_COLOR} dim={hover !== null && hover !== r.skill} />
              <span className="w-10 text-right text-xs">{r.students_percent}%</span>
            </div>
          </div>
          <span
            className={cn("w-14 text-right text-xs font-semibold", r.gap > 0 ? "text-destructive" : "text-success")}
            title="Shortfall in percentage points"
          >
            {r.gap > 0 ? `+${r.gap}` : r.gap < 0 ? `−${-r.gap}` : "0"}
          </span>
          {hover === r.skill && (
            <Tooltip>
              <p className="font-semibold">{r.skill}</p>
              <p className="mt-1">
                Asked for by {r.jobs} job(s) ({r.jobs_percent}%), required in {r.required_in}
              </p>
              <p>
                Listed by {r.students} student(s) ({r.students_percent}%)
              </p>
            </Tooltip>
          )}
        </div>
      ))}
      <p className="text-xs text-muted-foreground">
        The last column is the shortfall, jobs % minus students %: a positive number means fewer students have the skill
        than jobs ask for it, so it is a good candidate for training.
      </p>
    </div>
  );
}

const STAGES: { key: keyof DriveFunnel; label: string }[] = [
  { key: "eligible", label: "Eligible" },
  { key: "applied", label: "Applied" },
  { key: "shortlisted", label: "Shortlisted" },
  { key: "interviewed", label: "Interviewed" },
  { key: "offered", label: "Offered" },
];

/** Distinct students at each stage of a drive, with the conversion from the stage before. */
export function FunnelChart({ funnel }: { funnel: DriveFunnel }) {
  const [hover, setHover] = useState<string | null>(null);
  const values = STAGES.map((s) => funnel[s.key] as number);
  const top = Math.max(1, ...values);
  if (values.every((v) => v === 0)) return <Empty>No eligible students or applications for this drive yet.</Empty>;
  return (
    <div className="flex flex-col gap-3" role="img" aria-label="Students at each stage of the drive">
      {STAGES.map((stage, i) => {
        const value = values[i];
        const previous = i > 0 ? values[i - 1] : null;
        const conversion = previous ? Math.round((100 * value) / previous) : null;
        return (
          <div
            key={stage.key}
            className="relative flex items-center gap-3 text-sm"
            onMouseEnter={() => setHover(stage.key)}
            onMouseLeave={() => setHover(null)}
          >
            <span className="w-24 shrink-0 text-muted-foreground">{stage.label}</span>
            <div className="relative h-7 flex-1">
              <div
                className="absolute inset-y-0 left-0 rounded-r-[4px] bg-primary transition-opacity"
                style={{ width: `${(100 * value) / top}%`, opacity: hover && hover !== stage.key ? 0.55 : 1 }}
              />
            </div>
            <span className="w-10 text-right font-semibold">{value}</span>
            <span className="w-20 text-right text-xs text-muted-foreground">
              {conversion !== null ? `${conversion}% of prev.` : ""}
            </span>
            {hover === stage.key && (
              <Tooltip>
                <p className="font-semibold">{stage.label}</p>
                <p className="mt-1">{value} student(s)</p>
                {previous !== null && (
                  <p>
                    {conversion ?? 0}% of the {previous} at the stage before
                  </p>
                )}
              </Tooltip>
            )}
          </div>
        );
      })}
    </div>
  );
}
