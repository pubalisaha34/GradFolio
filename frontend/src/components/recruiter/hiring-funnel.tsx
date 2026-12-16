"use client";

/**
 * Hiring funnel for one job: how many applicants reached each stage, from applied to
 * offer accepted. One series, so no legend: each bar carries its count, and the step
 * conversion ("67% of previous") sits beside it. Hovering a bar shows the details.
 * A visually hidden table carries the same numbers for screen readers.
 */

import { useState } from "react";

import { useApi } from "@/lib/use-api";
import type { HiringFunnel as Funnel } from "@/lib/dashboard-api";
import { ErrorText } from "@/components/dashboard/bits";

export function HiringFunnel({ jobId }: { jobId: number }) {
  const { data, error, loading } = useApi<Funnel>(`/recruiter/jobs/${jobId}/funnel`);
  const [hover, setHover] = useState<string | null>(null);

  if (loading && !data) return <p className="text-sm text-muted-foreground">Loading…</p>;
  if (error || !data) return <ErrorText>{error}</ErrorText>;

  const top = data.stages[0]?.count ?? 0;
  if (top === 0) {
    return <p className="py-6 text-center text-sm text-muted-foreground">No applications yet, so there is no funnel to show.</p>;
  }

  return (
    <div>
      <div className="flex flex-col gap-2" role="img" aria-label={`Hiring funnel for ${data.job_title}`}>
        {data.stages.map((s) => {
          const width = top ? (100 * s.count) / top : 0;
          const dimmed = hover !== null && hover !== s.key;
          return (
            <div
              key={s.key}
              className="relative grid grid-cols-[7.5rem_minmax(0,1fr)_6.5rem] items-center gap-3 text-sm"
              onMouseEnter={() => setHover(s.key)}
              onMouseLeave={() => setHover(null)}
            >
              <span className="font-medium text-muted-foreground">{s.label}</span>
              <div className="relative h-7">
                <div
                  className="absolute inset-y-0 left-0 rounded-r-[4px] bg-primary transition-opacity"
                  style={{ width: `max(${width}%, ${s.count ? "4px" : "0px"})`, opacity: dimmed ? 0.55 : 1 }}
                />
                <span
                  className="absolute top-1/2 -translate-y-1/2 pl-2 font-semibold"
                  style={{ left: `${width}%` }}
                >
                  {s.count}
                </span>
              </div>
              <span className="text-right text-xs text-muted-foreground">
                {s.conversion === null ? "" : `${s.conversion}% of previous`}
              </span>
              {hover === s.key && (
                <div className="pointer-events-none absolute top-full left-32 z-10 mt-1 w-60 rounded-lg border bg-popover p-3 text-xs shadow-md">
                  <p className="font-semibold">{s.label}</p>
                  <p className="mt-1">
                    {s.count} of {top} applicants ({Math.round((100 * s.count) / top)}%) reached this stage
                  </p>
                  {s.conversion !== null && <p>{s.conversion}% of the previous stage</p>}
                </div>
              )}
            </div>
          );
        })}
      </div>
      <p className="mt-3 text-xs text-muted-foreground">
        Each stage counts everyone who reached at least that far. {data.rejected} not selected so far
        {data.withdrawn ? `; ${data.withdrawn} withdrew and are left out` : ""}.
      </p>
      {/* sr-only on the wrapper, not the table: a table ignores the 1px width and would widen the page on phones. */}
      <div className="sr-only">
        <table>
          <caption>Hiring funnel for {data.job_title}</caption>
          <thead>
            <tr>
              <th>Stage</th>
              <th>Applicants</th>
              <th>Percent of previous stage</th>
            </tr>
          </thead>
          <tbody>
            {data.stages.map((s) => (
              <tr key={s.key}>
                <td>{s.label}</td>
                <td>{s.count}</td>
                <td>{s.conversion ?? "–"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
