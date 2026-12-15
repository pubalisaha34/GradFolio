"""The matching engine (module 7) without the database: skills, semantic similarity, scoring."""

import sys
import types
from datetime import date

import pytest

from app.matching import semantic
from app.matching.engine import ExperienceInfo, JobInfo, ProjectInfo, StudentInfo, compute_match, load_config
from app.matching.taxonomy import StudentSkill, compare_skills


@pytest.fixture(autouse=True)
def fresh_model_cache():
    """Each test starts with no model loaded (sentence-transformers is not installed in CI)."""
    semantic.reset_model_cache()
    yield
    semantic.reset_model_cache()


def skills(*names: str) -> list[StudentSkill]:
    return [StudentSkill(name=n, source="profile skills") for n in names]


# --- Skill matching through the taxonomy ---------------------------------------


def test_exact_alias_partial_and_missing():
    student = skills("Python", "Flask") + [StudentSkill("React", "project 'Shop'", written_as="ReactJS")]
    result = compare_skills(["python", "React.js", "Django", "Docker"], [], student)

    assert [m["skill"] for m in result.matched] == ["Python", "React"]
    assert result.matched[1]["match"] == "alias"  # the student wrote "ReactJS"
    assert result.partial == [
        {"skill": "Django", "type": "required", "related_skill": "Flask",
         "reason": "Flask is a related skill", "source": "profile skills"}
    ]
    assert result.missing == [{"skill": "Docker", "type": "required"}]
    # 2 full + 1 half out of 4 required
    assert result.score == pytest.approx(2.5 / 4)


def test_implied_skill_counts_as_partial():
    result = compare_skills(["JavaScript"], [], skills("React"))
    assert result.partial[0]["reason"] == "React uses JavaScript"


def test_preferred_skills_count_less():
    result = compare_skills(["Python"], ["Docker"], skills("Python"), preferred_weight=0.5)
    assert result.score == pytest.approx(1 / 1.5)
    assert result.missing == [{"skill": "Docker", "type": "preferred"}]


def test_no_job_skills_gives_no_skill_score():
    assert compare_skills([], [], skills("Python")).score is None


# --- Semantic similarity --------------------------------------------------------


def test_cosine_formula():
    assert semantic.cosine((1.0, 0.0), (1.0, 0.0)) == pytest.approx(1.0)
    assert semantic.cosine((1.0, 0.0), (0.0, 1.0)) == pytest.approx(0.0)
    assert semantic.cosine((1.0, 1.0), (2.0, 2.0)) == pytest.approx(1.0)  # length is ignored


def test_fallback_is_used_when_the_model_is_missing():
    # sentence-transformers is not installed in the test environment, so the fallback runs.
    assert semantic.active_method() == semantic.LEXICAL
    close = semantic.similarity("Built REST APIs with Flask and PostgreSQL", "Backend developer: Flask, REST APIs, SQL")
    far = semantic.similarity("Painted a mural for the college fest", "Backend developer: Flask, REST APIs, SQL")
    assert close > far
    assert semantic.similarity("", "anything") == 0.0


def test_model_is_loaded_lazily_once_and_used(monkeypatch):
    loads = []

    class FakeModel:
        def __init__(self, name, device):
            loads.append(name)

        def encode(self, text, **_):
            # Two-dimensional "embeddings": does the text mention an API or not?
            return [1.0, 0.0] if "api" in text.lower() else [0.0, 1.0]

    monkeypatch.setitem(sys.modules, "sentence_transformers", types.SimpleNamespace(SentenceTransformer=FakeModel))
    assert loads == []  # nothing loaded before the first comparison
    assert semantic.similarity("REST API", "API design") == pytest.approx(1.0)
    assert semantic.similarity("REST API", "gardening") == pytest.approx(0.0)
    assert semantic.active_method() == semantic.TRANSFORMER
    assert len(loads) == 1  # loaded once, then cached


