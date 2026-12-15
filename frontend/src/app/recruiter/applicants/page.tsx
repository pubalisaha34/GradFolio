"use client";

/**
 * Ranked applicants for one job (mockup 3, FR-R3 and FR-R4).
 *
 * - Left: eligible applicants ranked by Job Match Score, with rank and percentile.
 *   Applicants without a score yet come next, then ineligible ones (never ranked).
 * - Right: "why this score" for the selected applicant, plus the decisions:
 *   shortlist, reject, make an offer. The recruiter decides; scores only support.
 * - Tick 2 to 4 applicants to compare them side by side.
 */

import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import { PageHeader } from "@/components/app-shell";
import {
  ApplicationStatusBadge,
  EmptyState,
  ErrorText,
  Field,
  Pill,
  RoundResultBadge,
  ScoreBar,
  Select,
  TableWrap,
  Td,
  Th,
  num,
  ordinal,
} from "@/components/dashboard/bits";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api, type ApplicationStatus } from "@/lib/api";
import { jsonInit, type ApplicantDetail, type ApplicantList, type ApplicantRow, type RecruiterJob } from "@/lib/dashboard-api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

export default function ApplicantsPage() {
  // useSearchParams needs a Suspense boundary when the page is pre-rendered.
  return (
    <Suspense fallback={<p className="p-8 text-muted-foreground">Loading…</p>}>
      <Applicants />
    </Suspense>
  );
}

function Applicants() {
  const params = useSearchParams();
  const jobs = useApi<RecruiterJob[]>("/recruiter/jobs");
  const [chosenJob, setChosenJob] = useState<number | null>(null);
  // The job from the link (?job=3), else the one picked, else the first with applicants.
  const jobId =
    chosenJob ??
    (Number(params.get("job")) || jobs.data?.find((j) => j.applicants > 0)?.job_id || jobs.data?.[0]?.job_id || null);

  if (jobs.loading) return <p className="p-8 text-muted-foreground">Loading…</p>;
  if (jobs.error) return <p className="p-8 text-destructive">{jobs.error}</p>;
  if (!jobs.data?.length || jobId === null) {
    return (
      <>
        <PageHeader title="Applicants" />
        <div className="p-8">
          <EmptyState title="No jobs yet">Once your company has a job, its applicants appear here.</EmptyState>
        </div>
      </>
    );
  }

  return <JobApplicants key={jobId} jobId={jobId} jobs={jobs.data} onPickJob={setChosenJob} />;
}

function JobApplicants({ jobId, jobs, onPickJob }: { jobId: number; jobs: RecruiterJob[]; onPickJob: (id: number) => void }) {
  const list = useApi<ApplicantList>(`/recruiter/jobs/${jobId}/applicants`);
  const [selected, setSelected] = useState<number | null>(null);
  const [compareIds, setCompareIds] = useState<number[]>([]);
  const [showCompare, setShowCompare] = useState(false);

  const data = list.data;
  const selectedId = selected ?? data?.applicants[0]?.application_id ?? null;

  function toggleCompare(id: number) {
    setShowCompare(false);
    setCompareIds((ids) => (ids.includes(id) ? ids.filter((x) => x !== id) : ids.length >= 4 ? ids : [...ids, id]));
  }

  const subtitle = data
    ? `${data.company_name} · ${data.total} applicants · eligibility: ${data.eligibility}`
    : "Loading…";

  return (
    <>
      <PageHeader
        title={data?.job_title ?? "Applicants"}
        subtitle={subtitle}
        actions={
          <Select className="w-72" value={jobId} onChange={(e) => onPickJob(Number(e.target.value))} aria-label="Job">
            {jobs.map((j) => (
              <option key={j.job_id} value={j.job_id}>
                {j.title} ({j.applicants})
              </option>
            ))}
          </Select>
        }
      />
      <div className="flex flex-col gap-6 p-8">
        <ErrorText>{list.error}</ErrorText>
        {data && (
          <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_400px]">
            <Card>
              <CardHeader className="flex flex-row items-start justify-between gap-4">
                <div>
                  <CardTitle className="text-lg">Eligible applicants, ranked</CardTitle>
                  <CardDescription>
                    {data.eligible} eligible · {data.ineligible} ineligible (reasons recorded, not ranked)
                  </CardDescription>
                </div>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={compareIds.length < 2}
                  onClick={() => setShowCompare(true)}
                  title="Tick 2 to 4 applicants to compare them"
                >
                  Compare ({compareIds.length})
                </Button>
              </CardHeader>
              <CardContent>
                {data.total === 0 ? (
                  <EmptyState title="No applications yet">Students who apply to this job will appear here.</EmptyState>
                ) : (
                  <>
                    {data.scored === 0 && data.eligible > 0 && (
                      <div className="mb-4 rounded-lg bg-amber-50 px-4 py-3 text-sm text-warning">
                        Match scores appear here once the matching engine has scored these applicants. Until then,
                        eligible applicants are listed by name without a rank.
                      </div>
                    )}
                    <ApplicantTable
                      rows={data.applicants}
                      selectedId={selectedId}
                      compareIds={compareIds}
                      onSelect={setSelected}
                      onToggleCompare={toggleCompare}
                    />
                  </>
                )}
              </CardContent>
            </Card>

            {selectedId !== null && <WhyPanel key={selectedId} applicationId={selectedId} onChanged={list.reload} />}
          </div>
        )}

        {showCompare && compareIds.length >= 2 && (
          <ComparePanel jobId={jobId} ids={compareIds} onClose={() => setShowCompare(false)} />
        )}
      </div>
    </>
  );
}

