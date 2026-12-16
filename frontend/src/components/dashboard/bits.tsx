/**
 * Small building blocks shared by the recruiter, placement cell and admin screens:
 * stat tiles, status badges, empty states, form fields and formatters.
 */

import type { LucideIcon } from "lucide-react";

import { Card, CardContent } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import type { ApplicationStatus } from "@/lib/api";
import type { DriveStatus, JobStatus, OfferStatus, RoundResult } from "@/lib/dashboard-api";
import { cn } from "@/lib/utils";

// --- Formatting -----------------------------------------------------------------

/** "8.40" -> "8.4"; null -> "–". */
export function num(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === "") return "–";
  return String(Number(value));
}

/** "2026-12-18" or an ISO time -> "18 Dec 2026". */
export function shortDate(value: string | null | undefined): string {
  if (!value) return "–";
  const d = new Date(value.length === 10 ? `${value}T00:00:00` : value);
  return d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

/** An ISO time -> "18 Dec 2026, 10:00" in the viewer's time zone. */
export function dateTime(value: string | null | undefined): string {
  if (!value) return "Not scheduled";
  return new Date(value).toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/** 97 -> "97th", 1 -> "1st", 12 -> "12th". */
export function ordinal(n: number): string {
  const rest = n % 100;
  if (rest >= 11 && rest <= 13) return `${n}th`;
  return `${n}${({ 1: "st", 2: "nd", 3: "rd" } as Record<number, string>)[n % 10] ?? "th"}`;
}

// --- Badges -----------------------------------------------------------------------

type Tone = "neutral" | "blue" | "green" | "amber" | "red";

const TONE: Record<Tone, string> = {
  neutral: "bg-secondary text-muted-foreground",
  blue: "bg-primary/10 text-primary",
  green: "bg-success-soft text-success",
  amber: "bg-amber-50 text-warning",
  red: "bg-danger-soft text-destructive",
};

export function Pill({ tone = "neutral", children, className }: { tone?: Tone; children: React.ReactNode; className?: string }) {
  return (
    <span className={cn("inline-flex w-fit items-center rounded-full px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap", TONE[tone], className)}>
      {children}
    </span>
  );
}

const APPLICATION_STATUS: Record<ApplicationStatus, [string, Tone]> = {
  applied: ["New", "neutral"],
  shortlisted: ["Shortlisted", "green"],
  interviewing: ["Interviewing", "blue"],
  selected: ["Selected", "green"],
  rejected: ["Not selected", "red"],
  withdrawn: ["Withdrawn", "neutral"],
};

export function ApplicationStatusBadge({ status }: { status: ApplicationStatus }) {
  const [label, tone] = APPLICATION_STATUS[status];
  return <Pill tone={tone}>{label}</Pill>;
}

export const APPLICATION_STATUS_LABEL = Object.fromEntries(
  Object.entries(APPLICATION_STATUS).map(([k, [label]]) => [k, label]),
) as Record<ApplicationStatus, string>;

const OFFER_STATUS: Record<OfferStatus, [string, Tone]> = {
  extended: ["Offer extended", "blue"],
  accepted: ["Accepted", "green"],
  declined: ["Declined", "red"],
};

export function OfferStatusBadge({ status }: { status: OfferStatus }) {
  const [label, tone] = OFFER_STATUS[status];
  return <Pill tone={tone}>{label}</Pill>;
}

const ROUND_RESULT: Record<RoundResult, [string, Tone]> = {
  scheduled: ["Scheduled", "blue"],
  passed: ["Cleared", "green"],
  failed: ["Not cleared", "red"],
  absent: ["Absent", "amber"],
};

export function RoundResultBadge({ result }: { result: RoundResult }) {
  const [label, tone] = ROUND_RESULT[result];
  return <Pill tone={tone}>{label}</Pill>;
}

const JOB_STATUS: Record<JobStatus, [string, Tone]> = {
  draft: ["Draft", "neutral"],
  pending_approval: ["Awaiting approval", "amber"],
  open: ["Open", "green"],
  closed: ["Closed", "neutral"],
};

export function JobStatusBadge({ status }: { status: JobStatus }) {
  const [label, tone] = JOB_STATUS[status];
  return <Pill tone={tone}>{label}</Pill>;
}

/** The stage of a drive, as worded by the backend ("Applications open", "Interviews"...). */
export function StageBadge({ stage, status }: { stage: string; status: DriveStatus }) {
  const tone: Tone = status === "draft" ? "amber" : status === "closed" ? "neutral" : stage === "Applications open" ? "green" : "blue";
  return <Pill tone={tone}>{stage}</Pill>;
}

// --- Layout pieces ----------------------------------------------------------------

/** A headline number card, as in the top row of the placement cell mockup. */
export function StatTile({ label, value, note, icon: Icon }: { label: string; value: React.ReactNode; note?: string; icon?: LucideIcon }) {
  return (
    <Card data-stat-tile className="gap-1 py-5">
      <CardContent className="px-6">
        <p className="flex items-center gap-2 font-medium text-muted-foreground max-sm:text-sm">
          {Icon && <Icon className="size-4" />}
          {label}
        </p>
        <p className="mt-1 text-4xl font-bold">{value}</p>
        {note && <p className="mt-1 text-sm text-muted-foreground">{note}</p>}
      </CardContent>
    </Card>
  );
}

/** A friendly message where a list would be, when there is nothing to show yet. */
export function EmptyState({ title, children }: { title: string; children?: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed bg-muted/40 px-6 py-8 text-center">
      <p className="font-medium">{title}</p>
      {children && <div className="mt-1 text-sm text-muted-foreground">{children}</div>}
    </div>
  );
}

export function ErrorText({ children }: { children: React.ReactNode }) {
  if (!children) return null;
  return <p className="text-sm text-destructive">{children}</p>;
}

/** A label above any input. */
export function Field({ label, children, className }: { label: string; children: React.ReactNode; className?: string }) {
  return (
    <div className={cn("flex flex-col gap-1.5", className)}>
      <Label>{label}</Label>
      {children}
    </div>
  );
}

/** A native <select> styled like the other inputs. */
export function Select({ className, ...props }: React.ComponentProps<"select">) {
  return (
    <select
      className={cn(
        "h-9 w-full rounded-md border border-input bg-card px-3 text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50",
        className,
      )}
      {...props}
    />
  );
}

/** A <textarea> styled like the other inputs. */
export function TextArea({ className, ...props }: React.ComponentProps<"textarea">) {
  return (
    <textarea
      className={cn(
        "min-h-24 w-full rounded-md border border-input bg-card px-3 py-2 text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50",
        className,
      )}
      {...props}
    />
  );
}

/** Table header cell and body cell with the spacing used across the dashboards. */
export function Th({ children, className }: { children?: React.ReactNode; className?: string }) {
  return <th className={cn("px-3 py-2.5 text-left text-xs font-semibold tracking-wide text-muted-foreground uppercase", className)}>{children}</th>;
}

export function Td({ children, className }: { children?: React.ReactNode; className?: string }) {
  return <td className={cn("px-3 py-3 align-middle", className)}>{children}</td>;
}

/** Wraps a table so wide tables scroll sideways on small screens instead of squeezing their columns. */
export function TableWrap({ children }: { children: React.ReactNode }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[40rem] text-sm">{children}</table>
    </div>
  );
}

/** A thin horizontal bar for a 0-100 value, coloured like the score rings. */
export function ScoreBar({ value }: { value: number }) {
  const color = value >= 75 ? "bg-success" : value >= 50 ? "bg-warning" : "bg-destructive";
  return (
    <div className="h-1.5 w-24 overflow-hidden rounded-full bg-secondary">
      <div className={cn("h-full rounded-full", color)} style={{ width: `${Math.max(0, Math.min(100, value))}%` }} />
    </div>
  );
}
