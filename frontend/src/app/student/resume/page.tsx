"use client";

/**
 * Resume analysis page (mockup 2).
 *
 * 1. The student uploads a PDF or Word file. The backend checks it, stores it and extracts the fields.
 * 2. The extracted fields appear in an editable form with confidence badges.
 * 3. "Confirm and calculate scores" saves the corrected data to the profile and shows the
 *    indicative Resume Quality and ATS-style scores with suggestions.
 *
 * Earlier versions stay available in the "Versions" list.
 */

import { FileUp } from "lucide-react";
import { useRef, useState } from "react";

import { PageHeader } from "@/components/app-shell";
import { MobileSection, MobileTabs } from "@/components/mobile-view";
import { ReviewForm } from "@/components/resume/review-form";
import { ScorePanel } from "@/components/resume/score-panel";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api, API_URL, tokenStore, type ResumeDetail, type ResumeSummary, type VerifiedResume, type VerifyResult } from "@/lib/api";
import { useApi } from "@/lib/use-api";
import { cn } from "@/lib/utils";

const STATUS_LABEL: Record<ResumeSummary["parse_status"], string> = {
  pending: "Processing",
  parsed: "Needs review",
  verified: "Verified",
  failed: "Could not read",
};

export default function ResumePage() {
  const versions = useApi<ResumeSummary[]>("/students/me/resumes");
  // Which version is open. null = the newest one.
  const [selectedId, setSelectedId] = useState<number | null>(null);
  // Phones and tablets show one step at a time (upload, review, scores), picked from the tabs.
  const [tab, setTab] = useState<string | null>(null);

  if (versions.loading && !versions.data) return <p className="p-8 text-muted-foreground">Loading…</p>;
  if (versions.error) return <p className="p-8 text-destructive">Could not load your resumes: {versions.error}</p>;

  const list = versions.data ?? [];
  const openId = selectedId ?? list[0]?.resume_id ?? null;
  const activeTab = tab ?? (openId === null ? "upload" : list[0]?.parse_status === "verified" ? "scores" : "review");

  return (
    <>
      <PageHeader
        title="Resume analysis"
        subtitle="Upload your resume as a PDF or Word file. Check what we extracted, then get indicative quality and ATS-style scores with line-by-line feedback."
      />
      <div className="flex flex-col gap-6 p-8">
        {openId !== null && (
          <MobileTabs
            tabs={[
              { key: "upload", label: `Upload and versions (${list.length})` },
              { key: "review", label: "Review details" },
              { key: "scores", label: "Scores and feedback" },
            ]}
            active={activeTab}
            onChange={setTab}
          />
        )}
        <MobileSection id="upload" active={activeTab}>
          <div className="grid gap-6 lg:grid-cols-3">
            <UploadCard
              onUploaded={(resume) => {
                setSelectedId(resume.resume_id);
                setTab("review");
                versions.reload();
              }}
            />
            {list.length > 0 && (
              <Card className="lg:col-span-2">
                <CardHeader>
                  <CardTitle className="text-lg">Versions</CardTitle>
                  <CardDescription>Every upload is kept as a new version.</CardDescription>
                </CardHeader>
                <CardContent>
                  <ul className="divide-y border-t">
                    {list.map((r) => (
                      <li key={r.resume_id}>
                        <button
                          onClick={() => {
                            setSelectedId(r.resume_id);
                            setTab("review");
                          }}
                          className={cn(
                            "flex w-full items-center gap-3 px-2 py-3 text-left text-sm hover:bg-secondary",
                            r.resume_id === openId && "bg-secondary font-semibold",
                          )}
                        >
                          <span className="w-10 text-muted-foreground">v{r.version_no}</span>
                          <span className="min-w-0 flex-1 truncate">{r.original_filename}</span>
                          <span className="hidden text-muted-foreground sm:inline">
                            {new Date(r.uploaded_at).toLocaleDateString()}
                          </span>
                          {r.quality_score !== null && (
                            <span className="text-muted-foreground">
                              Quality {Math.round(Number(r.quality_score))} · ATS {Math.round(Number(r.ats_score))}
                            </span>
                          )}
                          <Badge variant={r.parse_status === "verified" ? "default" : "secondary"}>
                            {STATUS_LABEL[r.parse_status]}
                          </Badge>
                        </button>
                      </li>
                    ))}
                  </ul>
                </CardContent>
              </Card>
            )}
          </div>
        </MobileSection>

        {/* `key` gives each version a fresh view (and form state) when switching. */}
        {openId !== null && (
          <ResumeView
            key={openId}
            resumeId={openId}
            onVerified={versions.reload}
            tab={activeTab}
            onShowScores={() => setTab("scores")}
          />
        )}
      </div>
    </>
  );
}

// --- Upload ------------------------------------------------------------------

