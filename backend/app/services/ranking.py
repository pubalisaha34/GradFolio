"""Rank and percentile of applicants within one job's pool (FR-X5, process 6.7).

The score that is ranked is the Job Match Score from `job_match_results`, written
by the matching engine (module 7). Until a student has a match result for the job,
they are listed as "not scored yet" and get no rank.

Definitions (project guide, section 14):
- Rank: position in the list sorted by score, highest first. Equal scores share a
  rank ("competition ranking": 90, 85, 85, 80 -> 1, 2, 2, 4).
- Percentile: the share of the *other* eligible applicants that this applicant
  scored strictly above, as a whole number from 0 to 100. With one applicant the
  percentile is 100.
"""

from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Application, JobMatchResult


@dataclass
class Ranked:
    rank: int
    percentile: int


def rank_scores(scores: dict[int, Decimal]) -> dict[int, Ranked]:
    """Rank a {key: score} mapping. Returns {key: Ranked} for every key."""
    ordered = sorted(scores.values(), reverse=True)
    others = len(ordered) - 1
    result: dict[int, Ranked] = {}
    for key, score in scores.items():
        rank = ordered.index(score) + 1  # first position holding this score
        below = sum(1 for s in ordered if s < score)
        percentile = 100 if others == 0 else round(100 * below / others)
        result[key] = Ranked(rank=rank, percentile=percentile)
    return result


def match_for(db: Session, application: Application) -> JobMatchResult | None:
    """The match result to show for an application.

    The snapshot linked to the application wins (that is what the recruiter saw when
    the student applied). Otherwise the newest result for this student and job.
    """
    if application.match is not None:
        return application.match
    return db.scalar(
        select(JobMatchResult)
        .where(JobMatchResult.student_id == application.student_id, JobMatchResult.job_id == application.job_id)
        .order_by(JobMatchResult.match_id.desc())
        .limit(1)
    )


def skill_names(value: object) -> list[str]:
    """Readable names from a match result's skill list.

    The matching engine stores small objects such as {"skill": "Django", "type": "required"};
    a partly matched skill also names the related skill the student has, shown as
    "Flask ≈ Django". Plain strings are accepted too.
    """
    if not isinstance(value, list):
        return []
    names = []
    for item in value:
        if isinstance(item, str):
            names.append(item)
        elif isinstance(item, dict):
            name = item.get("skill") or item.get("name") or item.get("canonical_name")
            if not name:
                continue
            related = item.get("related_skill")
            names.append(f"{related} ≈ {name}" if related else str(name))
    return names


def required_matched(value: object) -> int:
    """How many *required* job skills a match result's "matched" list covers."""
    if not isinstance(value, list):
        return 0
    return sum(1 for item in value if isinstance(item, str) or (isinstance(item, dict) and item.get("type", "required") == "required"))


def score_parts(match: JobMatchResult | None) -> list[dict]:
    """The parts of the match score (skills, projects, ...) from the stored explanation."""
    explanation = getattr(match, "explanation", None) or {}
    parts = []
    for c in explanation.get("components", []):
        if c.get("applies", True) and c.get("score") is not None:
            parts.append({"label": c.get("label") or c.get("id", ""), "score": c["score"], "weight": c.get("weight")})
    return parts
