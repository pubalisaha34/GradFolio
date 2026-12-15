"""Domain Readiness engine (module 5): the scoring rules, without a database."""

import copy
import json

import pytest

from app.domains.engine import (
    DISCLAIMER,
    Evidence,
    EvidenceItem,
    assess_all,
    assess_domain,
    load_frameworks,
    validate_frameworks,
)


def _domain(config: dict, slug: str) -> dict:
    return next(d for d in config["domains"] if d["slug"] == slug)


def _competency(result: dict, key: str) -> dict:
    return next(c for c in result["competencies"] if c["key"] == key)


def _report_example() -> Evidence:
    """The worked example of report section 4.8.2 (test case TC-DA-01)."""
    return Evidence(
        listed_skills=["Java", "Python", "C", "Data Structures and Algorithms", "MySQL", "Git"],
        items=[
            EvidenceItem("projects", "Library manager", "Library manager. Python, Flask, MySQL, Git",
                         skills=["Python", "Flask", "MySQL", "Git"]),
            EvidenceItem("projects", "Expense tracker", "Expense tracker. Python, Git", skills=["Python", "Git"]),
            EvidenceItem("achievements", "Competitive programming: Codeforces rating 1500",
                         "Competitive programming: Codeforces rating 1500"),
        ],
    )


def test_shipped_config_has_nine_domains_with_weights_adding_to_one():
    config = load_frameworks()
    assert len(config["domains"]) == 9
    assert {d["name"] for d in config["domains"]} >= {"Software Engineering", "Cybersecurity", "Embedded Systems"}
    for domain in config["domains"]:
        assert sum(c["weight"] for c in domain["competencies"]) == pytest.approx(1)


def test_report_worked_example_gives_52_5():
    config = load_frameworks()
    result = assess_domain(_domain(config, "software-engineering"), _report_example(), config)
    points = {c["key"]: c["points"] for c in result["competencies"]}
    assert points == {"programming-languages": 5, "dsa": 2, "databases": 3, "backend": 2, "se-projects": 4}
    assert result["score"] == 52.5
    # DSA and backend have the weakest evidence (e < 0.34), programming languages is a strength.
    assert result["gaps"] == ["Data Structures and Algorithms", "Backend development"]
    assert result["strengths"] == ["Programming languages"]
    assert result["level"] == "Developing"
    assert len(result["next_steps"]) == 3


def test_stronger_evidence_counts_more_and_saturates():
    config = load_frameworks()
    domain = _domain(config, "cloud-computing")
    listed = assess_domain(domain, Evidence(listed_skills=["AWS"]), config)
    internship = assess_domain(domain, Evidence(items=[
        EvidenceItem("experience", "Cloud intern, Acme", "Cloud intern. Deployed services on AWS EC2"),
    ]), config)
    assert _competency(listed, "cloud-platforms")["points"] == 1
    assert _competency(internship, "cloud-platforms")["points"] == 3
    # Many pieces of evidence cannot push one competency above 1.
    many = Evidence(items=[EvidenceItem("projects", f"P{i}", "Hosted on AWS") for i in range(10)])
    assert _competency(assess_domain(domain, many, config), "cloud-platforms")["evidence_score"] == 1


def test_sources_limit_where_evidence_counts():
    config = load_frameworks()
    domain = _domain(config, "cloud-computing")
    # "Cloud certifications" only accepts certifications, not a listed skill.
    listed = assess_domain(domain, Evidence(listed_skills=["AWS"]), config)
    cert = assess_domain(domain, Evidence(items=[
        EvidenceItem("certifications", "AWS Certified Cloud Practitioner", "AWS Certified Cloud Practitioner Amazon"),
    ]), config)
    assert _competency(listed, "cloud-certifications")["points"] == 0
    assert _competency(cert, "cloud-certifications")["points"] == 2


def test_whole_words_only_and_ambiguous_aliases_ignored_in_text():
    config = load_frameworks()
    domain = _domain(config, "software-engineering")
    # "rapid" must not match "api"; "the rest of" must not count as REST APIs; "go" is a word.
    text = "Built a rapid prototype; the rest of the team will go on to test it"
    result = assess_domain(domain, Evidence(items=[EvidenceItem("projects", "Proto", text)]), config)
    assert _competency(result, "backend")["points"] == 0
    assert _competency(result, "programming-languages")["points"] == 0


def test_empty_profile_scores_zero_with_disclaimer():
    result = assess_all(Evidence())
    assert len(result["domains"]) == 9
    assert all(d["score"] == 0 for d in result["domains"])
    assert result["disclaimer"] == DISCLAIMER
    assert "not a measure" in DISCLAIMER


def test_changing_weights_changes_the_score(tmp_path):
    """TC-DA-02: a new config version gives a new score; the version is reported."""
    config = copy.deepcopy(load_frameworks())
    config["version"] = "test-v2"
    competencies = _domain(config, "software-engineering")["competencies"]
    for comp in competencies:
        comp["weight"] = 0.6 if comp["key"] == "programming-languages" else 0.1
    path = tmp_path / "frameworks.json"
    path.write_text(json.dumps(config))
    changed = load_frameworks(str(path))
    result = assess_all(_report_example(), changed)
    se = next(d for d in result["domains"] if d["slug"] == "software-engineering")
    assert result["config_version"] == "test-v2"
    assert se["score"] != 52.5


def test_invalid_config_is_rejected():
    config = copy.deepcopy(load_frameworks())
    config["domains"][0]["competencies"][0]["weight"] = 0.9
    with pytest.raises(ValueError, match="add up to"):
        validate_frameworks(config)
