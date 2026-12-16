"""Recruiter decision support: "why this candidate matches", readiness for the job's
domain, the skills filter and the hiring funnel."""

from decimal import Decimal

import pytest

from app.models import (
    Application,
    ApplicationStatus,
    Company,
    Department,
    Job,
    JobMatchResult,
    JobRequirement,
    JobStatus,
    Offer,
    OfferStatus,
    RecruiterProfile,
    RequirementType,
    Role,
    Skill,
)
from app.services.recruiter_insights import (
    WhyInput,
    build_funnel,
    job_domain,
    matches_filter,
    skill_counts,
    why_matches,
)
from tests.conftest import create_user, login

# --- Pure logic ----------------------------------------------------------------


def why(**changes) -> dict:
    base = dict(
        first_name="Asha", is_eligible=True, match_score=Decimal("82.5"), rank=1, pool_size=3, percentile=100,
        required_matched=3, required_total=3, matched_skills=["Python", "SQL", "Django"], partial_skills=[],
        missing_skills=["Docker"], projects=["Campus events app"], cgpa=Decimal("8.6"), min_cgpa=Decimal("7.0"),
        readiness={"slug": "software-engineering", "name": "Software Engineering", "score": 72.0, "level": "Ready"},
        components=[
            {"id": "skills", "label": "Skills", "weight": 30, "score": 90.0, "detail": "3 matched"},
            {"id": "projects", "label": "Projects", "weight": 20, "score": 81.0, "detail": "1 of 2 relevant"},
            {"id": "experience", "label": "Experience", "weight": 15, "score": 20.0, "detail": "No internships"},
        ],
    )
    base.update(changes)
    return why_matches(WhyInput(**base))


def test_why_summary_and_reasons():
    result = why()
    assert result["summary"].startswith("Asha: Ranked 1 of 3, ahead of 100% of the other scored applicants")
    assert "strongest on skills (90) and projects (81)" in result["summary"]
    assert "Has all 3 required skills." in result["strengths"]
    assert "Relevant project: Campus events app." in result["strengths"]
    assert "CGPA 8.60 is well above the 7.00 minimum." in result["strengths"]
    assert "Software Engineering readiness 72 (Ready)." in result["strengths"]
    assert "Missing: Docker." in result["concerns"]
    assert any(c.startswith("Weak experience (20)") for c in result["concerns"])


def test_why_concerns_for_a_weak_fit():
    result = why(required_matched=1, required_total=4, cgpa=Decimal("7.1"),
                 readiness={"slug": "x", "name": "Cybersecurity", "score": 20.0, "level": "Beginning"})
    assert "Has only 1 of 4 required skills." in result["concerns"]
    assert "CGPA 7.10 is just above the 7.00 minimum." in result["concerns"]
    assert "Cybersecurity readiness 20 (Beginning)." in result["concerns"]


def test_why_for_ineligible_and_unscored():
    assert "eligibility" in why(is_eligible=False)["summary"]
    assert why(match_score=None)["summary"] == "Asha has no match score for this job yet."


def test_skills_filter_uses_taxonomy_and_name():
    skills = ["Python", "React", "SQL"]
    assert matches_filter(skills, "Asha Rao", ["python", "reactjs"], None)
    assert not matches_filter(skills, "Asha Rao", ["Docker"], None)
    assert matches_filter(skills, "Asha Rao", [], "rao")
    assert not matches_filter(skills, "Asha Rao", ["Python"], "bina")


def test_skill_counts_most_common_first():
    assert skill_counts([["Python", "SQL"], ["Python"], ["Java"]]) == [
        {"skill": "Python", "count": 2}, {"skill": "Java", "count": 1}, {"skill": "SQL", "count": 1},
    ]


def test_funnel_counts_and_conversion():
    # Stages reached: 0 = applied only (ineligible) ... 5 = offer accepted.
    funnel = build_funnel([0, 1, 1, 2, 3, 4, 5], withdrawn=1, rejected=2)
    counts = [(s["key"], s["count"], s["conversion"]) for s in funnel["stages"]]
    assert counts == [
        ("applied", 7, None), ("eligible", 6, 86), ("shortlisted", 4, 67),
        ("interviewing", 3, 75), ("selected", 2, 67), ("accepted", 1, 50),
    ]
    assert (funnel["withdrawn"], funnel["rejected"]) == (1, 2)
    assert build_funnel([], 0, 0)["stages"][1]["conversion"] == 0


def test_job_domain_from_skills():
    config = {"domains": [
        {"slug": "web", "name": "Web", "competencies": [{"skills": ["React", "CSS"]}]},
        {"slug": "data", "name": "Data", "competencies": [{"skills": ["Python", "SQL", "Pandas"]}]},
    ]}
    job = Job(title="Analyst")
    job.requirements = [JobRequirement(skill=Skill(canonical_name=n)) for n in ("Python", "SQL", "React")]
    assert job_domain(job, config)["slug"] == "data"
    assert job_domain(Job(title="Nothing"), config) is None


# --- API -------------------------------------------------------------------------


