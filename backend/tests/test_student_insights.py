"""Why this job matches (factor contributions) and the skill-gap roadmap."""

import pytest

from app.domains.engine import Evidence, EvidenceItem, assess_all, load_frameworks
from app.insights.explain import factor_breakdown, why_this_job_matches
from app.insights.roadmap import domain_roadmap, job_roadmap, learning_path, load_paths
from app.models import JobStatus
from app.resume.skills import SKILLS
from tests.conftest import create_user, login
from tests.test_jobs_api import post_job, recruiter, student  # noqa: F401  (fixtures)

COMPONENTS = [
    {"id": "skills", "label": "Skills", "weight": 30, "applies": True, "score": 75.0, "contribution": 22.5, "detail": "3 matched"},
    {"id": "projects", "label": "Projects", "weight": 20, "applies": True, "score": 20.0, "contribution": 4.0, "detail": "weak"},
    {"id": "experience", "label": "Experience", "weight": 15, "applies": True, "score": 0.0, "contribution": 0.0, "detail": "none"},
    {"id": "education", "label": "Education (CGPA)", "weight": 15, "applies": True, "score": 82.0, "contribution": 12.3, "detail": "CGPA 8.2"},
    {"id": "certifications", "label": "Certifications", "weight": 10, "applies": True, "score": 0.0, "contribution": 0.0, "detail": "none"},
    {"id": "resume_quality", "label": "Resume quality", "weight": 10, "applies": True, "score": 60.0, "contribution": 6.0, "detail": "60"},
]
SKILLS_CONFIG = {"partial_credit": 0.5, "preferred_weight": 0.5}

# Words that would mean students are being compared with each other.
COMPARISON_WORDS = ("rank", "percentile", "other students", "classmates", "peers", "top ")


def _no_comparison(payload) -> None:
    text = str(payload).lower()
    text = text.replace("does not compare you with other students", "")  # the disclaimer itself
    for word in COMPARISON_WORDS:
        assert word not in text, f"'{word}' found in a student insight"


# --- Why this job matches -------------------------------------------------------


def test_factor_points_add_up_to_the_score_and_show_what_is_missed():
    factors = factor_breakdown(COMPONENTS)
    assert [f["id"] for f in factors] == [c["id"] for c in COMPONENTS]
    assert sum(f["max_points"] for f in factors) == pytest.approx(100, abs=0.2)
    assert sum(f["points"] for f in factors) == pytest.approx(44.8, abs=0.2)
    skills = factors[0]
    assert skills["max_points"] == 30 and skills["points"] == 22.5 and skills["missed_points"] == 7.5


def test_factor_that_does_not_apply_gets_no_points_and_others_share_its_weight():
    components = [dict(c) for c in COMPONENTS]
    components[0].update(applies=False, score=None, contribution=0.0)
    factors = factor_breakdown(components)
    assert factors[0]["applies"] is False and factors[0]["max_points"] == 0
    assert factors[1]["max_points"] == pytest.approx(20 / 70 * 100, abs=0.1)
    assert sum(f["max_points"] for f in factors) == pytest.approx(100, abs=0.2)


def test_summary_names_the_strongest_factors_and_the_biggest_gaps():
    why = why_this_job_matches(COMPONENTS)
    assert why["headline"] == "Skills and Education (CGPA) do the most for this match."
    assert why["strengths"][0].startswith("Skills: +22.5 of 30 points")
    # Projects leave 16 points, experience 15: the two biggest gaps, biggest first.
    assert why["gaps"][0].startswith("Projects: 16 of 20 points still open")
    assert why["gaps"][1].startswith("Experience: 15 of 15")
    _no_comparison(why)


def test_summary_when_nothing_is_strong():
    weak = [dict(c, score=10.0, contribution=c["weight"] * 0.1) for c in COMPONENTS]
    why = why_this_job_matches(weak)
    assert why["strengths"] == []
    assert why["headline"].startswith("No single factor is strong")


# --- Learning paths -------------------------------------------------------------


def test_curated_and_category_learning_paths():
    react = learning_path("React")
    assert react["curated"] and react["topics"] and "React" in react["project"]
    assert learning_path("postgresql")["curated"]  # case-insensitive
    svelte = learning_path("Svelte")  # a framework without a hand-written entry
    assert not svelte["curated"] and "Svelte" in svelte["project"]
    unknown = learning_path("Quantum Basket Weaving")
    assert "Quantum Basket Weaving" in unknown["topics"][0]


