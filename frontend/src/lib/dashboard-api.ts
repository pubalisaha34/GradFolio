/**
 * Types and helpers for the recruiter, placement cell and admin screens.
 *
 * The types mirror backend/app/schemas/recruiter.py, placement.py and admin.py.
 * Keep them in sync when the API changes. Decimals arrive as strings ("8.40").
 */

import { API_URL, ApiError, tokenStore, type ApplicationStatus, type Department } from "@/lib/api";

export type JobStatus = "draft" | "pending_approval" | "open" | "closed";
export type OfferStatus = "extended" | "accepted" | "declined";
export type RoundResult = "scheduled" | "passed" | "failed" | "absent";
export type DriveStatus = "draft" | "active" | "closed";

// --- Recruiter -----------------------------------------------------------------

export interface CompanyProfile {
  company_id: number;
  name: string;
  industry: string | null;
  website: string | null;
  description: string | null;
  location: string | null;
}

export interface RecruiterJob {
  job_id: number;
  title: string;
  status: JobStatus;
  drive_title: string | null;
  eligibility: string;
  applicants: number;
  shortlisted: number;
  offers: number;
}

export interface RecruiterOverview {
  company_name: string;
  open_jobs: number;
  applicants: number;
  shortlisted: number;
  upcoming_rounds: number;
  offers_extended: number;
  offers_accepted: number;
  jobs: RecruiterJob[];
}

export interface ApplicantRow {
  application_id: number;
  student_id: number;
  full_name: string;
  department_code: string | null;
  graduation_year: number | null;
  cgpa: string | null;
  status: ApplicationStatus;
  applied_at: string;
  is_eligible: boolean;
  ineligibility_reasons: string[];
  match_score: string | null;
  rank: number | null;
  percentile: number | null;
  matched_skills: string[];
  missing_skills: string[];
  required_skills_matched: number;
  required_skills_total: number;
  has_offer: boolean;
  /** Skills on the student's profile (used by the skills filter). */
  skills: string[];
}

export interface ApplicantList {
  job_id: number;
  job_title: string;
  company_name: string;
  eligibility: string;
  total: number;
  eligible: number;
  ineligible: number;
  scored: number;
  /** Applicants left after the skills filter and name search. Ranks always come from the whole pool. */
  shown: number;
  skill_counts: { skill: string; count: number }[];
  applicants: ApplicantRow[];
}

/** Readiness for the domain the job belongs to (inferred from the job's skills). */
export interface Readiness {
  slug: string;
  name: string;
  score: number;
  level: string;
}

/** Plain-language reasons behind a match score. */
export interface WhyMatches {
  summary: string;
  strengths: string[];
  concerns: string[];
}

export interface FunnelStage {
  key: string;
  label: string;
  /** Applicants who reached at least this stage. */
  count: number;
  /** Percent of the previous stage; null for the first. */
  conversion: number | null;
}

export interface HiringFunnel {
  job_id: number;
  job_title: string;
  stages: FunnelStage[];
  withdrawn: number;
  rejected: number;
}

export interface RoundResultOut {
  round_id: number;
  round_no: number;
  name: string;
  result: RoundResult;
}

export interface ApplicantDetail extends ApplicantRow {
  email: string;
  active_backlogs: number;
  partial_skills: string[];
  /** The parts of the match score from the matching engine, e.g. Skills 80 (weight 30). */
  score_parts: { label: string; score: number; weight: number | null }[];
  resume_quality_score: string | null;
  ats_score: string | null;
  projects: string[];
  /** Projects the matching engine found relevant to this job, best first. */
  relevant_projects: string[];
  readiness: Readiness | null;
  why: WhyMatches;
  experiences: string[];
  certifications: string[];
  rounds: RoundResultOut[];
}

export interface RoundOut {
  round_id: number;
  job_id: number;
  job_title: string;
  round_no: number;
  name: string;
  scheduled_at: string | null;
  candidates: { application_id: number; full_name: string; department_code: string | null; result: RoundResult }[];
}

export interface OfferOut {
  offer_id: number;
  application_id: number;
  student_name: string;
  department_code: string | null;
  job_title: string;
  company_name: string;
  ctc_lpa: string | null;
  joining_date: string | null;
  status: OfferStatus;
  created_at: string;
}

// --- Placement cell ------------------------------------------------------------

export interface StudentRecord {
  student_id: number;
  full_name: string;
  email: string;
  department_code: string | null;
  roll_number: string | null;
  cgpa: string | null;
  graduation_year: number | null;
  active_backlogs: number;
  records_verified: boolean;
  applications: number;
  offers: number;
  placed: boolean;
  best_ctc_lpa: string | null;
}