function ApplicantTable({
  rows,
  selectedId,
  compareIds,
  onSelect,
  onToggleCompare,
}: {
  rows: ApplicantRow[];
  selectedId: number | null;
  compareIds: number[];
  onSelect: (id: number) => void;
  onToggleCompare: (id: number) => void;
}) {
  return (
    <TableWrap>
      <thead className="bg-muted/60">
        <tr>
          <Th className="w-8">
            <span className="sr-only">Compare</span>
          </Th>
          <Th>Rank</Th>
          <Th>Candidate</Th>
          <Th>Match</Th>
          <Th>Percentile</Th>
          <Th>Skills</Th>
          <Th>Status</Th>
        </tr>
      </thead>
      <tbody className="divide-y">
        {rows.map((row) => (
          <tr
            key={row.application_id}
            onClick={() => onSelect(row.application_id)}
            className={cn(
              "cursor-pointer hover:bg-muted/40",
              row.application_id === selectedId && "bg-primary/5 outline outline-1 -outline-offset-1 outline-primary/30",
              !row.is_eligible && "text-muted-foreground",
            )}
          >
            <Td>
              <input
                type="checkbox"
                aria-label={`Compare ${row.full_name}`}
                checked={compareIds.includes(row.application_id)}
                onClick={(e) => e.stopPropagation()}
                onChange={() => onToggleCompare(row.application_id)}
                disabled={!row.is_eligible}
              />
            </Td>
            <Td className="text-base font-semibold">{row.rank ?? "–"}</Td>
            <Td>
              <p className="font-semibold whitespace-nowrap text-foreground">{row.full_name}</p>
              <p className="text-muted-foreground">
                {[row.department_code, row.graduation_year].filter(Boolean).join(" · ") || "–"}
              </p>
            </Td>
            <Td>
              {row.match_score !== null ? (
                <div className="flex flex-col gap-1">
                  <span className="text-lg font-bold">{num(row.match_score)}</span>
                  <ScoreBar value={Number(row.match_score)} />
                </div>
              ) : row.is_eligible ? (
                <span className="text-muted-foreground">Not scored yet</span>
              ) : (
                <Pill tone="red">Not eligible</Pill>
              )}
            </Td>
            <Td className="font-semibold">{row.percentile !== null ? ordinal(row.percentile) : "–"}</Td>
            <Td className={row.is_eligible ? "whitespace-nowrap" : undefined}>
              {!row.is_eligible
                ? row.ineligibility_reasons.join("; ")
                : row.required_skills_total > 0 && row.match_score !== null
                  ? `${row.required_skills_matched} of ${row.required_skills_total} required`
                  : "–"}
            </Td>
            <Td>
              <ApplicationStatusBadge status={row.status} />
            </Td>
          </tr>
        ))}
      </tbody>
    </TableWrap>
  );
}

