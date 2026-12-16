"""Extra decision support for recruiters (module 8): readiness for the job's domain,
the "why this candidate matches" explanation, the skills filter and the hiring funnel.

Everything here is read-only and built from data other modules already store: the
match result written by the matching engine, the readiness engine's frameworks, the
student's profile and the application statuses. Nothing is re-scored here.
"""

from collections import Counter
from dataclasses import dataclass
from decimal import Decimal

from app.domains.engine import assess_domain, load_frameworks
from app.domains.evidence import collect_evidence
from app.matching.taxonomy import canonical
from app.models import Application, ApplicationStatus, Job, JobMatchResult, OfferStatus, StudentProfile

# Component scores at or above STRONG are named as strengths, below WEAK as concerns.
STRONG = 70.0
WEAK = 40.0


# --- Readiness for the job's domain --------------------------------------------


def _job_skill_keys(job: Job) -> set[str]:
    return {r.skill.canonical_name.lower() for r in job.requirements if r.skill is not None}


def job_domain(job: Job, config: dict | None = None) -> dict | None:
    """The readiness domain whose competency skills overlap most with the job's skills.

    Jobs do not name a domain, so it is inferred. Ties go to the domain listed first
    in the frameworks config. None when the job lists no skills or none overlap.
    """
    config = config or load_frameworks()
    wanted = _job_skill_keys(job)
    if not wanted:
        return None
    best, best_overlap = None, 0
    for domain in config["domains"]:
        skills = {s.lower() for c in domain["competencies"] for s in c.get("skills", [])}
        overlap = len(wanted & skills)
        if overlap > best_overlap:
            best, best_overlap = domain, overlap
    return best


def readiness_for(student: StudentProfile, domain: dict | None, config: dict | None = None) -> dict | None:
    """The student's current readiness for one domain: slug, name, score and level."""
    if domain is None:
        return None
    config = config or load_frameworks()
    evidence, _ = collect_evidence(student)
    result = assess_domain(domain, evidence, config)
    return {"slug": result["slug"], "name": result["name"], "score": result["score"], "level": result["level"]}


# --- "Why this candidate matches" ---------------------------------------------


def relevant_projects(match: JobMatchResult | None) -> list[str]:
    """Titles of the projects the matching engine found relevant to the job, best first."""
    explanation = getattr(match, "explanation", None) or {}
    return [p["title"] for p in explanation.get("relevant_projects", []) if p.get("title")]


def _list(items: list[str], limit: int = 3) -> str:
    shown = items[:limit]
    more = len(items) - len(shown)
    text = ", ".join(shown)
    return f"{text} and {more} more" if more > 0 else text


@dataclass
class WhyInput:
    """What the explanation is built from (one applicant, one job)."""

    first_name: str
    is_eligible: bool
    match_score: Decimal | None
    rank: int | None
    pool_size: int  # eligible, scored applicants in the job's pool
    percentile: int | None
    required_matched: int
    required_total: int
    matched_skills: list[str]
    partial_skills: list[str]
    missing_skills: list[str]
    components: list[dict]  # from the match explanation: label, score, weight, detail
    projects: list[str]  # relevant projects
    cgpa: Decimal | None
    min_cgpa: Decimal | None
    readiness: dict | None


