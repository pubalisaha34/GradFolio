"""Skill-gap roadmap: what to learn or build next for a target job or career domain.

A roadmap is a short list of milestones, most useful first. Each milestone holds items
(a skill to learn, a related skill to turn into a direct match, or a factor such as
projects or experience to strengthen), with suggested learning topics and a small
project idea taken from learning_paths.json.

Points estimates
----------------
For a job, a missing skill is worth exactly what it would add to the skills component
if the student showed it, with everything else unchanged:

    skill points = credit gained / total skill credit x (most points skills can add)

where a required skill has credit 1, a preferred one `preferred_weight`, and a related
(partial) skill already earns `partial_credit` of its credit. For the other factors,
and for domains, the estimate is the points the factor leaves unused today, so it is an
upper bound ("up to").

The roadmap only looks at the student's own profile against the target. It never
compares the student with other students.
"""

import json
from functools import lru_cache
from pathlib import Path

from app.insights.explain import factor_breakdown
from app.resume.skills import category_of

PATHS_FILE = Path(__file__).with_name("learning_paths.json")

DISCLAIMER = (
    "These are general study and project ideas from a fixed list, not a guarantee of selection. "
    "Point estimates assume the rest of your profile stays the same. "
    "This plan only looks at your own profile; it does not compare you with other students."
)

# Non-skill factors shown in a job roadmap when they leave at least this many points.
FACTOR_MIN_POINTS = 2.0
# Domain competencies shown when more evidence could add at least this many points.
COMPETENCY_MIN_POINTS = 1.0
MAX_DOMAIN_MILESTONES = 5


@lru_cache
def load_paths(path: str | None = None) -> dict:
    with open(path or PATHS_FILE, encoding="utf-8") as file:
        data = json.load(file)
    for key in ("skills", "categories", "competencies"):
        if key not in data:
            raise ValueError(f"learning_paths.json has no '{key}'")
    if "default" not in data["categories"]:
        raise ValueError("learning_paths.json needs a 'default' entry under 'categories'")
    return data


def learning_path(skill: str, paths: dict | None = None) -> dict:
    """Topics and a project idea for one skill: hand-written if we have it, else from its category."""
    paths = paths or load_paths()
    entry = paths["skills"].get(skill)
    if entry is None:
        # Case-insensitive lookup, so "postgresql" still finds "PostgreSQL".
        entry = next((v for k, v in paths["skills"].items() if k.lower() == skill.lower()), None)
    if entry is not None:
        return {"topics": list(entry["topics"]), "project": entry["project"], "curated": True}
    template = paths["categories"].get(category_of(skill) or "", paths["categories"]["default"])
    return {
        "topics": [t.replace("{skill}", skill) for t in template["topics"]],
        "project": template["project"].replace("{skill}", skill),
        "curated": False,
    }


def _skill_item(name: str, *, status: str, kind: str | None, points: float, note: str, paths: dict) -> dict:
    path = learning_path(name, paths)
    return {
        "name": name, "kind": "skill", "status": status, "requirement": kind,
        "points": round(points, 1), "note": note, "topics": path["topics"], "project": path["project"],
    }


def _milestone(title: str, why: str, items: list[dict], *, tip: str | None = None) -> dict:
    items = sorted(items, key=lambda i: i["points"], reverse=True)
    return {"title": title, "why": why, "tip": tip, "items": items,
            "points": round(sum(i["points"] for i in items), 1)}


# --- Job roadmap ---------------------------------------------------------------


def job_roadmap(
    *,
    score: float | None,
    eligible: bool,
    ineligibility_reasons: list[str],
    matched: list[dict],
    partial: list[dict],
    missing: list[dict],
    components: list[dict],
    required_skills: list[str],
    preferred_certifications: list[str],
    skills_config: dict,
    paths: dict | None = None,
) -> dict:
    """Milestones that would raise this student's match for one job, most useful first.

    `matched`, `partial`, `missing` and `components` are the match engine's output
    (MatchOutcome); `skills_config` is the "skills" block of match_weights.json.
    """
    paths = paths or load_paths()
    factors = {f["id"]: f for f in factor_breakdown(components)}
    pc, pw = skills_config["partial_credit"], skills_config["preferred_weight"]

    def credit(kind: str) -> float:
        return 1.0 if kind == "required" else pw

    total_credit = sum(credit(s["type"]) for s in matched + partial + missing)
    skill_max = factors.get("skills", {}).get("max_points", 0.0)

    def skill_points(kind: str, already: float) -> float:
        if not total_credit:
            return 0.0
        return credit(kind) * (1 - already) / total_credit * skill_max

    milestones = []

    required_missing = [s for s in missing if s["type"] == "required"]
    if required_missing:
        milestones.append(_milestone(
            "Learn the required skills you have not shown yet",
            "The recruiter lists these as required. Each one you learn and show in your profile or a project counts in full.",
            [_skill_item(s["skill"], status="missing", kind="required", points=skill_points("required", 0), paths=paths,
                         note="If you already know it, add it to your skills or to a project's tech stack.")
             for s in required_missing],
        ))

    if partial:
        milestones.append(_milestone(
            "Turn related skills into direct matches",
            "You show a related skill, which already earns part of the credit. Showing the exact skill earns the rest.",
            [_skill_item(s["skill"], status="partial", kind=s["type"], points=skill_points(s["type"], pc), paths=paths,
                         note=f"{s['reason']}. Build on what you know from {s['related_skill']}.")
             for s in partial],
        ))

    preferred_missing = [s for s in missing if s["type"] == "preferred"]
    if preferred_missing:
        milestones.append(_milestone(
            "Pick up the nice-to-have skills",
            "These are preferred, not required, so each counts for less, but they help you stand out for this role.",
            [_skill_item(s["skill"], status="missing", kind="preferred", points=skill_points("preferred", 0), paths=paths,
                         note="Optional for this job.")
             for s in preferred_missing],
        ))

    factor_items = _factor_items(factors, required_skills, missing, preferred_certifications)
    if factor_items:
        milestones.append(_milestone(
            "Strengthen the rest of your profile",
            "Skills are only part of the match. These factors leave points unused today.",
            factor_items,
        ))

    for number, milestone in enumerate(milestones, start=1):
        milestone["step"] = number

    gain = sum(m["points"] for m in milestones)
    return {
        "score": score if eligible else None,
        "potential_score": round(min(100.0, (score or 0) + gain), 1) if eligible and score is not None else None,
        "eligible": eligible,
        "blockers": ineligibility_reasons,
        "strengths": [s["skill"] for s in matched],
        "milestones": milestones,
        "disclaimer": DISCLAIMER,
    }


