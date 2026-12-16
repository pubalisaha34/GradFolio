/**
 * A small wrapper around `fetch` for talking to the FastAPI backend.
 *
 * - Adds the base URL and the login token to every request.
 * - Turns error responses into an `ApiError` with a readable message.
 *
 * The TypeScript types below mirror the backend's Pydantic schemas
 * (backend/app/schemas). Keep them in sync when the API changes.
 */

// By default the browser calls /api on the web app's own address, and Next.js
// forwards it to the backend (see `rewrites` in next.config.ts).
// Set NEXT_PUBLIC_API_URL only to call a backend on a different address directly.
export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "/api";

const TOKEN_KEY = "gradfolio_token";

export const tokenStore = {
  get: () => (typeof window === "undefined" ? null : window.localStorage.getItem(TOKEN_KEY)),
  set: (token: string) => window.localStorage.setItem(TOKEN_KEY, token),
  clear: () => window.localStorage.removeItem(TOKEN_KEY),
};

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

/** Pull a human-readable message out of a FastAPI error body. */
function errorMessage(body: unknown, fallback: string): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    // Validation errors come as a list: [{ loc: ["body", "projects", 1, "title"], msg: "..." }].
    // Show where the problem is, e.g. "projects 2, title: Field required".
    if (Array.isArray(detail) && detail[0]?.msg) {
      const loc: unknown[] = Array.isArray(detail[0].loc) ? detail[0].loc.slice(1) : [];
      const where = loc.map((part) => (typeof part === "number" ? part + 1 : String(part).replace(/_/g, " "))).join(" ");
      return where ? `${where}: ${detail[0].msg}` : String(detail[0].msg);
    }
  }
  return fallback;
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = tokenStore.get();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && typeof init.body === "string") headers.set("Content-Type", "application/json");

  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, "Could not reach the server. Check that the backend is running.");
  }
  if (response.status === 204) return undefined as T;

  const body = await response.json().catch(() => null);
  if (!response.ok) {
    const fallback = response.status >= 500 ? `Server error (${response.status}). Please try again.` : response.statusText;
    throw new ApiError(response.status, errorMessage(body, fallback));
  }
  return body as T;
}

// --- Types (mirror backend/app/schemas) --------------------------------------

export type Role = "student" | "recruiter" | "placement_cell" | "admin";

export interface User {
  user_id: number;
  email: string;
  role: Role;
  is_active: boolean;
  /** The person's name, or their email if no name is stored. */
  display_name: string;
}

export interface Department {
  department_id: number;
  code: string;
  name: string;
}

export interface Skill {
  skill_id: number;
  canonical_name: string;
  category: string | null;
}

export interface Project {
  project_id: number;
  title: string;
  description: string | null;
  tech_stack: string | null;
}

export interface Experience {
  experience_id: number;
  organization: string;
  role_title: string;
  start_date: string | null;
  end_date: string | null;
}

export interface Certification {
  certification_id: number;
  name: string;
  issuer: string | null;
  issue_date: string | null;
}

export interface StudentProfile {
  student_id: number;
  full_name: string;
  email: string;
  department: Department | null;
  roll_number: string | null;
  cgpa: string | null; // decimals arrive as strings, e.g. "8.40"
  graduation_year: number | null;
  active_backlogs: number;
  achievements: string | null;
  skills: Skill[];
  projects: Project[];
  experiences: Experience[];
  certifications: Certification[];
}

export interface StudentSummary {
  student_id: number;
  full_name: string;
  email: string;
  department_code: string | null;
  roll_number: string | null;
  cgpa: string | null;
  graduation_year: number | null;
  active_backlogs: number;
}

export type ApplicationStatus =
  | "applied"
  | "shortlisted"
  | "interviewing"
  | "selected"
  | "rejected"
  | "withdrawn";

export interface StudentDashboard {
  full_name: string;
  department_name: string | null;
  graduation_year: number | null;
  cgpa: string | null;
  profile_completeness: { score: number; missing: string[] };
  resume_quality_score: string | null;
  ats_score: string | null;
  active_applications: number;
  applications: {
    application_id: number;
    job_title: string;
    company_name: string;
    status: ApplicationStatus;
    applied_at: string;
  }[];
  open_jobs: {
    job_id: number;
    title: string;
    company_name: string;
    is_eligible: boolean;
    ineligibility_reasons: string[];
    match_score: string | null;
  }[];
}