def why_matches(w: WhyInput) -> dict:
    """A plain-language summary, strengths and concerns for one applicant.

    Built only from stored scores and profile facts, so every sentence can be traced
    back to a number the recruiter can also see.
    """
    if not w.is_eligible:
        return {"summary": f"{w.first_name} does not meet this job's eligibility rules, so is not ranked.",
                "strengths": [], "concerns": []}
    if w.match_score is None:
        return {"summary": f"{w.first_name} has no match score for this job yet.", "strengths": [], "concerns": []}

    strengths: list[str] = []
    concerns: list[str] = []

    applies = [c for c in w.components if c.get("score") is not None and (c.get("weight") or 0) > 0]
    by_score = sorted(applies, key=lambda c: c["score"], reverse=True)
    top = [c for c in by_score if c["score"] >= STRONG]
    low = [c for c in reversed(by_score) if c["score"] < WEAK]

    # Skills
    if w.required_total:
        if w.required_matched == w.required_total:
            strengths.append(f"Has all {w.required_total} required skills.")
        elif w.required_matched * 2 >= w.required_total:
            strengths.append(f"Has {w.required_matched} of {w.required_total} required skills.")
        else:
            concerns.append(f"Has only {w.required_matched} of {w.required_total} required skills.")
    if w.matched_skills:
        strengths.append(f"Matched skills: {_list(w.matched_skills, 5)}.")
    if w.partial_skills:
        strengths.append(f"Related skills that count partly: {_list(w.partial_skills)}.")
    if w.missing_skills:
        concerns.append(f"Missing: {_list(w.missing_skills, 5)}.")

    # Projects
    if w.projects:
        noun = "project" if len(w.projects) == 1 else "projects"
        strengths.append(f"Relevant {noun}: {_list(w.projects)}.")

    # Other strong and weak parts of the score (skills and projects are covered above).
    for c in top:
        if c.get("id") not in ("skills", "projects"):
            strengths.append(f"Strong {c['label'].lower()} ({round(c['score'])}): {c.get('detail', '')}".rstrip(": ") + ".")
    for c in low:
        if c.get("id") not in ("skills",):
            concerns.append(f"Weak {c['label'].lower()} ({round(c['score'])}): {c.get('detail', '')}".rstrip(": ") + ".")

    # CGPA margin over the job's minimum
    if w.cgpa is not None and w.min_cgpa is not None:
        margin = w.cgpa - w.min_cgpa
        if margin >= 1:
            strengths.append(f"CGPA {w.cgpa:.2f} is well above the {w.min_cgpa:.2f} minimum.")
        elif margin < Decimal("0.3"):
            concerns.append(f"CGPA {w.cgpa:.2f} is just above the {w.min_cgpa:.2f} minimum.")

    # Readiness for the job's domain
    if w.readiness:
        r = w.readiness
        sentence = f"{r['name']} readiness {round(r['score'])} ({r['level']})."
        (strengths if r["score"] >= 50 else concerns).append(sentence)

    # One-line summary
    parts = []
    if w.rank is not None:
        position = f"Ranked {w.rank} of {w.pool_size}"
        if w.pool_size > 1 and w.percentile is not None:
            position += f", ahead of {w.percentile}% of the other scored applicants"
        parts.append(position)
    if top:
        parts.append("strongest on " + " and ".join(f"{c['label'].lower()} ({round(c['score'])})" for c in top[:2]))
    if w.required_total:
        parts.append(f"covers {w.required_matched} of {w.required_total} required skills")
    summary = f"{w.first_name}: " + "; ".join(parts) + "." if parts else f"{w.first_name} scores {w.match_score:.1f}."

    return {"summary": summary, "strengths": strengths, "concerns": concerns}


# --- Skills filter -----------------------------------------------------------


def student_skill_names(student: StudentProfile) -> list[str]:
    return sorted({s.canonical_name for s in student.skills}, key=str.lower)


def matches_filter(skills: list[str], name: str, wanted: list[str], query: str | None) -> bool:
    """True when the applicant has every wanted skill and the name contains the query.

    Skill names are compared through the taxonomy, so "reactjs" finds "React".
    """
    have = {s.lower() for s in skills}
    if any(canonical(s).lower() not in have for s in wanted if s.strip()):
        return False
    return not query or query.strip().lower() in name.lower()


def skill_counts(skill_lists: list[list[str]]) -> list[dict]:
    """How many applicants list each skill, most common first (for the filter chips)."""
    counts = Counter(s for skills in skill_lists for s in skills)
    return [{"skill": s, "count": n} for s, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0].lower()))]


# --- Hiring funnel -------------------------------------------------------------

FUNNEL_STAGES = [
    ("applied", "Applied"),
    ("eligible", "Eligible"),
    ("shortlisted", "Shortlisted"),
    ("interviewing", "Interviewed"),
    ("selected", "Selected"),
    ("accepted", "Offer accepted"),
]


def funnel_stage(application: Application, eligible: bool) -> int:
    """The furthest funnel stage an application reached, as an index into FUNNEL_STAGES.

    A rejected applicant keeps the furthest stage the data shows: being in an
    interview round means they were shortlisted and interviewed.
    """
    s = application.status
    offer = application.offer
    if offer is not None and offer.status == OfferStatus.ACCEPTED:
        return 5
    if offer is not None or s == ApplicationStatus.SELECTED:
        return 4
    if s == ApplicationStatus.INTERVIEWING or application.rounds:
        return 3
    if s == ApplicationStatus.SHORTLISTED:
        return 2
    return 1 if eligible else 0


def build_funnel(stages_reached: list[int], withdrawn: int, rejected: int) -> dict:
    """Counts per stage (everyone who reached at least that stage) and the step conversion."""
    rows = []
    previous = None
    for index, (key, label) in enumerate(FUNNEL_STAGES):
        count = sum(1 for s in stages_reached if s >= index)
        conversion = None if previous is None else (round(100 * count / previous) if previous else 0)
        rows.append({"key": key, "label": label, "count": count, "conversion": conversion})
        previous = count
    return {"stages": rows, "withdrawn": withdrawn, "rejected": rejected}
