"""Step 6.3: compare the job's skills with the student's skills through the skill taxonomy.

Every skill name, on both sides, is first normalised to one canonical name with the
skill dictionary in app/resume/skills.py ("ReactJS", "react.js" -> "React"). Each skill
the job asks for then gets one of three outcomes:

| Outcome  | When                                                         | Credit          |
| -------- | ------------------------------------------------------------ | --------------- |
| matched  | the student has the same canonical skill (exact or alias)     | 1               |
| partial  | the student has a related skill: same family (Flask for       | partial_credit  |
|          | Django), or one that implies it (React implies JavaScript)    | (0.5 default)   |
| missing  | nothing related                                               | 0               |

The related-skill data lives in skill_families.json so it can be edited without code.
"""

import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from app.resume.skills import normalise_skill

FAMILIES_FILE = Path(__file__).with_name("skill_families.json")


@lru_cache
def _relations() -> tuple[dict[str, set[str]], dict[str, set[str]]]:
    """(skill -> other skills in the same families, skill -> skills it implies), lower case."""
    with open(FAMILIES_FILE, encoding="utf-8") as file:
        data = json.load(file)
    family_peers: dict[str, set[str]] = {}
    for members in data["families"].values():
        lowered = {m.lower() for m in members}
        for member in lowered:
            family_peers.setdefault(member, set()).update(lowered - {member})
    implies = {skill.lower(): {s.lower() for s in implied} for skill, implied in data["implies"].items()}
    return family_peers, implies


def canonical(name: str) -> str:
    """The taxonomy's name for a skill ("reactjs" -> "React"); unknown skills keep their spelling."""
    return normalise_skill(name)[0]


@dataclass
class StudentSkill:
    """One skill the student has, and where we saw it (for the explanation)."""

    name: str  # canonical name
    source: str  # e.g. "profile skills" or "project 'Campus events app'"
    written_as: str | None = None  # the student's own spelling when it differs (alias match)


@dataclass
class SkillComparison:
    matched: list[dict] = field(default_factory=list)
    partial: list[dict] = field(default_factory=list)
    missing: list[dict] = field(default_factory=list)
    score: float | None = None  # 0 to 1; None when the job lists no skills


def compare_skills(
    required: list[str],
    preferred: list[str],
    student_skills: list[StudentSkill],
    *,
    partial_credit: float = 0.5,
    preferred_weight: float = 0.5,
) -> SkillComparison:
    """Match every job skill against the student's skills and work out the skill score (0 to 1)."""
    family_peers, implies = _relations()

    # Index the student's skills by lower-case canonical name (first source wins).
    have: dict[str, StudentSkill] = {}
    for skill in student_skills:
        have.setdefault(skill.name.lower(), skill)

    result = SkillComparison()
    earned = total = 0.0
    seen: set[str] = set()
    for kind, names, weight in (("required", required, 1.0), ("preferred", preferred, preferred_weight)):
        for raw in names:
            name = canonical(raw)
            key = name.lower()
            if not name or key in seen:
                continue
            seen.add(key)
            total += weight

            if key in have:
                found = have[key]
                how = "alias" if found.written_as and found.written_as.lower() != key else "exact"
                result.matched.append(
                    {"skill": name, "type": kind, "match": how, "source": found.source, "written_as": found.written_as}
                )
                earned += weight
                continue

            related = _find_related(key, have, family_peers, implies)
            if related:
                student_skill, reason = related
                result.partial.append(
                    {"skill": name, "type": kind, "related_skill": student_skill.name, "reason": reason,
                     "source": student_skill.source}
                )
                earned += weight * partial_credit
            else:
                result.missing.append({"skill": name, "type": kind})

    result.score = earned / total if total else None
    return result


def _find_related(key, have, family_peers, implies) -> tuple[StudentSkill, str] | None:
    """A student skill related to the job skill `key`, with a readable reason, or None."""
    for own_key, own in have.items():
        if key in implies.get(own_key, set()):
            return own, f"{own.name} uses {canonical(key)}"
    for own_key, own in have.items():
        if own_key in family_peers.get(key, set()):
            return own, f"{own.name} is a related skill"
    return None

