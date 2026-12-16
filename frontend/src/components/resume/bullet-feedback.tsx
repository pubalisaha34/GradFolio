"use client";

/**
 * Line-by-line feedback: every bullet point of the resume with its own score, what is good
 * about it and exactly what to fix (backend/app/resume/bullets.py).
 */

import { useState } from "react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { BulletFeedback, BulletSummary } from "@/lib/api";
import { cn } from "@/lib/utils";

const VERDICT_STYLE: Record<BulletFeedback["verdict"], string> = {
  strong: "bg-success-soft text-success",
  good: "bg-secondary text-primary",
  weak: "bg-amber-50 text-warning",
};

const VERDICT_LABEL: Record<BulletFeedback["verdict"], string> = {
  strong: "Strong",
  good: "Good",
  weak: "Fix",
};

export function BulletFeedbackCard({ points, summary }: { points: BulletFeedback[]; summary: BulletSummary }) {
  const [onlyToFix, setOnlyToFix] = useState(true);
  if (!points.length) return null;

  const toFix = points.filter((p) => p.issues.length > 0);
  // Weakest first, so the student starts with the points that gain the most.
  const shown = (onlyToFix ? toFix : points).slice().sort((a, b) => a.score - b.score);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">Line-by-line feedback</CardTitle>
        <CardDescription>
          {summary.total} bullet points checked: {summary.strong} strong, {summary.good} good, {summary.weak} to fix
          (average {Math.round(summary.average)}/100).
          {summary.repeated_verbs.length > 0 && <> Used too often: {summary.repeated_verbs.join(", ")}.</>}
        </CardDescription>
        <div className="flex gap-2 pt-1 text-xs">
          <button
            type="button"
            onClick={() => setOnlyToFix(true)}
            className={cn("rounded-full px-3 py-1", onlyToFix ? "bg-primary text-primary-foreground" : "bg-secondary")}
          >
            Needs work ({toFix.length})
          </button>
          <button
            type="button"
            onClick={() => setOnlyToFix(false)}
            className={cn("rounded-full px-3 py-1", !onlyToFix ? "bg-primary text-primary-foreground" : "bg-secondary")}
          >
            All points ({points.length})
          </button>
        </div>
      </CardHeader>
      <CardContent>
        {shown.length === 0 ? (
          <p className="text-sm text-muted-foreground">Every point already has a strong verb, a number and a result.</p>
        ) : (
          <ul className="flex flex-col gap-4">
            {shown.map((point, index) => (
              <li key={`${point.where}-${index}`} className="border-l-2 border-border pl-3">
                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                  <span className={cn("rounded-full px-2 py-0.5 font-semibold", VERDICT_STYLE[point.verdict])}>
                    {VERDICT_LABEL[point.verdict]} · {point.score}
                  </span>
                  <span className="truncate">{point.where}</span>
                </div>
                <p className="mt-1 text-sm">{point.text}</p>
                {point.issues.length > 0 && (
                  <ul className="mt-1 list-disc pl-5 text-xs text-warning">
                    {point.issues.map((issue) => (
                      <li key={issue.id}>{issue.message}</li>
                    ))}
                  </ul>
                )}
                {point.strengths.length > 0 && (
                  <p className="mt-1 text-xs text-success">✓ {point.strengths.join(" · ")}</p>
                )}
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
