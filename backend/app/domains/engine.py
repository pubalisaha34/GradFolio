"""Module 5: the Domain Readiness assessment (report section 4.8).

IMPORTANT: a readiness score is GradFolio's own indicator of how much *documented
evidence* the profile and resume hold for a career domain. It is not a measure of a
student's real competence: someone can be very good at something they have not written
down. The API response and every screen that shows a score carry DISCLAIMER.

How a score is worked out (report section 4.8.2):

1. Each domain (e.g. Software Engineering) has competency categories with weights that
   add up to 1, read from frameworks.json (or DOMAIN_FRAMEWORKS_PATH).
2. For each competency we collect evidence: every listed skill, project, internship /
   experience, certification and achievement that mentions one of the competency's
   skills or keywords. Stronger evidence gets more points (a skill used in an
   internship counts more than a skill that is only listed). Listed skills count once.
3. The points P are capped at a saturation value, so one competency cannot dominate:
   e = min(1, P / P_sat).
4. Readiness R = 100 x sum(weight x e) over the domain's competencies.

This file has no database code: it takes a plain `Evidence` object (built from the
profile in app/domains/evidence.py) and a framework config, so it is easy to test.
"""

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings
from app.resume.skills import AMBIGUOUS, SKILLS

DEFAULT_FRAMEWORKS_FILE = Path(__file__).with_name("frameworks.json")

DISCLAIMER = (
    "Readiness scores are indicative platform indicators based only on the evidence documented "
    "in your profile and resume (skills, projects, experience, certifications, achievements). "
    "They are not a measure of your actual competence: you may be skilled in things you have not documented yet."
)

SOURCES = ("skills", "projects", "experience", "certifications", "achievements")


# --- The student's evidence (input) ------------------------------------------


@dataclass
class EvidenceItem:
    """One project, experience entry, certification or achievement."""

    source: str  # one of SOURCES except "skills"
    label: str  # what the student sees, e.g. the project title
    text: str  # all the text we search for keywords
    skills: list[str] = field(default_factory=list)  # structured skills (canonical names), e.g. a project's tech stack


@dataclass
class Evidence:
    """Everything documented about a student that can count as evidence."""

    listed_skills: list[str] = field(default_factory=list)  # canonical names from the skills section
    items: list[EvidenceItem] = field(default_factory=list)


# --- Framework configuration -------------------------------------------------


@lru_cache
def load_frameworks(path: str | None = None) -> dict:
    """Read and check the frameworks file. With no path, use DOMAIN_FRAMEWORKS_PATH or the default."""
    chosen = path or get_settings().domain_frameworks_path or DEFAULT_FRAMEWORKS_FILE
    with open(chosen, encoding="utf-8") as file:
        config = json.load(file)
    validate_frameworks(config)
    return config


def validate_frameworks(config: dict) -> None:
    """Raise ValueError with a clear message if the config cannot be used."""
    for key in ("version", "evidence_points", "saturation_points", "thresholds", "levels", "domains"):
        if key not in config:
            raise ValueError(f"Domain frameworks config has no '{key}'")
    slugs = set()
    for domain in config["domains"]:
        if domain["slug"] in slugs:
            raise ValueError(f"Domain '{domain['slug']}' appears twice")
        slugs.add(domain["slug"])
        total = sum(c["weight"] for c in domain["competencies"])
        if abs(total - 1) > 0.001:
            raise ValueError(f"Weights of domain '{domain['slug']}' add up to {total:.3f}, not 1")
        for competency in domain["competencies"]:
            for source in competency.get("sources", SOURCES):
                if source not in SOURCES:
                    raise ValueError(f"Unknown evidence source '{source}' in {domain['slug']}/{competency['key']}")


# --- Matching text against skills and keywords --------------------------------


def _spellings(skill: str) -> list[str]:
    """The ways a skill may be written in free text ("React" -> react, react.js, reactjs, ...).

    Short or ambiguous spellings ("C", "R", "Go", "rest") are left out: in a sentence they
    are usually ordinary words. Those skills still count when listed or in a tech stack.
    """
    _category, aliases = SKILLS.get(skill, (None, []))
    spellings = [skill.lower(), *aliases]
    return [s for s in spellings if len(s) >= 3 and s not in AMBIGUOUS]


