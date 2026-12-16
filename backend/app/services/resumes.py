"""Business rules for resumes: version numbers, saving verified data, scoring.

The API routes (app/api/routes/resumes.py) call these functions; the parsing and
scoring logic itself lives in the app/resume package.
"""

from decimal import Decimal

from sqlalchemy.orm import Session

from app.models import Certification, Experience, Project, Resume, ResumeAnalysis, StudentProfile
from app.resume.scoring import feedback_summary, score_resume
from app.resume.skills import normalise_skill
from app.schemas.resume import ProfileChanges, ResumeAnalysisOut, ResumeDetail, ResumeSummary, VerifiedResume
from app.services.skills import get_or_create_skills


def next_version_no(student: StudentProfile) -> int:
    return max((r.version_no for r in student.resumes), default=0) + 1


def latest_analysis(student: StudentProfile) -> ResumeAnalysis | None:
    """The newest scoring run of any of the student's resumes (shown on the dashboard)."""
    analyses = [a for r in student.resumes for a in r.analyses]
    return max(analyses, key=lambda a: (a.created_at, a.analysis_id), default=None)


def _same(a: str | None, b: str | None) -> bool:
    return (a or "").strip().lower() == (b or "").strip().lower()


def _previously_verified(student: StudentProfile) -> dict[str, set[str]]:
    """Names of everything the student's earlier verified resumes put in the profile, lower case.

    Used to replace, not only add: an item that came from an earlier resume and is not in the
    new one is removed. Anything else in the profile was added by hand and is kept.
    """
    found: dict[str, set[str]] = {"skills": set(), "projects": set(), "experience": set(), "certifications": set()}
    for resume in student.resumes:
        verified = (resume.parsed_data or {}).get("verified") or {}
        found["skills"] |= {_key(normalise_skill(s)[0]) for s in verified.get("skills", [])}
        found["projects"] |= {_key(p.get("title")) for p in verified.get("projects", [])}
        found["experience"] |= {_key(e.get("organization")) + "|" + _key(e.get("role_title"))
                                for e in verified.get("experience", [])}
        found["certifications"] |= {_key(c.get("name")) for c in verified.get("certifications", [])}
    return found


def _key(value: str | None) -> str:
    return (value or "").strip().lower()


