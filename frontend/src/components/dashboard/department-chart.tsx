"use client";

/**
 * "Placed so far, by department": one bar per department showing the share of its
 * students with an offer (mockup 4). A single series, so no legend; each bar carries
 * its value as a label, and hovering a bar shows the counts behind it.
 * The Reports page has the same figures as a table.
 */

import { useState } from "react";

import type { DepartmentReportRow } from "@/lib/dashboard-api";

const TICKS = [100, 75, 50, 25, 0];

export function DepartmentChart({ rows }: { rows: DepartmentReportRow[] }) {
  const [hover, setHover] = useState<string | null>(null);
  const shown = rows.filter((r) => r.students > 0);

  if (!shown.length) {
    return <p className="py-10 text-center text-sm text-muted-foreground">No students registered yet.</p>;
  }

  return (
    <div className="flex h-80 gap-3 pt-6" role="img" aria-label="Share of students placed in each department">
      {/* y axis */}
      <div className="flex flex-col justify-between pb-7 text-right text-xs text-muted-foreground">
        {TICKS.map((t) => (
          <span key={t} className="leading-none">
            {t}%
          </span>
        ))}
      </div>
      <div className="relative flex-1">
        {/* recessive grid lines */}
        <div className="absolute inset-x-0 top-0 bottom-7 flex flex-col justify-between">
          {TICKS.map((t) => (
            <div key={t} className="border-t border-border/70" />
          ))}
        </div>
        <div className="absolute inset-0 flex items-end justify-around gap-2">
          {shown.map((r) => (
            <div
              key={r.department_code}
              className="relative flex h-full w-full max-w-16 flex-col items-center justify-end"
              onMouseEnter={() => setHover(r.department_code)}
              onMouseLeave={() => setHover(null)}
            >
              {/* plot area: same height as the grid (it stops 28px above the bottom, where the labels sit) */}
              <div className="relative w-full flex-1">
                <div
                  className="absolute inset-x-0 bottom-0 rounded-t-[4px] bg-primary transition-opacity"
                  style={{ height: `${r.placed_percent}%`, opacity: hover && hover !== r.department_code ? 0.55 : 1 }}
                />
                <span
                  className="absolute inset-x-0 text-center text-sm font-semibold"
                  style={{ bottom: `calc(${r.placed_percent}% + 4px)` }}
                >
                  {r.placed_percent}%
                </span>
              </div>
              <span className="flex h-7 items-end text-sm font-medium text-muted-foreground">{r.department_code}</span>
              {hover === r.department_code && (
                <div className="pointer-events-none absolute bottom-full z-10 mb-1 w-48 rounded-lg border bg-popover p-3 text-xs shadow-md">
                  <p className="font-semibold">{r.department_name}</p>
                  <p className="mt-1">
                    {r.placed} of {r.students} students placed ({r.placed_percent}%)
                  </p>
                  {r.highest_ctc_lpa && <p>Highest CTC {Number(r.highest_ctc_lpa)} LPA</p>}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