@lru_cache(maxsize=4096)
def _pattern(phrase: str) -> re.Pattern:
    # Whole words only: "api" must not match "rapid". Lookarounds instead of \b so that
    # phrases ending in symbols ("c++", "ci/cd", "security+") still work.
    return re.compile(r"(?<![\w])" + re.escape(phrase.lower()) + r"(?![\w])")


def _found_in_text(text: str, phrases: list[str]) -> list[str]:
    lowered = text.lower()
    return [p for p in phrases if _pattern(p).search(lowered)]


def _matches(item: EvidenceItem, skills: list[str], keywords: list[str]) -> list[str]:
    """Skills and keywords of a competency that this piece of evidence shows."""
    found: list[str] = []
    structured = {s.lower() for s in item.skills}
    for skill in skills:
        if skill.lower() in structured or _found_in_text(item.text, _spellings(skill)):
            found.append(skill)
    for keyword in keywords:
        if keyword not in (f.lower() for f in found) and _found_in_text(item.text, [keyword]):
            found.append(keyword)
    return found


# --- Scoring -----------------------------------------------------------------


def _level(score: float, config: dict) -> str:
    for band in sorted(config["levels"], key=lambda b: b["min"], reverse=True):
        if score >= band["min"]:
            return band["label"]
    return config["levels"][-1]["label"]


def score_competency(competency: dict, evidence: Evidence, config: dict) -> dict:
    """Points, evidence score e (0 to 1) and the evidence found for one competency."""
    points_per = config["evidence_points"]
    sources = competency.get("sources", SOURCES)
    skills = competency.get("skills", [])
    keywords = [k.lower() for k in competency.get("keywords", [])]
    found: list[dict] = []
    points = 0.0

    # Listed skills: one award per competency, however many match (report Table 51).
    if "skills" in sources:
        wanted = {s.lower() for s in skills} | set(keywords)
        listed = [s for s in evidence.listed_skills if s.lower() in wanted]
        if listed:
            points += points_per["skills"]
            found.append({"source": "skills", "label": "Skills section", "matched": listed,
                          "points": points_per["skills"]})

    # Every project, experience entry, certification and achievement that shows it.
    for item in evidence.items:
        if item.source not in sources:
            continue
        matched = _matches(item, skills, keywords)
        if matched:
            points += points_per[item.source]
            found.append({"source": item.source, "label": item.label, "matched": matched,
                          "points": points_per[item.source]})

    value = min(1.0, points / config["saturation_points"])
    shown = {m.lower() for f in found for m in f["matched"]}
    return {
        "key": competency["key"],
        "name": competency["name"],
        "weight": competency["weight"],
        "points": points,
        "evidence_score": round(value, 3),
        "evidence": found,
        # Skills of this competency with no evidence yet: ideas for what to learn or document.
        "missing_skills": [s for s in skills if s.lower() not in shown][:5],
        "next_step": competency.get("next_step"),
    }


def assess_domain(domain: dict, evidence: Evidence, config: dict) -> dict:
    """The readiness result for one domain: score, breakdown, strengths, gaps, next steps."""
    competencies = [score_competency(c, evidence, config) for c in domain["competencies"]]
    score = round(100 * sum(c["weight"] * c["evidence_score"] for c in competencies), 1)
    thresholds = config["thresholds"]
    strengths = [c["name"] for c in competencies if c["evidence_score"] >= thresholds["strength"]]
    gaps = [c["name"] for c in competencies if c["evidence_score"] < thresholds["gap"]]

    # Next steps: the competencies where more evidence would raise the score most.
    by_impact = sorted(competencies, key=lambda c: c["weight"] * (1 - c["evidence_score"]), reverse=True)
    next_steps = [c["next_step"] for c in by_impact if c["evidence_score"] < 1 and c["next_step"]][:3]

    return {
        "slug": domain["slug"],
        "name": domain["name"],
        "description": domain.get("description", ""),
        "score": score,
        "level": _level(score, config),
        "competencies": competencies,
        "strengths": strengths,
        "gaps": gaps,
        "next_steps": next_steps,
    }


def assess_all(evidence: Evidence, config: dict | None = None) -> dict:
    """Readiness for every configured domain, highest score first."""
    config = config or load_frameworks()
    domains = [assess_domain(d, evidence, config) for d in config["domains"]]
    domains.sort(key=lambda d: d["score"], reverse=True)
    return {"config_version": config["version"], "disclaimer": DISCLAIMER, "domains": domains}