def test_every_curated_skill_is_a_known_skill():
    """Keys must be canonical names, or the hand-written advice would never be used."""
    unknown = [name for name in load_paths()["skills"] if name not in SKILLS]
    assert unknown == []


def test_every_curated_competency_exists_in_the_frameworks():
    keys = {c["key"] for d in load_frameworks()["domains"] for c in d["competencies"]}
    assert set(load_paths()["competencies"]) <= keys


# --- Job roadmap ----------------------------------------------------------------


def _job_plan(**overrides):
    args = dict(
        score=44.8, eligible=True, ineligibility_reasons=[],
        matched=[{"skill": "Python", "type": "required"}],
        partial=[{"skill": "Django", "type": "required", "related_skill": "Flask", "reason": "Flask is a related skill"}],
        missing=[{"skill": "PostgreSQL", "type": "required"}, {"skill": "Docker", "type": "preferred"}],
        components=COMPONENTS, required_skills=["Python", "Django", "PostgreSQL"],
        preferred_certifications=["AWS Cloud Practitioner"], skills_config=SKILLS_CONFIG,
    )
    args.update(overrides)
    return job_roadmap(**args)


def test_job_roadmap_orders_milestones_and_estimates_points_per_skill():
    plan = _job_plan()
    titles = [m["title"] for m in plan["milestones"]]
    assert titles == [
        "Learn the required skills you have not shown yet",
        "Turn related skills into direct matches",
        "Pick up the nice-to-have skills",
        "Strengthen the rest of your profile",
    ]
    assert [m["step"] for m in plan["milestones"]] == [1, 2, 3, 4]
    # Skill credit: 3 required (1 each) + 1 preferred (0.5) = 3.5; skills can add 30 points.
    postgres = plan["milestones"][0]["items"][0]
    assert postgres["name"] == "PostgreSQL" and postgres["points"] == pytest.approx(30 / 3.5, abs=0.1)
    assert postgres["topics"] and postgres["project"]
    django = plan["milestones"][1]["items"][0]
    assert django["status"] == "partial" and django["points"] == pytest.approx(0.5 * 30 / 3.5, abs=0.1)
    assert "Flask" in django["note"]
    docker = plan["milestones"][2]["items"][0]
    assert docker["requirement"] == "preferred" and docker["points"] == pytest.approx(0.5 * 30 / 3.5, abs=0.1)
    # Learning every skill earns all the skill credit not earned today (1.5 of 3.5).
    skill_points = sum(m["points"] for m in plan["milestones"][:3])
    assert skill_points == pytest.approx(30 * (1 - 1.5 / 3.5), abs=0.2)
    assert plan["potential_score"] <= 100 and plan["potential_score"] > plan["score"]
    _no_comparison(plan)


def test_job_roadmap_suggests_profile_factors_that_leave_points():
    factors = {i["name"]: i for i in _job_plan()["milestones"][-1]["items"]}
    assert set(factors) == {"A project close to this job", "Internship or longer project experience",
                            "Certifications the job values", "Resume quality"}
    assert "PostgreSQL" in factors["A project close to this job"]["project"]
    assert "AWS Cloud Practitioner" in factors["Certifications the job values"]["note"]
    # The biggest gap comes first.
    names = [i["name"] for i in _job_plan()["milestones"][-1]["items"]]
    assert names[0] == "A project close to this job"


def test_job_roadmap_for_an_ineligible_student_keeps_the_skill_gaps():
    plan = _job_plan(eligible=False, ineligibility_reasons=["CGPA 6.5 is below the minimum 7.0"])
    assert plan["score"] is None and plan["potential_score"] is None
    assert plan["blockers"] == ["CGPA 6.5 is below the minimum 7.0"]
    assert plan["milestones"]


def test_job_roadmap_with_everything_matched_is_short():
    full = [dict(c, score=100.0, contribution=c["weight"]) for c in COMPONENTS]
    plan = _job_plan(partial=[], missing=[], components=full)
    assert plan["milestones"] == []
    assert plan["potential_score"] == plan["score"]


# --- Domain roadmap -------------------------------------------------------------


def _domain(slug: str, evidence: Evidence) -> dict:
    return next(d for d in assess_all(evidence)["domains"] if d["slug"] == slug)