def apply_verified_resume(db: Session, student: StudentProfile, data: VerifiedResume) -> ProfileChanges:
    """Copy the verified resume into the profile tables (DFD step 3.9).

    The newest verified resume *replaces* what earlier resumes put in the profile:
    - new skills, projects, experience and certifications are added (same name, ignoring
      case, counts as already there; a project's description and tech stack are updated);
    - items that came from an earlier verified resume but are not in this one are removed;
    - items the student added by hand on the profile page are never removed.
    CGPA and graduation year are only filled in when they are empty, because the placement
    cell verifies those.
    """
    earlier = _previously_verified(student)

    # Skills: existing + new, normalised to canonical names; drop old resume-only skills.
    before = {s.skill_id for s in student.skills}
    new_skills = get_or_create_skills(db, data.skills)
    new_names = {_key(s.canonical_name) for s in new_skills} | {_key(s) for s in data.skills}
    kept = [s for s in student.skills if _key(s.canonical_name) not in earlier["skills"] or _key(s.canonical_name) in new_names]
    skills_removed = len(student.skills) - len(kept)
    student.skills = get_or_create_skills(db, [s.canonical_name for s in kept] + [s.canonical_name for s in new_skills])
    db.flush()  # gives new skills their ids
    skills_added = sum(1 for s in student.skills if s.skill_id not in before)

    new_titles = {_key(p.title) for p in data.projects}
    stale = [p for p in student.projects if _key(p.title) in earlier["projects"] and _key(p.title) not in new_titles]
    for project in stale:
        student.projects.remove(project)
    projects_removed = len(stale)

    new_jobs = {_key(e.organization) + "|" + _key(e.role_title) for e in data.experience}
    stale = [e for e in student.experiences
             if _key(e.organization) + "|" + _key(e.role_title) in earlier["experience"]
             and _key(e.organization) + "|" + _key(e.role_title) not in new_jobs]
    for experience in stale:
        student.experiences.remove(experience)
    experiences_removed = len(stale)

    new_certs = {_key(c.name) for c in data.certifications}
    stale = [c for c in student.certifications if _key(c.name) in earlier["certifications"] and _key(c.name) not in new_certs]
    for certification in stale:
        student.certifications.remove(certification)
    certifications_removed = len(stale)

    projects_added = 0
    for item in data.projects:
        existing = next((p for p in student.projects if _same(p.title, item.title)), None)
        if existing is not None:
            # The newer resume may describe the same project better.
            existing.description = item.description or existing.description
            existing.tech_stack = item.tech_stack or existing.tech_stack
            continue
        project = Project(title=item.title, description=item.description, tech_stack=item.tech_stack)
        # Link the project to skills from its tech stack ("Python, Flask" -> Python, Flask).
        if item.tech_stack:
            project.skills = get_or_create_skills(db, item.tech_stack.replace("|", ",").split(","))
        student.projects.append(project)
        projects_added += 1

    experiences_added = 0
    for item in data.experience:
        if any(_same(e.organization, item.organization) and _same(e.role_title, item.role_title)
               for e in student.experiences):
            continue
        student.experiences.append(Experience(
            organization=item.organization, role_title=item.role_title,
            start_date=item.start_date, end_date=item.end_date,
        ))
        experiences_added += 1

    certifications_added = 0
    for item in data.certifications:
        if any(_same(c.name, item.name) for c in student.certifications):
            continue
        student.certifications.append(Certification(name=item.name, issuer=item.issuer, issue_date=item.issue_date))
        certifications_added += 1

    # Achievements are one text field: add each new point on its own line.
    existing = (student.achievements or "").splitlines()
    new_points = [a.strip() for a in data.achievements
                  if a.strip() and not any(_same(a, old.lstrip("- ")) for old in existing)]
    if new_points:
        student.achievements = "\n".join(existing + [f"- {a}" for a in new_points]).strip()

    # Academic record: only fill empty fields, from the degree entry with a CGPA.
    filled_in = []
    degree = next((e for e in data.education if e.score_type == "cgpa" and e.score is not None and e.score <= 10), None)
    if degree and student.cgpa is None:
        student.cgpa = Decimal(str(round(degree.score, 2)))
        filled_in.append("CGPA")
    if degree and degree.end_year and student.graduation_year is None:
        student.graduation_year = degree.end_year
        filled_in.append("Graduation year")

    return ProfileChanges(
        skills_added=skills_added,
        projects_added=projects_added,
        experiences_added=experiences_added,
        certifications_added=certifications_added,
        achievements_added=len(new_points),
        filled_in=filled_in,
        skills_removed=skills_removed,
        projects_removed=projects_removed,
        experiences_removed=experiences_removed,
        certifications_removed=certifications_removed,
    )


def analyse_resume(resume: Resume, data: VerifiedResume) -> ResumeAnalysis:
    """Compute both indicative scores and attach a new analysis to the resume."""
    result = score_resume(data.model_dump(mode="json"), resume.parsed_data or {})
    analysis = ResumeAnalysis(
        quality_score=Decimal(str(result["quality_score"])),
        ats_score=Decimal(str(result["ats_score"])),
        feedback_text=feedback_summary(result),
        details=result,
    )
    resume.analyses.append(analysis)
    return analysis


# --- Building responses ------------------------------------------------------


def analysis_out(analysis: ResumeAnalysis | None) -> ResumeAnalysisOut | None:
    if analysis is None:
        return None
    details = analysis.details or {}
    return ResumeAnalysisOut(
        analysis_id=analysis.analysis_id,
        quality_score=analysis.quality_score,
        ats_score=analysis.ats_score,
        feedback_text=analysis.feedback_text,
        quality_checks=details.get("quality_checks", []),
        ats_checks=details.get("ats_checks", []),
        bullet_feedback=details.get("bullet_feedback", []),
        bullet_summary=details.get("bullet_summary") or {},
        disclaimer=details.get("disclaimer", ""),
        created_at=analysis.created_at,
    )


def _newest(resume: Resume) -> ResumeAnalysis | None:
    return max(resume.analyses, key=lambda a: (a.created_at, a.analysis_id), default=None)


def resume_summary(resume: Resume) -> ResumeSummary:
    newest = _newest(resume)
    return ResumeSummary(
        resume_id=resume.resume_id,
        version_no=resume.version_no,
        original_filename=resume.original_filename,
        parse_status=resume.parse_status,
        uploaded_at=resume.uploaded_at,
        quality_score=newest.quality_score if newest else None,
        ats_score=newest.ats_score if newest else None,
    )


def resume_detail(resume: Resume) -> ResumeDetail:
    parsed = dict(resume.parsed_data or {})
    parsed.pop("raw_text", None)  # large and not needed by the screen
    return ResumeDetail(
        **resume_summary(resume).model_dump(),
        parsed_data=parsed,
        analysis=analysis_out(_newest(resume)),
    )
