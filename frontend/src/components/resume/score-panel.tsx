/**
 * The two indicative score cards and the suggestions list (mockup 2, right side).
 */

import { BulletFeedbackCard } from "@/components/resume/bullet-feedback";
import { ScoreRing, scoreColor } from "@/components/score-ring";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { ResumeAnalysis, ScoreCheck } from "@/lib/api";
import { cn } from "@/lib/utils";

export function ScorePanel({ analysis }: { analysis: ResumeAnalysis | null }) {
  if (!analysis) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Your scores</CardTitle>
          <CardDescription>
            Check the extracted information, then press “Confirm and calculate scores” to see your Resume Quality and
            ATS-style scores.
          </CardDescription>
        </CardHeader>
      </Card>
    );
  }

  const suggestions = [...analysis.quality_checks, ...analysis.ats_checks]
    .filter((c) => c.suggestion)
    // The checks that cost the most points come first.
    .sort((a, b) => b.weight * (1 - b.value) - a.weight * (1 - a.value));

  return (
    <div className="flex flex-col gap-6">
      <p className="rounded-lg bg-secondary px-4 py-3 text-xs text-muted-foreground">{analysis.disclaimer}</p>

      <Card>
        <CardHeader className="flex flex-row items-start justify-between gap-4">
          <div>
            <CardTitle className="text-lg">Resume Quality Score</CardTitle>
            <CardDescription>Is the resume complete and well written? (indicative)</CardDescription>
          </div>
          <ScoreRing value={Number(analysis.quality_score)} />
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          {analysis.quality_checks.map((check) => (
            <CheckBar key={check.id} check={check} />
          ))}
        </CardContent>
      </Card>

      {analysis.bullet_feedback?.length > 0 && (
        <BulletFeedbackCard points={analysis.bullet_feedback} summary={analysis.bullet_summary} />
      )}

      <Card>
        <CardHeader className="flex flex-row items-start justify-between gap-4">
          <div>
            <CardTitle className="text-lg">ATS-style Compatibility</CardTitle>
            <CardDescription>Can software read this file reliably? (indicative, not a real ATS)</CardDescription>
          </div>
          <ScoreRing value={Number(analysis.ats_score)} />
        </CardHeader>
        <CardContent>
          <ul className="flex flex-col gap-3">
            {analysis.ats_checks.map((check) => (
              <li key={check.id} className="flex items-start gap-3" title={check.detail}>
                <span
                  className={cn(
                    "mt-0.5 w-12 shrink-0 rounded-full py-0.5 text-center text-xs font-semibold",
                    check.passed ? "bg-success-soft text-success" : "bg-amber-50 text-warning",
                  )}
                >
                  {check.passed ? "Pass" : "Fix"}
                </span>
                <div className="min-w-0">
                  <p className="text-sm font-medium">{check.label}</p>
                  <p className="text-xs text-muted-foreground">{check.detail}</p>
                </div>
              </li>
            ))}
          </ul>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Suggestions to improve</CardTitle>
          <CardDescription>From the checks above, most useful first</CardDescription>
        </CardHeader>
        <CardContent>
          {suggestions.length === 0 ? (
            <p className="text-sm text-muted-foreground">Every check passed. Well done.</p>
          ) : (
            <ol className="flex flex-col gap-3">
              {suggestions.map((check, index) => (
                <li key={check.id} className="flex gap-3 text-sm">
                  <span className="flex size-6 shrink-0 items-center justify-center rounded-full bg-secondary text-xs font-semibold text-primary">
                    {index + 1}
                  </span>
                  {check.suggestion}
                </li>
              ))}
            </ol>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

/** One quality check as a labelled bar: how much of the check is met. */
function CheckBar({ check }: { check: ScoreCheck }) {
  const percent = Math.round(check.value * 100);
  return (
    <div title={check.detail}>
      <div className="flex justify-between text-sm">
        <span className="font-medium">{check.label}</span>
        <span className="text-muted-foreground">{percent}%</span>
      </div>
      <div className="mt-1 h-2 overflow-hidden rounded-full bg-secondary">
        <div className="h-full rounded-full" style={{ width: `${percent}%`, background: scoreColor(percent) }} />
      </div>
      <p className="mt-0.5 text-xs text-muted-foreground">{check.detail}</p>
    </div>
  );
}
