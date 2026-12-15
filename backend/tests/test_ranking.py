"""Rank and percentile within one job's applicant pool (process 6.7)."""

from decimal import Decimal

from app.services.ranking import rank_scores, skill_names


def test_rank_and_percentile():
    ranked = rank_scores({1: Decimal("86"), 2: Decimal("83"), 3: Decimal("79"), 4: Decimal("68"), 5: Decimal("74")})
    assert [ranked[k].rank for k in (1, 2, 3, 5, 4)] == [1, 2, 3, 4, 5]
    # Percentile = share of the other applicants scored strictly below.
    assert ranked[1].percentile == 100
    assert ranked[3].percentile == 50
    assert ranked[4].percentile == 0


def test_ties_share_a_rank():
    ranked = rank_scores({1: Decimal("90"), 2: Decimal("85"), 3: Decimal("85"), 4: Decimal("80")})
    assert [ranked[k].rank for k in (1, 2, 3, 4)] == [1, 2, 2, 4]
    assert ranked[2].percentile == ranked[3].percentile == 33


def test_single_applicant_and_empty_pool():
    assert rank_scores({7: Decimal("50")})[7].percentile == 100
    assert rank_scores({}) == {}


def test_skill_names_accepts_strings_and_objects():
    assert skill_names(["Python", {"name": "React"}, {"skill": "SQL"}, {"x": 1}, 3]) == ["Python", "React", "SQL"]
    assert skill_names(None) == []


def test_engine_skill_objects_and_score_parts():
    from types import SimpleNamespace

    from app.services.ranking import required_matched, score_parts

    matched = [{"skill": "Python", "type": "required"}, {"skill": "Git", "type": "preferred"}]
    assert required_matched(matched) == 1
    assert skill_names([{"skill": "Django", "type": "required", "related_skill": "Flask"}]) == ["Flask ≈ Django"]
    match = SimpleNamespace(
        explanation={
            "components": [
                {"id": "skills", "label": "Skills", "weight": 30, "applies": True, "score": 80.0},
                {"id": "experience", "label": "Experience", "weight": 15, "applies": False, "score": None},
            ]
        }
    )
    assert score_parts(match) == [{"label": "Skills", "score": 80.0, "weight": 30}]
    assert score_parts(None) == []
