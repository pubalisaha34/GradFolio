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
    // Validation errors come as a list: [{ loc: [...], msg: "..." }]
    if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
  }
  return fallback;
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = tokenStore.get();
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && typeof init.body === "string") headers.set("Content-Type", "application/json");

  const response = await fetch(`${API_URL}${path}`, { ...init, headers });
  if (response.status === 204) return undefined as T;

  const body = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, errorMessage(body, response.statusText));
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