def _factor_items(factors: dict, required_skills: list[str], missing: list[dict], certifications: list[str]) -> list[dict]:
    """Projects, experience, certifications and resume quality, when they leave points unused."""
    items = []

    def add(factor_id: str, name: str, note: str, topics: list[str], project: str | None) -> None:
        factor = factors.get(factor_id)
        if factor and factor["applies"] and factor["missed_points"] >= FACTOR_MIN_POINTS:
            items.append({"name": name, "kind": "factor", "status": "improve", "requirement": None,
                          "points": factor["missed_points"], "note": f"{note} Now: {factor['detail']}.",
                          "topics": topics, "project": project})

    focus = [s["skill"] for s in missing if s["type"] == "required"][:3] or required_skills[:3]
    focus_text = ", ".join(focus) if focus else "the skills in the job description"
    add("projects", "A project close to this job",
        "Projects that use the job's skills and do similar work raise this factor.",
        ["Read the job description and pick one problem it mentions",
         "Use the required skills in the tech stack", "Describe what you built and the result in numbers"],
        f"A small project built with {focus_text}, listed in your profile with its tech stack.")
    add("experience", "Internship or longer project experience",
        "Internships, part-time roles and long projects in this area count towards experience.",
        ["Apply for internships in this area through the placement cell",
         "Open-source contributions or a freelance project also count"],
        None)
    add("certifications", "Certifications the job values" if certifications else "A related certification",
        (f"The recruiter mentions: {', '.join(certifications)}." if certifications
         else "A certification related to this job adds evidence."),
        ["Prefer certifications with a free tier or student discount"],
        None)
    add("resume_quality", "Resume quality",
        "A clearer resume raises this factor. Resume analysis lists exactly what to fix.",
        ["Use action verbs and numbers in bullets", "Keep standard section headings", "Verify your parsed resume"],
        None)
    return items


# --- Domain roadmap ------------------------------------------------------------


def domain_roadmap(domain: dict, paths: dict | None = None) -> dict:
    """Milestones for one career domain, from its readiness result (app/domains/engine.py).

    One milestone per competency that lacks evidence, ordered by how many readiness
    points full evidence would add (weight x (1 - evidence score) x 100).
    """
    paths = paths or load_paths()
    ranked = sorted(domain["competencies"], key=lambda c: c["weight"] * (1 - c["evidence_score"]), reverse=True)
    milestones = []
    for comp in ranked:
        points = round(comp["weight"] * (1 - comp["evidence_score"]) * 100, 1)
        if points < COMPETENCY_MIN_POINTS:
            continue
        found = sorted({m for e in comp["evidence"] for m in e["matched"]})
        if found:
            why = f"Evidence so far ({round(comp['evidence_score'] * 100)}% of the target): {', '.join(found[:5])}."
        else:
            why = "No evidence for this yet in your profile or resume."

        items = []
        curated = paths["competencies"].get(comp["key"])
        if not found and comp["missing_skills"]:
            # Nothing yet: suggest the first two skills of the competency to learn.
            share = points / min(2, len(comp["missing_skills"]))
            items = [_skill_item(s, status="missing", kind=None, points=share, paths=paths,
                                 note=f"One of the skills that counts for {comp['name'].lower()}.")
                     for s in comp["missing_skills"][:2]]
        elif curated:
            items = [{"name": comp["name"], "kind": "competency", "status": "missing" if not found else "improve",
                      "requirement": None, "points": points, "note": comp.get("next_step") or "",
                      "topics": list(curated["topics"]), "project": curated["project"]}]
        else:
            # Some evidence already: deepen it rather than start a new skill.
            base = learning_path(found[0], paths) if found else {"topics": [], "project": None}
            items = [{"name": f"More evidence for {comp['name'].lower()}", "kind": "competency", "status": "improve",
                      "requirement": None, "points": points, "note": comp.get("next_step") or "",
                      "topics": base["topics"], "project": base["project"]}]
        milestones.append(_milestone(comp["name"], why, items, tip=comp.get("next_step")))
        if len(milestones) == MAX_DOMAIN_MILESTONES:
            break

    for number, milestone in enumerate(milestones, start=1):
        milestone["step"] = number

    strengths = sorted({m for c in domain["competencies"] for e in c["evidence"] for m in e["matched"]})
    gain = sum(m["points"] for m in milestones)
    return {
        "score": domain["score"],
        "potential_score": round(min(100.0, domain["score"] + gain), 1),
        "eligible": True,
        "blockers": [],
        "strengths": strengths,
        "milestones": milestones,
        "disclaimer": DISCLAIMER,
    }
