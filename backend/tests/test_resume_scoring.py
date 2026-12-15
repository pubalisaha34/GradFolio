"""The indicative Resume Quality and ATS-style scores."""

import json

from app.resume.parser import parse_resume
from app.resume.scoring import DISCLAIMER, feedback_summary, load_weights, score_resume
from tests.conftest import sample_pdf


def _as_verified(parsed: dict) -> dict:
    """What the review screen would send back if the student changed nothing."""
    return {
        "contact": {k: v for k, v in parsed["contact"].items() if k != "confidence"},
        "summary": parsed["summary"],
        "education": parsed["education"],
        "skills": [s["name"] for s in parsed["skills"]],
        "projects": parsed["projects"],
        "experience": parsed["experience"],
        "certifications": parsed["certifications"],
        "achievements": [a["text"] for a in parsed["achievements"]],
    }


def _score(sample: str, weights: dict | None = None) -> dict:
    parsed = parse_resume(sample_pdf(sample))
    return score_resume(_as_verified(parsed), parsed, weights)


def test_strong_resume_scores_higher_than_sparse_one():
    strong, sparse = _score("strong_single_column.pdf"), _score("sparse_resume.pdf")
    assert strong["quality_score"] > 85
    assert sparse["quality_score"] < 40
    assert strong["ats_score"] > sparse["ats_score"]


def test_every_check_explains_itself():
    result = _score("sparse_resume.pdf")
    assert result["disclaimer"] == DISCLAIMER
    for check in result["quality_checks"] + result["ats_checks"]:
        assert check["detail"]
        # A check that is not fully met always says how to improve.
        assert check["passed"] or check["suggestion"]
    assert "projects" in feedback_summary(result).lower()


def test_two_column_layout_loses_ats_points():
    result = _score("two_column.pdf")
    single_column = next(c for c in result["ats_checks"] if c["id"] == "single_column")
    assert single_column["passed"] is False
    assert result["ats_score"] < 100


def test_weights_are_configurable(tmp_path):
    weights = json.loads(json.dumps(load_weights()))  # a copy of the defaults
    # Only the single-column check counts: the two-column resume then gets 0 for ATS.
    weights["ats"] = {name: 0 for name in weights["ats"]} | {"single_column": 10}
    assert _score("two_column.pdf", weights)["ats_score"] == 0

    # The same works from a file, as SCORING_WEIGHTS_PATH would point to.
    path = tmp_path / "weights.json"
    path.write_text(json.dumps(weights))
    assert load_weights(str(path))["ats"]["single_column"] == 10
