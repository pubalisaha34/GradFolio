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