/** "Why this score" plus the decisions for one applicant. */
function WhyPanel({ applicationId, onChanged }: { applicationId: number; onChanged: () => void }) {
  const { data: a, error, loading, reload } = useApi<ApplicantDetail>(`/recruiter/applications/${applicationId}`);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [offerOpen, setOfferOpen] = useState(false);

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setActionError(null);
    try {
      await action();
      reload();
      onChanged();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  }

  const setStatus = (status: ApplicationStatus) =>
    run(() => api(`/recruiter/applications/${applicationId}/status`, jsonInit("PUT", { status })));

  if (loading && !a) return <Card className="p-6 text-muted-foreground">Loading…</Card>;
  if (error || !a) return <Card className="p-6 text-destructive">{error}</Card>;

  const first = a.full_name.split(" ")[0];
  const closed = a.status === "rejected" || a.status === "withdrawn";

  return (
    <Card className="self-start">
      <CardHeader>
        <CardTitle className="text-lg">
          {a.match_score !== null ? `Why ${first} scores ${num(a.match_score)}` : a.full_name}
        </CardTitle>
        <CardDescription>
          {a.email} · {a.department_code ?? "No department"} · CGPA {num(a.cgpa)} · {a.active_backlogs} active backlogs
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-5">
        {!a.is_eligible && (
          <div className="rounded-lg bg-danger-soft px-4 py-3 text-sm text-destructive">
            Not eligible: {a.ineligibility_reasons.join("; ")}. Ineligible applicants are never ranked.
          </div>
        )}

        {a.match_score !== null && (
          <div className="flex items-end justify-between">
            <div>
              <p className="text-sm text-muted-foreground">Job Match Score</p>
              <p className="text-3xl font-bold">{num(a.match_score)}</p>
            </div>
            <div className="text-right text-sm">
              <p>
                Rank <span className="font-semibold">{a.rank}</span>
              </p>
              <p>
                <span className="font-semibold">{a.percentile !== null && ordinal(a.percentile)}</span> percentile
              </p>
            </div>
          </div>
        )}
        {a.is_eligible && a.match_score === null && (
          <p className="text-sm text-muted-foreground">No match score yet. It appears once the matching engine has run.</p>
        )}

        {a.score_parts.length > 0 && (
          <div className="flex flex-col gap-3">
            {a.score_parts.map((p) => (
              <div key={p.label}>
                <div className="flex justify-between text-sm">
                  <span className="font-medium">
                    {p.label}
                    {p.weight !== null && <span className="font-normal text-muted-foreground"> · weight {p.weight}</span>}
                  </span>
                  <span className="font-semibold">{Math.round(p.score)}</span>
                </div>
                <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-secondary">
                  <div className="h-full rounded-full bg-primary" style={{ width: `${Math.min(100, p.score)}%` }} />
                </div>
              </div>
            ))}
            <p className="text-xs text-muted-foreground">Weights are set by the administrator.</p>
          </div>
        )}

        <SkillGroup label="Matched" skills={a.matched_skills} tone="green" />
        <SkillGroup label="Partial match" skills={a.partial_skills} tone="amber" />
        <SkillGroup label="Missing" skills={a.missing_skills} tone="red" />
        {a.match_score === null && <SkillGroup label="Skills on profile" skills={a.skills} tone="neutral" />}

        <div className="grid grid-cols-2 gap-3 text-sm">
          <div className="rounded-lg bg-muted/60 p-3">
            <p className="text-muted-foreground">Resume quality</p>
            <p className="text-lg font-semibold">{num(a.resume_quality_score)}</p>
          </div>
          <div className="rounded-lg bg-muted/60 p-3">
            <p className="text-muted-foreground">ATS-style score</p>
            <p className="text-lg font-semibold">{num(a.ats_score)}</p>
          </div>
        </div>

        {(a.projects.length > 0 || a.experiences.length > 0) && (
          <div className="text-sm">
            {a.projects.length > 0 && <p><span className="font-medium">Projects:</span> {a.projects.join(", ")}</p>}
            {a.experiences.length > 0 && <p className="mt-1"><span className="font-medium">Experience:</span> {a.experiences.join("; ")}</p>}
          </div>
        )}

        {a.rounds.length > 0 && (
          <div className="flex flex-col gap-2">
            <p className="text-sm font-medium">Interview rounds</p>
            {a.rounds.map((r) => (
              <div key={r.round_id} className="flex items-center justify-between text-sm">
                <span>
                  {r.round_no}. {r.name}
                </span>
                <RoundResultBadge result={r.result} />
              </div>
            ))}
          </div>
        )}

        <div className="rounded-lg bg-muted/60 px-4 py-3 text-sm">
          <p className="font-semibold">Decision support only.</p>
          <p className="text-muted-foreground">You choose whom to shortlist. Current status: <ApplicationStatusBadge status={a.status} /></p>
        </div>

        <ErrorText>{actionError}</ErrorText>

        {a.is_eligible && !closed && !a.has_offer && (
          <div className="flex flex-wrap gap-2">
            {a.status === "applied" && (
              <Button disabled={busy} onClick={() => setStatus("shortlisted")}>
                Shortlist
              </Button>
            )}
            {(a.status === "shortlisted" || a.status === "interviewing") && (
              <Button disabled={busy} onClick={() => setOfferOpen((o) => !o)}>
                Make offer
              </Button>
            )}
            {a.status === "shortlisted" && (
              <Button variant="outline" disabled={busy} onClick={() => setStatus("applied")}>
                Undo shortlist
              </Button>
            )}
            <Button variant="outline" disabled={busy} onClick={() => setStatus("rejected")}>
              Reject
            </Button>
          </div>
        )}
        {a.status === "rejected" && (
          <Button variant="outline" disabled={busy} onClick={() => setStatus("applied")}>
            Reconsider
          </Button>
        )}
        {!a.is_eligible && a.status !== "rejected" && (
          <Button variant="outline" disabled={busy} onClick={() => setStatus("rejected")}>
            Mark as not selected
          </Button>
        )}
        {a.has_offer && <p className="text-sm text-success">An offer has been recorded. See the Offers page.</p>}

        {offerOpen && (
          <OfferForm
            busy={busy}
            onSubmit={(body) =>
              run(async () => {
                await api(`/recruiter/applications/${applicationId}/offer`, jsonInit("POST", body));
                setOfferOpen(false);
              })
            }
          />
        )}
      </CardContent>
    </Card>
  );
}

