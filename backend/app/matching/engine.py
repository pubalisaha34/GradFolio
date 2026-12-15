"""Steps 6.3 to 6.6: the Job Match Score and its explanation.

This file is pure logic: it gets plain data about one student and one job and returns
the score with everything behind it. It does not touch the database (that is
app/services/matching.py), so it is easy to test and to explain.

The eligibility gate (step 6.2, app/services/eligibility.py) always runs first; this
code is only used for students who passed it.

How the score is built
----------------------
Six components, each from 0 to 100:

| Component       | What it measures                                                         |
| --------------- | ------------------------------------------------------------------------ |
| skills          | required and preferred skills: matched (1), related/partial (0.5), missing (0) |
| projects        | how related the best projects are to the job (meaning + skills used)     |
| experience      | months of internship/work vs. the job's wish, and how related the roles are |
| education       | CGPA on a 10-point scale                                                 |
| certifications  | certifications the job wants that the student holds (or, if the job names none, how related the student's certifications are) |
| resume_quality  | the student's latest indicative Resume Quality Score                     |

    Match = sum(weight_i x component_i) / sum(weight_i)

The weights come from match_weights.json (or MATCH_WEIGHTS_PATH). If the job lists no
skills, the skills component is left out and the other weights share its part, so the
score stays on the same 0-100 scale.
"""

import json
import re
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings
from app.matching import semantic
from app.matching.taxonomy import StudentSkill, canonical, compare_skills

DEFAULT_WEIGHTS_FILE = Path(__file__).with_name("match_weights.json")

COMPONENT_LABELS = {
    "skills": "Skills",
    "projects": "Projects",
    "experience": "Experience",
    "education": "Education (CGPA)",
    "certifications": "Certifications",
    "resume_quality": "Resume quality",
}


@lru_cache
def load_config(path: str | None = None) -> dict:
    """Read the weights file. With no path, use MATCH_WEIGHTS_PATH or the default file."""
    chosen = path or get_settings().match_weights_path or DEFAULT_WEIGHTS_FILE
    with open(chosen, encoding="utf-8") as file:
        config = json.load(file)
    weights = config["weights"]
    unknown = set(weights) - set(COMPONENT_LABELS)
    if unknown:
        raise ValueError(f"Unknown match components in {chosen}: {sorted(unknown)}")
    if any(w < 0 for w in weights.values()) or sum(weights.values()) <= 0:
        raise ValueError(f"Match weights in {chosen} must be zero or more, and not all zero")
    return config


# --- Inputs ------------------------------------------------------------------


@dataclass
class ProjectInfo:
    title: str
    description: str | None = None
    tech_stack: str | None = None
    skills: list[str] = field(default_factory=list)  # canonical names

    @property
    def text(self) -> str:
        return " . ".join(part for part in (self.title, self.description, self.tech_stack) if part)


@dataclass
class ExperienceInfo:
    organization: str
    role_title: str
    start_date: date | None = None
    end_date: date | None = None  # None = ongoing


@dataclass
class StudentInfo:
    skills: list[StudentSkill]
    projects: list[ProjectInfo] = field(default_factory=list)
    experiences: list[ExperienceInfo] = field(default_factory=list)
    certifications: list[str] = field(default_factory=list)  # "name (issuer)"
    cgpa: float | None = None
    resume_quality: float | None = None  # 0-100, from the latest resume analysis


@dataclass
class JobInfo:
    title: str
    description: str | None = None
    required_skills: list[str] = field(default_factory=list)
    preferred_skills: list[str] = field(default_factory=list)
    min_experience_months: int | None = None
    preferred_certifications: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        """The job as one text for semantic comparison (title, description and skills)."""
        skills = ", ".join(self.required_skills + self.preferred_skills)
        return " . ".join(part for part in (self.title, self.description, skills and f"Skills: {skills}") if part)


# --- Output ------------------------------------------------------------------


@dataclass
class MatchOutcome:
    score: float  # 0-100, one decimal
    components: list[dict]  # one entry per component: score, weight, contribution, detail
    matched_skills: list[dict]
    partial_skills: list[dict]
    missing_skills: list[dict]
    relevant_projects: list[dict]
    suggestions: list[str]
    method: str  # "transformer" or "lexical"
    method_label: str
    weights_version: str

    def explanation(self) -> dict:
        """Everything except the three skill lists (they have their own columns)."""
        return {
            "components": self.components,
            "relevant_projects": self.relevant_projects,
            "suggestions": self.suggestions,
            "method": self.method,
            "method_label": self.method_label,
        }


