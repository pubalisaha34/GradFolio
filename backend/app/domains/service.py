"""Database side of Domain Readiness: keeping the domains tables in step with the
config, and saving / reading assessments. The scoring rules are in engine.py.
"""

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domains.engine import assess_all, load_frameworks
from app.domains.evidence import collect_evidence
from app.models import Domain, DomainAssessment, DomainCompetency, StudentProfile


def sync_frameworks(db: Session, config: dict | None = None) -> dict[str, Domain]:
    """Copy the frameworks config into `domains` and `domain_competencies`.

    Safe to run any number of times: domains are matched by slug and competencies by
    key, so ids stay the same. Domains no longer in the config are marked inactive
    (not deleted, so their saved assessments remain). Returns {slug: Domain}.
    """
    config = config or load_frameworks()
    existing = {d.slug: d for d in db.scalars(select(Domain))}
    for domain in existing.values():
        domain.is_active = False

    for item in config["domains"]:
        domain = existing.get(item["slug"])
        if domain is None:
            domain = Domain(slug=item["slug"], name=item["name"])
            db.add(domain)
            existing[item["slug"]] = domain
        domain.name = item["name"]
        domain.description = item.get("description")
        domain.is_active = True

        current = {c.key: c for c in domain.competencies}
        keep = []
        for comp in item["competencies"]:
            row = current.get(comp["key"]) or DomainCompetency(key=comp["key"])
            row.name = comp["name"]
            row.weight = Decimal(str(comp["weight"]))
            row.evidence_keywords = {k: comp[k] for k in ("skills", "keywords", "sources") if k in comp}
            keep.append(row)
        domain.competencies = keep  # competencies removed from the config are deleted
    db.flush()
    return existing


def current_readiness(student: StudentProfile, config: dict | None = None) -> tuple[dict, int | None]:
    """Readiness for every domain from the student's evidence right now (nothing is saved)."""
    evidence, resume = collect_evidence(student)
    return assess_all(evidence, config), resume.resume_id if resume else None


def save_assessment(db: Session, student: StudentProfile, config: dict | None = None) -> tuple[dict, int | None]:
    """Compute readiness and store one `domain_assessments` row per domain.

    Returns the result and the id of the resume version used as evidence (if any).

    The caller commits. Called when the student presses "Save snapshot" and after a
    resume is verified, so the history shows how readiness changed over time.
    """
    config = config or load_frameworks()
    result, resume_id = current_readiness(student, config)
    domains = sync_frameworks(db, config)
    for item in result["domains"]:
        db.add(DomainAssessment(
            student_id=student.student_id,
            domain_id=domains[item["slug"]].domain_id,
            resume_id=resume_id,
            readiness_score=Decimal(str(item["score"])),
            competency_breakdown=item,
            config_version=result["config_version"],
        ))
    db.flush()
    return result, resume_id


def assessment_history(db: Session, student: StudentProfile, limit: int = 200) -> list[DomainAssessment]:
    """The student's saved assessments, newest first."""
    query = (
        select(DomainAssessment)
        .where(DomainAssessment.student_id == student.student_id)
        .order_by(DomainAssessment.created_at.desc(), DomainAssessment.assessment_id.desc())
        .limit(limit)
    )
    return list(db.scalars(query))
