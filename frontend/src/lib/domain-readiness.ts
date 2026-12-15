/**
 * Types for Domain Readiness (module 5). They mirror backend/app/schemas/domain.py;
 * keep them in sync when the API changes.
 *
 * Readiness scores are indicative platform indicators of the evidence documented in the
 * profile and resume. They are not a measure of a student's actual competence.
 */

export type EvidenceSource = "skills" | "projects" | "experience" | "certifications" | "achievements";

export const SOURCE_LABEL: Record<EvidenceSource, string> = {
  skills: "Listed skill",
  projects: "Project",
  experience: "Experience",
  certifications: "Certification",
  achievements: "Achievement",
};

export interface EvidenceFound {
  source: EvidenceSource;
  label: string;
  matched: string[];
  points: number;
}

export interface CompetencyResult {
  key: string;
  name: string;
  weight: number;
  points: number;
  /** 0 to 1: how much of this competency is covered by evidence. */
  evidence_score: number;
  evidence: EvidenceFound[];
  missing_skills: string[];
  next_step: string | null;
}

export interface DomainResult {
  slug: string;
  name: string;
  description: string;
  /** 0 to 100, indicative. */
  score: number;
  level: string;
  competencies: CompetencyResult[];
  strengths: string[];
  gaps: string[];
  next_steps: string[];
}

export interface DomainReadiness {
  config_version: string;
  disclaimer: string;
  /** Highest score first. */
  domains: DomainResult[];
  resume_id: number | null;
  last_saved_at: string | null;
}