# --- The calculation ---------------------------------------------------------


def compute_match(student: StudentInfo, job: JobInfo, config: dict | None = None) -> MatchOutcome:
    config = config or load_config()
    method = semantic.active_method()
    low, high = config["semantic"][method]["low"], config["semantic"][method]["high"]

    def related(a: str, b: str) -> float:
        """Semantic similarity mapped to 0-1 using the calibration for the method in use."""
        raw = semantic.similarity(a, b)
        return _clip((raw - low) / (high - low))

    job_text = job.text
    job_skill_keys = {canonical(s).lower() for s in job.required_skills + job.preferred_skills}
    suggestions: list[str] = []
    scores: dict[str, float | None] = {}
    details: dict[str, str] = {}

    # 1. Skills (6.3)
    skill_cfg = config["skills"]
    skills = compare_skills(
        job.required_skills,
        job.preferred_skills,
        student.skills,
        partial_credit=skill_cfg["partial_credit"],
        preferred_weight=skill_cfg["preferred_weight"],
    )
    scores["skills"] = None if skills.score is None else skills.score * 100
    if skills.score is None:
        details["skills"] = "The job lists no skills, so this part is left out."
    else:
        details["skills"] = (
            f"{len(skills.matched)} matched, {len(skills.partial)} related, {len(skills.missing)} missing"
        )

    # 2. Projects (6.4): meaning-similarity to the job, plus the job skills each project uses.
    proj_cfg = config["projects"]
    project_rows = []
    for project in student.projects:
        meaning = related(project.text, job_text)
        used = [s for s in project.skills if s.lower() in job_skill_keys]
        overlap = len(used) / len(job_skill_keys) if job_skill_keys else 0.0
        share = proj_cfg["semantic_share"] if job_skill_keys else 1.0
        relevance = share * meaning + (1 - share) * min(1.0, overlap)
        project_rows.append(
            {"title": project.title, "relevance": round(relevance * 100, 1),
             "similarity": round(meaning * 100, 1), "job_skills_used": used}
        )
    project_rows.sort(key=lambda row: row["relevance"], reverse=True)
    top = [row["relevance"] for row in project_rows[: proj_cfg["top_n"]]]
    scores["projects"] = sum(top) / proj_cfg["top_n"] if top else 0.0
    relevant = [row for row in project_rows if row["relevance"] >= proj_cfg["relevant_threshold"] * 100]
    details["projects"] = (
        f"{len(relevant)} of {len(project_rows)} projects are relevant (average of the best {proj_cfg['top_n']})"
        if project_rows else "No projects in the profile"
    )

    # 3. Experience: duration against the job's wish, and relevance of the roles.
    exp_cfg = config["experience"]
    months = sum(_months(e, exp_cfg["unknown_duration_months"]) for e in student.experiences)
    target = max(job.min_experience_months or 0, exp_cfg["target_months"])
    duration_fit = min(1.0, months / target) if target else 1.0
    role_fit = max((related(f"{e.role_title} at {e.organization}", job_text) for e in student.experiences), default=0.0)
    share = exp_cfg["duration_share"]
    scores["experience"] = (share * duration_fit + (1 - share) * role_fit) * 100 if student.experiences else 0.0
    details["experience"] = (
        f"About {months} months of experience (target {target}); closest role {round(role_fit * 100)}% related"
        if student.experiences else "No internships or work experience in the profile"
    )

    # 4. Education: CGPA out of 10 (the minimum CGPA itself is part of the eligibility gate).
    scores["education"] = (student.cgpa / 10 * 100) if student.cgpa is not None else 0.0
    details["education"] = f"CGPA {student.cgpa:.2f} / 10" if student.cgpa is not None else "CGPA missing"

    # 5. Certifications
    cert_cfg = config["certifications"]
    wanted = [c for c in job.preferred_certifications if c.strip()]
    if wanted:
        held = [w for w in wanted if any(_name_overlap(w, mine) >= cert_cfg["name_overlap"] for mine in student.certifications)]
        scores["certifications"] = len(held) / len(wanted) * 100
        details["certifications"] = f"Holds {len(held)} of {len(wanted)} certifications the job mentions"
        for name in wanted:
            if name not in held:
                suggestions.append(f"The recruiter values the certification \"{name}\".")
    else:
        best = max((related(c, job_text) for c in student.certifications), default=0.0)
        scores["certifications"] = best * 100
        details["certifications"] = (
            f"Most related certification is {round(best * 100)}% related to the job"
            if student.certifications else "No certifications in the profile"
        )

    # 6. Resume quality (from module 4)
    scores["resume_quality"] = student.resume_quality or 0.0
    details["resume_quality"] = (
        f"Latest indicative Resume Quality Score {student.resume_quality:.0f}"
        if student.resume_quality is not None else "No verified resume yet"
    )

    # Combine (6.5): weighted average over the components that apply to this job.
    weights = config["weights"]
    used_weight = sum(w for name, w in weights.items() if scores.get(name) is not None)
    components = []
    total = 0.0
    for name, label in COMPONENT_LABELS.items():
        weight = weights.get(name, 0)
        value = scores.get(name)
        share = weight / used_weight if value is not None and used_weight else 0.0
        contribution = (value or 0.0) * share
        total += contribution
        components.append(
            {"id": name, "label": label, "weight": weight, "applies": value is not None,
             "score": None if value is None else round(value, 1),
             "contribution": round(contribution, 1), "detail": details[name]}
        )

    suggestions = _suggestions(student, job, skills, relevant, months, target, scores) + suggestions

    return MatchOutcome(
        score=round(total, 1),
        components=components,
        matched_skills=skills.matched,
        partial_skills=skills.partial,
        missing_skills=skills.missing,
        relevant_projects=relevant,
        suggestions=suggestions,
        method=method,
        method_label=semantic.method_label(method),
        weights_version=str(config.get("version", "")),
    )