def test_domain_roadmap_starts_with_the_competency_worth_most():
    evidence = Evidence(listed_skills=["Python"], items=[
        EvidenceItem(source="projects", label="Notes API", text="REST API with Flask", skills=["Flask", "Python"]),
    ])
    domain = _domain("software-engineering", evidence)
    plan = domain_roadmap(domain)
    points = [m["points"] for m in plan["milestones"]]
    assert points == sorted(points, reverse=True)
    # Data Structures and Algorithms has the largest weight (0.25) and no evidence.
    first = plan["milestones"][0]
    assert first["title"] == "Data Structures and Algorithms" and first["points"] == 25.0
    assert first["items"][0]["name"] == "Data Structures and Algorithms" and first["items"][0]["topics"]
    assert "Python" in plan["strengths"] and "Flask" in plan["strengths"]
    assert len(plan["milestones"]) <= 5
    _no_comparison(plan)


def test_domain_roadmap_uses_curated_advice_for_knowledge_competencies():
    plan = domain_roadmap(_domain("ai-ml", Evidence()))
    by_title = {m["title"]: m for m in plan["milestones"]}
    maths = by_title["Mathematics and statistics"]["items"][0]
    assert maths["kind"] == "competency" and "gradient descent" in maths["project"]


# --- API ------------------------------------------------------------------------


def test_job_list_and_detail_explain_each_factor(client, recruiter, student):  # noqa: F811
    job = post_job(client)
    headers = login(client, "riya@test.dev")
    card = client.get("/api/jobs", headers=headers).json()[0]
    assert {f["id"] for f in card["factors"]} == {"skills", "projects", "experience", "education",
                                                  "certifications", "resume_quality"}
    assert sum(f["points"] for f in card["factors"]) == pytest.approx(float(card["match_score"]), abs=0.5)

    detail = client.get(f"/api/jobs/{job['job_id']}", headers=headers).json()
    why = detail["why_match"]
    assert why["headline"] and len(why["factors"]) == 6
    _no_comparison(why)


def test_ineligible_job_has_no_factor_bars(client, recruiter, student):  # noqa: F811
    job = post_job(client, min_cgpa="9.5")
    headers = login(client, "riya@test.dev")
    assert client.get("/api/jobs", headers=headers).json()[0]["factors"] == []
    assert client.get(f"/api/jobs/{job['job_id']}", headers=headers).json()["why_match"] is None


def test_roadmap_targets_and_job_roadmap(client, recruiter, student):  # noqa: F811
    job = post_job(client)
    post_job(client, title="Draft role", status="draft")
    headers = login(client, "riya@test.dev")

    targets = client.get("/api/roadmap/targets", headers=headers).json()
    assert [j["title"] for j in targets["jobs"]] == ["Backend Developer"]
    assert len(targets["domains"]) == 9

    plan = client.get(f"/api/roadmap/jobs/{job['job_id']}", headers=headers).json()
    assert plan["target_type"] == "job" and plan["target_detail"] == "Acme"
    missing = {i["name"] for m in plan["milestones"] for i in m["items"] if i["kind"] == "skill"}
    # The student shows Flask, PostgreSQL and Docker (project tech stack) but not Django.
    assert "Django" in missing and "PostgreSQL" not in missing
    _no_comparison(plan)


def test_job_roadmap_hides_draft_jobs(client, recruiter, student):  # noqa: F811
    draft = post_job(client, status="draft")
    assert draft["status"] == JobStatus.DRAFT.value
    headers = login(client, "riya@test.dev")
    assert client.get(f"/api/roadmap/jobs/{draft['job_id']}", headers=headers).status_code == 404


def test_domain_roadmap_api(client, student):  # noqa: F811
    headers = login(client, "riya@test.dev")
    plan = client.get("/api/roadmap/domains/web-development", headers=headers).json()
    assert plan["target_type"] == "domain" and plan["target_name"] == "Web Development"
    assert plan["milestones"] and plan["disclaimer"]
    assert client.get("/api/roadmap/domains/astrology", headers=headers).status_code == 404


def test_roadmap_is_for_students_only(client, db, recruiter):  # noqa: F811
    from app.models import Role

    create_user(db, "tpo@test.dev", Role.PLACEMENT_CELL)
    for email in ("hr@acme.dev", "tpo@test.dev"):
        headers = login(client, email)
        assert client.get("/api/roadmap/targets", headers=headers).status_code == 403
        assert client.get("/api/roadmap/domains/devops", headers=headers).status_code == 403
