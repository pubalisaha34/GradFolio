/**
 * Types for jobs, match results and applications.
 * They mirror backend/app/schemas/job.py; keep them in sync when the API changes.
 */

import type { ApplicationStatus, Department } from "@/lib/api";
import type { MatchFactor, WhyMatch } from "@/lib/insights";

export type JobStatus = "draft" | "pending_approval" | "open" | "closed";

/** What the recruiter's job form sends (POST /recruiter/jobs, PUT /recruiter/jobs/{id}). */
export interface JobForm {
  title: string;
  description: string | null;
  location: string | null;
  ctc_lpa: string | null;
  application_deadline: string | null; // "YYYY-MM-DD"
  status: "draft" | "open" | "closed";
  required_skills: string[];
  preferred_skills: string[];
  min_cgpa: string | null;
  max_active_backlogs: number | null;
  eligible_grad_year: number | null;
  eligible_department_ids: number[];
  min_experience_months: number | null;
  preferred_certifications: string[];
}

export interface Job {
  job_id: number;
  title: string;
  description: string | null;
  company_name: string;
  location: string | null;
  ctc_lpa: string | null; // decimals arrive as strings
  application_deadline: string | null;
  status: JobStatus;
  required_skills: string[];
  preferred_skills: string[];
  min_cgpa: string | null;
  max_active_backlogs: number | null;
  eligible_grad_year: number | null;
  eligible_departments: Department[];
  min_experience_months: number | null;
  preferred_certifications: string[];
  created_at: string;
}

export interface RecruiterJob extends Job {
  applicant_count: number;
}

// --- Match results (app/matching on the backend) -------------------------------

export interface MatchedSkill {
  skill: string;
  type: "required" | "preferred";
  match: "exact" | "alias";
  source: string;
  written_as: string | null;
}

export interface PartialSkill {
  skill: string;
  type: "required" | "preferred";
  related_skill: string;
  reason: string;
  source: string;
}

export interface MissingSkill {
  skill: string;
  type: "required" | "preferred";
}

export interface MatchComponent {
  id: string;
  label: string;
  weight: number;
  applies: boolean;
  score: number | null;
  contribution: number;
  detail: string;
}

export interface RelevantProject {
  title: string;
  relevance: number;
  similarity: number;
  job_skills_used: string[];
}

export interface Match {
  is_eligible: boolean;
  ineligibility_reasons: string[];
  overall_score: string | null;
  matched_skills: MatchedSkill[];
  partial_skills: PartialSkill[];
  missing_skills: MissingSkill[];
  explanation: {
    components: MatchComponent[];
    relevant_projects: RelevantProject[];
    suggestions: string[];
    method: "transformer" | "lexical";
    method_label: string;
  } | null;
  weights_version: string | null;
  computed_at: string | null;
}

export interface ApplicationBrief {
  application_id: number;
  status: ApplicationStatus;
  applied_at: string;
}

export interface StudentJobCard {
  job_id: number;
  title: string;
  company_name: string;
  location: string | null;
  ctc_lpa: string | null;
  application_deadline: string | null;
  required_skills: string[];
  is_eligible: boolean;
  ineligibility_reasons: string[];
  match_score: string | null;
  matched_count: number;
  partial_count: number;
  missing_count: number;
  factors: MatchFactor[]; // points each factor adds (eligible jobs only)
  application: ApplicationBrief | null;
}

export interface StudentJobDetail {
  job: Job;
  match: Match;
  application: ApplicationBrief | null;
  can_apply: boolean;
  cannot_apply_reason: string | null;
  why_match: WhyMatch | null;
}

export interface Application {
  application_id: number;
  job_id: number;
  job_title: string;
  company_name: string;
  status: ApplicationStatus;
  applied_at: string;
  match_score: string | null;
}

/** "7.50" -> "7.5 LPA"; null -> null */
export function formatCtc(ctc: string | null): string | null {
  return ctc === null ? null : `${Number(ctc)} LPA`;
}