# --- Helpers -----------------------------------------------------------------


def _suggestions(student, job, skills, relevant, months, target, scores) -> list[str]:
    """Step 6.6: short, concrete advice, most useful first."""
    tips: list[str] = []
    missing_required = [m["skill"] for m in skills.missing if m["type"] == "required"]
    missing_preferred = [m["skill"] for m in skills.missing if m["type"] == "preferred"]
    if missing_required:
        tips.append(
            f"Required skills you have not shown yet: {', '.join(missing_required[:4])}. "
            "Learn them, or add them to your profile if you already know them."
        )
    for item in skills.partial[:3]:
        tips.append(
            f"You list {item['related_skill']} but not {item['skill']}. If you have used {item['skill']}, "
            "add it to your skills or a project's tech stack."
        )
    if missing_preferred:
        tips.append(f"Nice-to-have skills for this job: {', '.join(missing_preferred[:4])}.")
    if not relevant:
        focus = ", ".join((job.required_skills or job.preferred_skills)[:3]) or job.title
        tips.append(f"None of your projects is closely related to this job. A small project using {focus} would help.")
    if months < target:
        asked = job.min_experience_months or 0
        wish = f"This job asks for about {asked}" if asked >= target else f"Aim for at least {target}"
        tips.append(
            f"{wish} months of internship or work experience; your profile shows about {months}. "
            "An internship or a longer project in this area would help."
        )
    if student.resume_quality is None:
        tips.append("Upload and verify your resume so its quality counts towards your match score.")
    elif student.resume_quality < 60:
        tips.append("Your resume quality score is below 60. See Resume analysis for what to fix.")
    if student.cgpa is None:
        tips.append("Add your CGPA to your profile.")
    return tips


def _clip(value: float) -> float:
    return max(0.0, min(1.0, value))


def _months(experience: ExperienceInfo, unknown: int) -> int:
    """Length of one experience in whole months (ongoing ones run until today)."""
    if experience.start_date is None:
        return unknown
    end = experience.end_date or date.today()
    return max(0, (end.year - experience.start_date.year) * 12 + end.month - experience.start_date.month)


_TOKEN = re.compile(r"[a-z0-9]+")
_CERT_FILLER = {"certified", "certification", "certificate", "course", "the", "of", "and", "in", "for", "-"}


def _name_overlap(wanted: str, held: str) -> float:
    """Share of the wanted certification's words that appear in a certification the student holds."""
    want = set(_TOKEN.findall(wanted.lower())) - _CERT_FILLER
    have = set(_TOKEN.findall(held.lower()))
    return len(want & have) / len(want) if want else 0.0