function OfferForm({ busy, onSubmit }: { busy: boolean; onSubmit: (body: { ctc_lpa: string | null; joining_date: string | null }) => void }) {
  const [ctc, setCtc] = useState("");
  const [joining, setJoining] = useState("");
  return (
    <form
      className="grid grid-cols-2 gap-3 rounded-lg border p-4"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit({ ctc_lpa: ctc || null, joining_date: joining || null });
      }}
    >
      <Field label="CTC (lakh per annum)">
        <Input type="number" step="0.01" min="0" value={ctc} onChange={(e) => setCtc(e.target.value)} />
      </Field>
      <Field label="Joining date">
        <Input type="date" value={joining} onChange={(e) => setJoining(e.target.value)} />
      </Field>
      <Button type="submit" disabled={busy} className="col-span-2">
        Record selection and offer
      </Button>
    </form>
  );
}

function SkillGroup({ label, skills, tone }: { label: string; skills: string[]; tone: "green" | "amber" | "red" | "neutral" }) {
  if (!skills.length) return null;
  return (
    <div>
      <p className="mb-2 text-sm font-medium text-muted-foreground">{label}</p>
      <div className="flex flex-wrap gap-2">
        {skills.map((s) => (
          <Pill key={s} tone={tone} className="text-sm">
            {s}
          </Pill>
        ))}
      </div>
    </div>
  );
}

/** Side-by-side comparison of 2 to 4 applicants. */
function ComparePanel({ jobId, ids, onClose }: { jobId: number; ids: number[]; onClose: () => void }) {
  const query = ids.map((id) => `ids=${id}`).join("&");
  const { data, error, loading } = useApi<ApplicantDetail[]>(`/recruiter/jobs/${jobId}/compare?${query}`);

  // Close with the Escape key.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const rows: [string, (a: ApplicantDetail) => React.ReactNode][] = [
    ["Department · batch", (a) => [a.department_code, a.graduation_year].filter(Boolean).join(" · ") || "–"],
    ["Match score", (a) => <span className="text-lg font-bold">{num(a.match_score)}</span>],
    ["Rank · percentile", (a) => (a.rank ? `${a.rank} · ${ordinal(a.percentile ?? 0)}` : "–")],
    ["CGPA", (a) => num(a.cgpa)],
    ["Active backlogs", (a) => a.active_backlogs],
    ["Required skills met", (a) => (a.required_skills_total ? `${a.required_skills_matched} of ${a.required_skills_total}` : "–")],
    ["Missing skills", (a) => a.missing_skills.join(", ") || "None"],
    ["Resume quality", (a) => num(a.resume_quality_score)],
    ["Projects", (a) => a.projects.length],
    ["Experience", (a) => a.experiences.join("; ") || "–"],
    ["Certifications", (a) => a.certifications.length],
    ["Status", (a) => <ApplicationStatusBadge status={a.status} />],
  ];

  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between">
        <CardTitle className="text-lg">Compare applicants</CardTitle>
        <Button variant="ghost" size="sm" onClick={onClose}>
          Close
        </Button>
      </CardHeader>
      <CardContent>
        {loading && <p className="text-muted-foreground">Loading…</p>}
        <ErrorText>{error}</ErrorText>
        {data && (
          <TableWrap>
            <thead className="bg-muted/60">
              <tr>
                <Th />
                {data.map((a) => (
                  <Th key={a.application_id} className="text-sm text-foreground normal-case">
                    {a.full_name}
                  </Th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y">
              {rows.map(([label, render]) => (
                <tr key={label}>
                  <Td className="font-medium text-muted-foreground">{label}</Td>
                  {data.map((a) => (
                    <Td key={a.application_id}>{render(a)}</Td>
                  ))}
                </tr>
              ))}
            </tbody>
          </TableWrap>
        )}
      </CardContent>
    </Card>
  );
}
