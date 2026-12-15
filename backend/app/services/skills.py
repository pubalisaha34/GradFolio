"""Turning free-text skill names into rows of the shared skill taxonomy."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Skill
from app.resume.skills import category_of, normalise_skill


def get_or_create_skills(db: Session, names: list[str]) -> list[Skill]:
    """Find each skill by name (ignoring case and extra spaces), creating it if new.

    Known spellings are first mapped to one canonical name using the skill
    dictionary in app/resume/skills.py, so "JS", "javascript" and "JavaScript"
    all become the same "JavaScript" skill. Duplicates in the input are removed.
    """
    skills: list[Skill] = []
    seen: set[str] = set()
    for raw_name in names:
        name, _known = normalise_skill(raw_name)
        key = name.lower()
        if not name or key in seen:
            continue
        seen.add(key)

        skill = db.scalar(select(Skill).where(func.lower(Skill.canonical_name) == key))
        if skill is None:
            skill = Skill(canonical_name=name[:100], category=category_of(name))
            db.add(skill)
        skills.append(skill)
    return skills
