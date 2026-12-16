"use client";

/**
 * Interview rounds (FR-R5): create rounds for a job (aptitude, technical, HR...),
 * schedule them, add shortlisted applicants and record each result.
 */

import { Trash2 } from "lucide-react";
import { useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { EmptyState, ErrorText, Field, RoundResultBadge, Select, dateTime } from "@/components/dashboard/bits";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api } from "@/lib/api";
import { jsonInit, type ApplicantList, type RecruiterJob, type RoundOut, type RoundResult } from "@/lib/dashboard-api";
import { useApi } from "@/lib/use-api";

const RESULTS: RoundResult[] = ["scheduled", "passed", "failed", "absent"];

export default function InterviewsPage() {
  const jobs = useApi<RecruiterJob[]>("/recruiter/jobs");
  const rounds = useApi<RoundOut[]>("/recruiter/rounds");

  const byJob = new Map<number, RoundOut[]>();
  for (const r of rounds.data ?? []) byJob.set(r.job_id, [...(byJob.get(r.job_id) ?? []), r]);

  return (
    <>
      <PageHeader title="Interviews" subtitle="Rounds for each job, and every shortlisted candidate's result." />
      <div className="flex flex-col gap-6 p-8">
        <ErrorText>{jobs.error || rounds.error}</ErrorText>
        {jobs.data && <NewRoundForm jobs={jobs.data} onCreated={rounds.reload} />}
        {rounds.loading && <p className="text-muted-foreground">Loading…</p>}
        {rounds.data && rounds.data.length === 0 && (
          <EmptyState title="No interview rounds yet">Add the first round above, then add shortlisted applicants to it.</EmptyState>
        )}
        {[...byJob.entries()].map(([jobId, jobRounds]) => (
          <JobRounds key={jobId} jobId={jobId} rounds={jobRounds} onChanged={rounds.reload} />
        ))}
      </div>
    </>
  );
}

function NewRoundForm({ jobs, onCreated }: { jobs: RecruiterJob[]; onCreated: () => void }) {
  const [jobId, setJobId] = useState(jobs[0]?.job_id ?? 0);
  const [name, setName] = useState("");
  const [when, setWhen] = useState("");
  const [error, setError] = useState<string | null>(null);

  if (!jobs.length) return null;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      // datetime-local has no time zone; new Date() reads it as the viewer's local time.
      const scheduled_at = when ? new Date(when).toISOString() : null;
      await api(`/recruiter/jobs/${jobId}/rounds`, jsonInit("POST", { name, scheduled_at }));
      setName("");
      setWhen("");
      onCreated();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add the round");
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">Add a round</CardTitle>
        <CardDescription>Rounds are numbered in the order you add them.</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="grid items-end gap-4 md:grid-cols-[1fr_1fr_220px_auto]">
          <Field label="Job">
            <Select value={jobId} onChange={(e) => setJobId(Number(e.target.value))}>
              {jobs.map((j) => (
                <option key={j.job_id} value={j.job_id}>
                  {j.title}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Round name">
            <Input required value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Technical interview" />
          </Field>
          <Field label="Date and time (optional)">
            <Input type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} />
          </Field>
          <Button type="submit">Add round</Button>
        </form>
        <ErrorText>{error}</ErrorText>
      </CardContent>
    </Card>
  );
}

function JobRounds({ jobId, rounds, onChanged }: { jobId: number; rounds: RoundOut[]; onChanged: () => void }) {
  // Applicants of this job who can take part in rounds (shortlisted or further).
  const applicants = useApi<ApplicantList>(`/recruiter/jobs/${jobId}/applicants`);
  const eligible = (applicants.data?.applicants ?? []).filter((a) =>
    ["shortlisted", "interviewing", "selected"].includes(a.status),
  );
  const [error, setError] = useState<string | null>(null);

  async function call(path: string, init: RequestInit) {
    setError(null);
    try {
      await api(path, init);
      onChanged();
      applicants.reload();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">{rounds[0].job_title}</CardTitle>
        <CardDescription>{eligible.length} shortlisted applicants can be added to rounds.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <ErrorText>{error}</ErrorText>
        {rounds.map((round) => {
          const notYetIn = eligible.filter((a) => !round.candidates.some((c) => c.application_id === a.application_id));
          return (
            <div key={round.round_id} className="rounded-lg border p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="font-semibold">
                    Round {round.round_no}: {round.name}
                  </p>
                  <p className="text-sm text-muted-foreground">{dateTime(round.scheduled_at)}</p>
                </div>
                <div className="flex items-center gap-2">
                  {notYetIn.length > 0 && (
                    <Select
                      className="w-56"
                      value=""
                      aria-label="Add a candidate"
                      onChange={(e) =>
                        e.target.value &&
                        call(`/recruiter/rounds/${round.round_id}/candidates`, jsonInit("PUT", { application_id: Number(e.target.value) }))
                      }
                    >
                      <option value="">Add a candidate…</option>
                      {notYetIn.map((a) => (
                        <option key={a.application_id} value={a.application_id}>
                          {a.full_name}
                        </option>
                      ))}
                    </Select>
                  )}
                  <Button
                    variant="ghost"
                    size="icon-sm"
                    aria-label="Delete round"
                    title="Delete round"
                    onClick={() => confirm(`Delete "${round.name}" and its results?`) && call(`/recruiter/rounds/${round.round_id}`, { method: "DELETE" })}
                  >
                    <Trash2 className="size-4" />
                  </Button>
                </div>
              </div>
              {round.candidates.length === 0 ? (
                <p className="mt-3 text-sm text-muted-foreground">No candidates in this round yet.</p>
              ) : (
                <ul className="mt-3 divide-y">
                  {round.candidates.map((c) => (
                    <li key={c.application_id} className="flex flex-wrap items-center gap-3 py-2 text-sm">
                      <span className="min-w-32 flex-1 font-medium">
                        {c.full_name} <span className="text-muted-foreground">{c.department_code}</span>
                      </span>
                      <RoundResultBadge result={c.result} />
                      <Select
                        className="w-36"
                        value={c.result}
                        aria-label={`Result for ${c.full_name}`}
                        onChange={(e) =>
                          call(
                            `/recruiter/rounds/${round.round_id}/candidates`,
                            jsonInit("PUT", { application_id: c.application_id, result: e.target.value }),
                          )
                        }
                      >
                        {RESULTS.map((r) => (
                          <option key={r} value={r}>
                            {r[0].toUpperCase() + r.slice(1)}
                          </option>
                        ))}
                      </Select>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          );
        })}
      </CardContent>
    </Card>
  );
}