def test_failed_model_load_falls_back(monkeypatch):
    class BrokenModel:
        def __init__(self, *args, **kwargs):
            raise OSError("cannot download")

    monkeypatch.setitem(sys.modules, "sentence_transformers", types.SimpleNamespace(SentenceTransformer=BrokenModel))
    assert semantic.active_method() == semantic.LEXICAL
    assert semantic.similarity("python flask", "flask python") > 0.9


# --- The weighted score and its explanation ---------------------------------------

JOB = JobInfo(
    title="Backend Developer",
    description="Build REST APIs in Python with Django or FastAPI on PostgreSQL. Deploy with Docker.",
    required_skills=["Python", "Django", "PostgreSQL"],
    preferred_skills=["Docker"],
    min_experience_months=3,
    preferred_certifications=["AWS Certified Cloud Practitioner"],
)


def strong_student() -> StudentInfo:
    return StudentInfo(
        skills=skills("Python", "Flask", "PostgreSQL", "Docker"),
        projects=[
            ProjectInfo("Library API", "REST API in Python with Flask and PostgreSQL, deployed with Docker",
                        "Flask, PostgreSQL, Docker", ["Flask", "PostgreSQL", "Docker"]),
            ProjectInfo("Portfolio site", "Personal website", "HTML, CSS", ["HTML", "CSS"]),
        ],
        experiences=[ExperienceInfo("Acme", "Backend developer intern", date(2025, 5, 1), date(2025, 8, 1))],
        certifications=["AWS Cloud Practitioner (Amazon)"],
        cgpa=8.5,
        resume_quality=80,
    )


def test_strong_student_scores_higher_than_weak_one():
    strong = compute_match(strong_student(), JOB)
    weak = compute_match(StudentInfo(skills=skills("Excel"), cgpa=6.0), JOB)
    assert 0 <= weak.score < strong.score <= 100


def test_explanation_lists_skills_projects_and_components():
    outcome = compute_match(strong_student(), JOB)
    assert [m["skill"] for m in outcome.matched_skills] == ["Python", "PostgreSQL", "Docker"]
    assert [p["skill"] for p in outcome.partial_skills] == ["Django"]
    assert outcome.missing_skills == []
    assert outcome.relevant_projects[0]["title"] == "Library API"
    assert {c["id"] for c in outcome.components} == {
        "skills", "projects", "experience", "education", "certifications", "resume_quality"
    }
    by_id = {c["id"]: c for c in outcome.components}
    assert by_id["education"]["score"] == 85.0
    assert by_id["certifications"]["score"] == 100.0  # "AWS ... Cloud Practitioner" is held
    assert by_id["resume_quality"]["score"] == 80.0
    # The contributions add up to the overall score.
    assert sum(c["contribution"] for c in outcome.components) == pytest.approx(outcome.score, abs=0.3)
    assert any("Django" in tip for tip in outcome.suggestions)
    assert outcome.method == "lexical" and outcome.weights_version


def test_weights_are_read_from_the_config():
    config = load_config()
    assert config["weights"] == {
        "skills": 30, "projects": 20, "experience": 15, "education": 15, "certifications": 10, "resume_quality": 10
    }
    only_education = {**config, "weights": {"education": 1}}
    outcome = compute_match(strong_student(), JOB, only_education)
    assert outcome.score == 85.0


def test_job_without_skills_leaves_the_skill_part_out():
    job = JobInfo(title="Graduate trainee", description="Any branch")
    outcome = compute_match(StudentInfo(skills=[], cgpa=10.0, resume_quality=100), job)
    skills_part = next(c for c in outcome.components if c["id"] == "skills")
    assert skills_part["applies"] is False and skills_part["contribution"] == 0
    # education (15) and resume quality (10) are full; the other weights share the rest: 25 / 70
    assert outcome.score == pytest.approx(100 * 25 / 70, abs=0.1)


def test_missing_evidence_gives_suggestions():
    outcome = compute_match(StudentInfo(skills=[]), JOB)
    text = " ".join(outcome.suggestions)
    assert "Python" in text and "resume" in text and "CGPA" in text and "experience" in text