@pytest.fixture
def pool(db):
    """One job needing Python and SQL, four applicants at different hiring stages."""
    dept = Department(code="IT", name="Information Technology")
    acme = Company(name="Acme")
    recruiter = create_user(db, "hr@acme.dev", Role.RECRUITER)
    recruiter.recruiter_profile = RecruiterProfile(full_name="Acme HR", company=acme)
    python, sql, react = Skill(canonical_name="Python"), Skill(canonical_name="SQL"), Skill(canonical_name="React")
    job = Job(company=acme, title="Data Engineer", min_cgpa=Decimal("7.0"), status=JobStatus.OPEN)
    job.requirements = [
        JobRequirement(skill=python, requirement_type=RequirementType.REQUIRED),
        JobRequirement(skill=sql, requirement_type=RequirementType.REQUIRED),
    ]
    db.add_all([dept, job])
    db.commit()

    apps = {}
    for name, cgpa, score, skills, status in [
        ("Asha", "8.5", "88", [python, sql], ApplicationStatus.SELECTED),
        ("Bina", "8.0", "70", [python, react], ApplicationStatus.SHORTLISTED),
        ("Chand", "7.4", "61", [sql], ApplicationStatus.REJECTED),
        ("Dev", "6.0", None, [python], ApplicationStatus.APPLIED),  # below the CGPA rule
        ("Esha", "9.0", None, [python, sql], ApplicationStatus.WITHDRAWN),
    ]:
        student = create_user(db, f"{name.lower()}@test.dev", Role.STUDENT, name).student_profile
        student.cgpa, student.department, student.skills = Decimal(cgpa), dept, skills
        app = Application(job=job, student=student, status=status)
        if score:
            app.match = JobMatchResult(
                student_id=student.student_id, job_id=job.job_id, is_eligible=True, overall_score=Decimal(score),
                matched_skills=[{"skill": s.canonical_name, "type": "required"} for s in skills if s is not react],
                missing_skills=[{"skill": "SQL", "type": "required"}] if sql not in skills else [],
                explanation={
                    "components": [{"id": "skills", "label": "Skills", "weight": 30, "score": float(score)}],
                    "relevant_projects": [{"title": f"{name}'s pipeline", "relevance": 70}],
                },
            )
        db.add(app)
        apps[name] = app
    db.commit()
    apps["Asha"].offer = Offer(status=OfferStatus.ACCEPTED)
    db.commit()
    return {"job": job, "apps": apps}


def test_skills_filter_keeps_ranks(client, pool):
    headers = login(client, "hr@acme.dev")
    url = f"/api/recruiter/jobs/{pool['job'].job_id}/applicants"
    body = client.get(url, headers=headers).json()
    assert body["shown"] == body["total"] == 4
    assert body["skill_counts"][0] == {"skill": "Python", "count": 3}

    body = client.get(f"{url}?skill=python&skill=sql", headers=headers).json()
    assert [(a["full_name"], a["rank"]) for a in body["applicants"]] == [("Asha", 1)]
    body = client.get(f"{url}?skill=SQL", headers=headers).json()
    # Chand keeps rank 3 from the whole pool even though Bina is filtered out.
    assert [(a["full_name"], a["rank"]) for a in body["applicants"]] == [("Asha", 1), ("Chand", 3)]
    body = client.get(f"{url}?q=bin", headers=headers).json()
    assert [a["full_name"] for a in body["applicants"]] == ["Bina"]


def test_compare_with_why_and_readiness(client, pool):
    headers = login(client, "hr@acme.dev")
    apps = pool["apps"]
    ids = "&".join(f"ids={apps[n].application_id}" for n in ("Bina", "Asha", "Chand"))
    body = client.get(f"/api/recruiter/jobs/{pool['job'].job_id}/compare?{ids}", headers=headers).json()
    assert [a["full_name"] for a in body] == ["Bina", "Asha", "Chand"]
    asha = body[1]
    assert asha["why"]["summary"].startswith("Asha: Ranked 1 of 3")
    assert "Has all 2 required skills." in asha["why"]["strengths"]
    assert asha["relevant_projects"] == ["Asha's pipeline"]
    assert asha["readiness"]["name"]  # the job's skills point to a readiness domain
    assert "Missing: SQL." in body[0]["why"]["concerns"]

    # Two or three only.
    four = f"{ids}&ids={apps['Dev'].application_id}"
    assert client.get(f"/api/recruiter/jobs/{pool['job'].job_id}/compare?{four}", headers=headers).status_code == 422
    same = f"ids={apps['Asha'].application_id}&ids={apps['Asha'].application_id}"
    assert client.get(f"/api/recruiter/jobs/{pool['job'].job_id}/compare?{same}", headers=headers).status_code == 422


def test_funnel_endpoint(client, pool):
    headers = login(client, "hr@acme.dev")
    body = client.get(f"/api/recruiter/jobs/{pool['job'].job_id}/funnel", headers=headers).json()
    assert [(s["key"], s["count"]) for s in body["stages"]] == [
        ("applied", 4), ("eligible", 3), ("shortlisted", 2), ("interviewing", 1), ("selected", 1), ("accepted", 1),
    ]
    assert (body["withdrawn"], body["rejected"]) == (1, 1)


def test_funnel_is_company_only(client, pool, db):
    other = Job(company=Company(name="Other"), title="Hidden", status=JobStatus.OPEN)
    db.add(other)
    db.commit()
    headers = login(client, "hr@acme.dev")
    assert client.get(f"/api/recruiter/jobs/{other.job_id}/funnel", headers=headers).status_code == 404
