"""Turning free-text skill names into rows of the shared skill taxonomy."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Skill


def get_or_create_skills(db: Session, names: list[str]) -> list[Skill]:
    """Find each skill by name (ignoring case and extra spaces), creating it if new.

    Duplicates in the input are removed. Proper normalisation with aliases
    (e.g. "JS" -> "JavaScript") is part of resume parsing (module 3).
    """
    skills: list[Skill] = []
    seen: set[str] = set()
    for raw_name in names:
        name = " ".join(raw_name.split())
        key = name.lower()
        if not name or key in seen:
            continue
        seen.add(key)

        skill = db.scalar(select(Skill).where(func.lower(Skill.canonical_name) == key))
        if skill is None:
            skill = Skill(canonical_name=name)
            db.add(skill)
        skills.append(skill)
    return skills
