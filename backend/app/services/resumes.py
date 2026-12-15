"""Business rules for resumes: version numbers, saving verified data, scoring.

The API routes (app/api/routes/resumes.py) call these functions; the parsing and
scoring logic itself lives in the app/resume package.
"""

from decimal import Decimal

from sqlalchemy.orm import Session

from app.models import Certification, Experience, Project, Resume, ResumeAnalysis, StudentProfile
from app.resume.scoring import feedback_summary, score_resume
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


def apply_verified_resume(db: Session, student: StudentProfile, data: VerifiedResume) -> ProfileChanges:
    """Copy the verified resume into the profile tables (DFD step 3.9).

    Nothing already in the profile is deleted or overwritten: new skills, projects,
    experience and certifications are *added*, skipping ones that are already there
    (same name, ignoring case). CGPA and graduation year are only filled in when
    they are empty, because the placement cell verifies those.
    """
    # Skills: existing + new, normalised to canonical names.
    before = {s.skill_id for s in student.skills}
    current_names = [s.canonical_name for s in student.skills]
    student.skills = get_or_create_skills(db, current_names + data.skills)
    db.flush()  # gives new skills their ids
    skills_added = sum(1 for s in student.skills if s.skill_id not in before)

    projects_added = 0
    for item in data.projects:
        if any(_same(p.title, item.title) for p in student.projects):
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
