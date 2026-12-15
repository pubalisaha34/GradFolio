"""Collect a student's documented evidence for the Domain Readiness engine.

Evidence comes from the verified profile (skills, projects, experience, certifications,
achievements). The newest verified resume adds the text of internship descriptions,
which the experiences table does not store.
"""

from app.domains.engine import Evidence, EvidenceItem
from app.models import Resume, StudentProfile
from app.resume.skills import normalise_skill


def _join(*parts: str | None) -> str:
    return " \n".join(p for p in parts if p)


def latest_verified_resume(student: StudentProfile) -> Resume | None:
    """The newest resume version the student has reviewed and saved, if any."""
    verified = [r for r in student.resumes if (r.parsed_data or {}).get("verified")]
    return max(verified, key=lambda r: r.version_no, default=None)


def collect_evidence(student: StudentProfile) -> tuple[Evidence, Resume | None]:
    """The student's evidence, and the resume version it used (None if no verified resume)."""
    resume = latest_verified_resume(student)
    verified = (resume.parsed_data or {}).get("verified", {}) if resume else {}

    # Experience descriptions from the verified resume, looked up by organisation name.
    descriptions = {
        (e.get("organization") or "").strip().lower(): e.get("description") or ""
        for e in verified.get("experience", [])
    }

    items: list[EvidenceItem] = []
    for project in student.projects:
        tech = [normalise_skill(t)[0] for t in (project.tech_stack or "").replace("|", ",").split(",") if t.strip()]
        items.append(EvidenceItem(
            source="projects",
            label=project.title,
            text=_join(project.title, project.description, project.tech_stack),
            skills=[s.canonical_name for s in project.skills] + tech,
        ))
    for experience in student.experiences:
        items.append(EvidenceItem(
            source="experience",
            label=f"{experience.role_title}, {experience.organization}",
            text=_join(experience.role_title, experience.organization,
                       descriptions.get(experience.organization.strip().lower())),
        ))
    for certification in student.certifications:
        items.append(EvidenceItem(
            source="certifications",
            label=certification.name,
            text=_join(certification.name, certification.issuer),
        ))
    for line in (student.achievements or "").splitlines():
        line = line.strip().lstrip("-• ").strip()
        if line:
            items.append(EvidenceItem(source="achievements", label=line, text=line))

    listed = [s.canonical_name for s in student.skills]
    return Evidence(listed_skills=listed, items=items), resume