function UploadCard({ onUploaded }: { onUploaded: (resume: ResumeDetail) => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function upload(file: File) {
    setUploading(true);
    setError(null);
    const body = new FormData();
    body.append("file", file);
    try {
      onUploaded(await api<ResumeDetail>("/students/me/resumes", { method: "POST", body }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setUploading(false);
      if (input.current) input.current.value = ""; // allow choosing the same file again
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg">Upload a resume</CardTitle>
        <CardDescription>PDF or Word (.docx), up to 5 MB and 4 pages. Scanned images cannot be read.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <input
          ref={input}
          type="file"
          accept="application/pdf,.pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,.docx"
          className="hidden"
          onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])}
        />
        <Button onClick={() => input.current?.click()} disabled={uploading} size="lg">
          <FileUp /> {uploading ? "Uploading and reading…" : "Choose file"}
        </Button>
        {error && <p className="text-sm text-destructive">{error}</p>}
      </CardContent>
    </Card>
  );
}

// --- One version: review form and scores --------------------------------------

function ResumeView({
  resumeId,
  onVerified,
  tab,
  onShowScores,
}: {
  resumeId: number;
  onVerified: () => void;
  /** The step shown on phones and tablets. */
  tab: string;
  onShowScores: () => void;
}) {
  const { data, error, loading, reload } = useApi<ResumeDetail>(`/students/me/resumes/${resumeId}`);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const scores = useRef<HTMLDivElement>(null);

  if (loading && !data) return <p className="text-muted-foreground">Loading resume…</p>;
  if (error || !data) return <p className="text-destructive">Could not load this resume: {error}</p>;
  const parsed = data.parsed_data;

  async function verify(verified: VerifiedResume) {
    setSaving(true);
    setMessage(null);
    try {
      const result = await api<VerifyResult>(`/students/me/resumes/${resumeId}/verify`, {
        method: "PUT",
        body: JSON.stringify(verified),
      });
      const c = result.changes;
      const added = [
        c.skills_added && `${c.skills_added} skills`,
        c.projects_added && `${c.projects_added} projects`,
        c.experiences_added && `${c.experiences_added} internships`,
        c.certifications_added && `${c.certifications_added} certifications`,
        c.achievements_added && `${c.achievements_added} achievements`,
        ...c.filled_in,
      ].filter(Boolean);
      // A newer resume replaces what an older one had put in the profile.
      const removed = [
        c.skills_removed && `${c.skills_removed} skills`,
        c.projects_removed && `${c.projects_removed} projects`,
        c.experiences_removed && `${c.experiences_removed} internships`,
        c.certifications_removed && `${c.certifications_removed} certifications`,
      ].filter(Boolean);
      setMessage({
        ok: true,
        text:
          `Scores calculated: quality ${Math.round(Number(result.resume.analysis?.quality_score))}, ` +
          `ATS-style ${Math.round(Number(result.resume.analysis?.ats_score))}. ` +
          (added.length ? `Added to your profile: ${added.join(", ")}.` : "Your profile already had all of this.") +
          (removed.length ? ` Removed because your earlier resume had them and this one does not: ${removed.join(", ")}.` : ""),
      });
      reload();
      onVerified();
      onShowScores();
      // The scores appear at the top of the page; bring them into view.
      scores.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (err) {
      setMessage({ ok: false, text: `Could not calculate the scores: ${err instanceof Error ? err.message : "unknown error"}` });
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="grid gap-6 xl:grid-cols-5">
      <MobileSection id="review" active={tab}>
        <Card className="xl:col-span-3">
          <CardHeader>
            <CardTitle className="text-lg">Extracted information</CardTitle>
            <CardDescription>
              {data.original_filename} · version {data.version_no} ·{" "}
              <a href="#" onClick={(e) => { e.preventDefault(); openPdf(resumeId); }} className="text-primary hover:underline">
                open the original file
              </a>
              . Check each field before your scores are calculated.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            {message && (
              <p className={message.ok ? "text-sm text-success" : "text-sm text-destructive"}>{message.text}</p>
            )}
            {!parsed || parsed.error ? (
              <p className="text-sm text-destructive">
                {parsed?.error ?? "This resume could not be read."} You can still add your details on the My profile page.
              </p>
            ) : (
              <ReviewForm parsed={parsed} saving={saving} message={message} onSubmit={verify} />
            )}
          </CardContent>
        </Card>
      </MobileSection>
      <MobileSection id="scores" active={tab}>
        <div ref={scores} className="scroll-mt-20 lg:scroll-mt-4 xl:col-span-2">
          <ScorePanel analysis={data.analysis} />
        </div>
      </MobileSection>
    </div>
  );
}

/** The file needs the login token, so fetch it and open it as a temporary browser URL (a .docx downloads). */
async function openPdf(resumeId: number) {
  const response = await fetch(`${API_URL}/students/me/resumes/${resumeId}/file`, {
    headers: { Authorization: `Bearer ${tokenStore.get()}` },
  });
  if (!response.ok) return;
  const url = URL.createObjectURL(await response.blob());
  window.open(url, "_blank");
}
