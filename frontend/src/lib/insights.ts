/**
 * Types for student insights: "Why this job matches" and the skill-gap roadmap.
 * They mirror backend/app/schemas/insights.py; keep them in sync when the API changes.
 *
 * Both only describe the student's own profile against one job or domain.
 * Nothing here ranks or compares students with each other.
 */

/** One factor of the Job Match Score and the points it adds. */
export interface MatchFactor {
  id: string;
  label: string;
  applies: boolean;
  score: number | null; // the factor's own score, 0-100
  points: number; // what it adds to the Job Match Score
  max_points: number; // the most it could add
  missed_points: number;
  detail: string;
}

export interface WhyMatch {
  headline: string;
  factors: MatchFactor[];
  strengths: string[];
  gaps: string[];
}

export interface RoadmapItem {
  name: string;
  kind: "skill" | "factor" | "competency";
  status: "missing" | "partial" | "improve";
  requirement: "required" | "preferred" | null;
  points: number;
  note: string;
  topics: string[];
  project: string | null;
}

export interface RoadmapMilestone {
  step: number;
  title: string;
  why: string;
  tip: string | null;
  points: number;
  items: RoadmapItem[];
}

export interface Roadmap {
  target_type: "job" | "domain";
  target_id: string;
  target_name: string;
  target_detail: string;
  score_label: string;
  score: number | null;
  potential_score: number | null;
  eligible: boolean;
  blockers: string[];
  strengths: string[];
  milestones: RoadmapMilestone[];
  disclaimer: string;
}

export interface RoadmapTargets {
  jobs: { job_id: number; title: string; company_name: string }[];
  domains: { slug: string; name: string }[];
}

/** 12 -> "12", 12.46 -> "12.5" */
export function formatPoints(value: number): string {
  return String(Math.round(value * 10) / 10);
}