// --- Resumes (mirror backend/app/schemas/resume.py) ---------------------------

export type ParseStatus = "pending" | "parsed" | "verified" | "failed";

/** The parser's guess for each field, with a 0-1 confidence value. */
export interface ParsedResume {
  contact: {
    name: string | null;
    email: string | null;
    phone: string | null;
    linkedin: string | null;
    github: string | null;
    website: string | null;
    confidence: Record<string, number>;
  };
  summary: string | null;
  education: (VerifiedEducation & { confidence: number })[];
  skills: { name: string; known: boolean; source: "skills_section" | "mentioned"; confidence: number }[];
  projects: (VerifiedProject & { confidence: number })[];
  experience: (VerifiedExperience & { confidence: number })[];
  certifications: (VerifiedCertification & { confidence: number })[];
  achievements: { text: string; confidence: number }[];
  sections: { name: string; heading: string; confidence: number }[];
  layout: { page_count: number; word_count: number; fonts: string[]; image_count: number; multi_column: boolean };
  warnings: string[];
  /** What the student confirmed, once the resume has been verified. */
  verified?: VerifiedResume;
  /** Only present when parsing failed. */
  error?: string;
}

export interface VerifiedEducation {
  institution: string | null;
  degree: string | null;
  start_year: number | null;
  end_year: number | null;
  score: number | null;
  score_type: "cgpa" | "percentage" | null;
}

export interface VerifiedProject {
  title: string;
  description: string | null;
  tech_stack: string | null;
}

export interface VerifiedExperience {
  organization: string;
  role_title: string;
  start_date: string | null; // "YYYY-MM-DD"
  end_date: string | null;
  description: string | null;
}

export interface VerifiedCertification {
  name: string;
  issuer: string | null;
  issue_date: string | null;
}

/** What the review screen sends back after the student has checked everything. */
export interface VerifiedResume {
  contact: Omit<ParsedResume["contact"], "confidence">;
  summary: string | null;
  education: VerifiedEducation[];
  skills: string[];
  projects: VerifiedProject[];
  experience: VerifiedExperience[];
  certifications: VerifiedCertification[];
  achievements: string[];
}

export interface ScoreCheck {
  id: string;
  label: string;
  weight: number;
  value: number; // 0 to 1
  passed: boolean;
  detail: string;
  suggestion: string | null;
}

/** Feedback on one bullet point (backend/app/resume/bullets.py). */
export interface BulletFeedback {
  text: string;
  where: string; // e.g. "Project: Gitlytics" or "Summer Intern at Ericsson"
  score: number; // 0 to 100
  verdict: "strong" | "good" | "weak";
  issues: { id: string; message: string }[];
  strengths: string[];
}

export interface BulletSummary {
  total: number;
  strong: number;
  good: number;
  weak: number;
  average: number;
  repeated_verbs: string[];
}

export interface ResumeAnalysis {
  analysis_id: number;
  quality_score: string | null;
  ats_score: string | null;
  feedback_text: string | null;
  quality_checks: ScoreCheck[];
  ats_checks: ScoreCheck[];
  bullet_feedback: BulletFeedback[];
  bullet_summary: BulletSummary;
  disclaimer: string;
  created_at: string;
}

export interface ResumeSummary {
  resume_id: number;
  version_no: number;
  original_filename: string | null;
  parse_status: ParseStatus;
  uploaded_at: string;
  quality_score: string | null;
  ats_score: string | null;
}

export interface ResumeDetail extends ResumeSummary {
  parsed_data: ParsedResume | null;
  analysis: ResumeAnalysis | null;
}

export interface VerifyResult {
  resume: ResumeDetail;
  changes: {
    skills_added: number;
    projects_added: number;
    experiences_added: number;
    certifications_added: number;
    achievements_added: number;
    filled_in: string[];
    skills_removed: number;
    projects_removed: number;
    experiences_removed: number;
    certifications_removed: number;
  };
}