export interface StudentRecordDetail extends StudentRecord {
  department: Department | null;
  skills: string[];
  resume_quality_score: string | null;
  ats_score: string | null;
  application_list: {
    application_id: number;
    job_title: string;
    company_name: string;
    status: ApplicationStatus;
    applied_at: string;
    offer_status: OfferStatus | null;
    ctc_lpa: string | null;
  }[];
}

export interface CompanyRow extends CompanyProfile {
  recruiters: { user_id: number; full_name: string; email: string; designation: string | null; is_active: boolean }[];
  jobs: number;
  drives: number;
  offers: number;
}

export interface DriveOut {
  drive_id: number;
  company_id: number;
  company_name: string;
  title: string;
  academic_year: string;
  status: DriveStatus;
  drive_date: string | null;
  venue: string | null;
  notes: string | null;
  min_cgpa: string | null;
  max_active_backlogs: number | null;
  eligible_grad_year: number | null;
  departments: Department[];
  eligibility: string;
  eligible_students: number;
  applied: number;
  shortlisted: number;
  offers: number;
  stage: string;
  jobs: { job_id: number; title: string; status: JobStatus; applicants: number }[];
}

export interface AttachableJob {
  job_id: number;
  title: string;
  company_name: string;
  status: JobStatus;
  drive_id: number | null;
}

export interface ApplicationMonitorRow {
  application_id: number;
  student_id: number;
  student_name: string;
  department_code: string | null;
  job_id: number;
  job_title: string;
  company_name: string;
  drive_title: string | null;
  status: ApplicationStatus;
  applied_at: string;
  match_score: string | null;
  rounds_passed: number;
  offer_status: OfferStatus | null;
}

export interface PlacementOfferRow {
  offer_id: number;
  student_name: string;
  department_code: string | null;
  company_name: string;
  job_title: string;
  ctc_lpa: string | null;
  joining_date: string | null;
  status: OfferStatus;
  created_at: string;
}

export interface DepartmentReportRow {
  department_code: string;
  department_name: string;
  students: number;
  placed: number;
  placed_percent: number;
  offers: number;
  highest_ctc_lpa: string | null;
  average_ctc_lpa: string | null;
  median_ctc_lpa: string | null;
}

export interface PlacementOverview {
  season: string;
  registered_students: number;
  departments: number;
  active_drives: number;
  drives_this_week: number;
  offers_made: number;
  highest_ctc_lpa: string | null;
  jobs_awaiting_approval: number;
  oldest_pending_days: number | null;
  status_counts: Record<ApplicationStatus, number>;
  by_department: DepartmentReportRow[];
  drives: DriveOut[];
}

// --- Admin ---------------------------------------------------------------------

export interface DepartmentRow extends Department {
  students: number;
}

// --- Helpers -------------------------------------------------------------------

/** Download a file (e.g. a CSV report) from a protected endpoint and save it. */
export async function downloadFile(path: string, filename: string): Promise<void> {
  const token = tokenStore.get();
  const response = await fetch(`${API_URL}${path}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) throw new ApiError(response.status, `Download failed (${response.status})`);
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

/** Send a JSON body with the given method. */
export function jsonInit(method: "POST" | "PUT" | "DELETE", body?: unknown): RequestInit {
  return { method, body: body === undefined ? undefined : JSON.stringify(body) };
}

// --- Placement analytics -------------------------------------------------------

export interface AnalyticsSummary {
  students: number;
  placed: number;
  placement_rate: number;
  students_applied: number;
  average_best_readiness: number | null;
  at_risk: number;
}

export interface DomainReadinessRow {
  slug: string;
  name: string;
  average_score: number;
  strong_students: number;
  best_fit_students: number;
}

export interface SkillGapRow {
  skill: string;
  jobs: number;
  required_in: number;
  jobs_percent: number;
  students: number;
  students_percent: number;
  gap: number;
}

export interface DriveFunnel {
  drive_id: number | null;
  title: string;
  company_name: string | null;
  eligible: number;
  applied: number;
  shortlisted: number;
  interviewed: number;
  offered: number;
}

export interface AtRiskStudent {
  student_id: number;
  full_name: string;
  email: string;
  roll_number: string | null;
  department_code: string | null;
  graduation_year: number | null;
  cgpa: number | null;
  best_domain: string | null;
  best_readiness: number;
  applications: number;
  reasons: string[];
  last_nudged_at: string | null;
}

export interface PlacementAnalytics {
  cohort: string;
  generated_at: string;
  low_readiness_threshold: number;
  summary: AnalyticsSummary;
  departments: DepartmentReportRow[];
  readiness: DomainReadinessRow[];
  skills: {
    jobs_considered: number;
    students_considered: number;
    in_demand: SkillGapRow[];
    common: SkillGapRow[];
  };
  funnels: DriveFunnel[];
  at_risk: AtRiskStudent[];
}
