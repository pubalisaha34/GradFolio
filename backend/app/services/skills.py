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
        name = name[:100]  # the column holds at most 100 characters
        key = name.lower()
        if not name or key in seen:
            continue
        seen.add(key)

        skill = db.scalar(select(Skill).where(func.lower(Skill.canonical_name) == key))
        if skill is None:
            # A skill created earlier in this same request is not in the database yet
            # (the session does not auto-flush), so look among the pending new objects too.
            # Without this, "Rust" in two project tech stacks would be created twice.
            skill = next(
                (obj for obj in db.new if isinstance(obj, Skill) and obj.canonical_name.lower() == key),
                None,
            )
        if skill is None:
            skill = Skill(canonical_name=name, category=category_of(name))
            db.add(skill)
        skills.append(skill)
    return skills
