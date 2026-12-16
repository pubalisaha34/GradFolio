"""Line-by-line feedback on bullet points."""

from app.resume.bullets import review_bullet, review_points


def _ids(text: str) -> list[str]:
    return [issue["id"] for issue in review_bullet(text)["issues"]]


def test_strong_point_has_no_issues():
    result = review_bullet("Reduced p95 latency of the payouts API from 480 ms to 210 ms by adding Redis caching")
    assert result["verdict"] == "strong" and result["issues"] == [] and result["score"] == 100


def test_duty_openers_get_a_better_verb():
    result = review_bullet("Worked on the data pipeline for the model")
    assert result["verdict"] == "weak"
    assert "Built, Developed or Implemented" in result["issues"][0]["message"]
    assert "weak_start" in _ids("Responsible for testing firmware on ARM boards for the release")


def test_present_participle_suggests_past_tense():
    issue = review_bullet("Developing dashboards that track 30 KPIs for the retail client")["issues"][0]
    assert issue["id"] == "tense" and "Developed" in issue["message"]


def test_names_with_digits_are_not_numbers():
    assert "no_number" in _ids("Configured AWS infrastructure using EC2, S3 and VPC for cloud-hosted apps")
    assert "no_number" not in _ids("Cut CI pipeline time by 40% by parallelising the test suites")


def test_label_before_the_verb_is_skipped():
    assert "no_action_verb" not in _ids("Hult Prize Runner-Up: Developed Ovuflow, a fertility tracker for 500 users")


def test_passive_voice_filler_first_person_and_length():
    assert "passive" in _ids("The website was designed using React and deployed on Vercel for the fest")
    assert "filler" in _ids("Built various dashboards and reports for several teams in the company")
    assert "first_person" in _ids("I trained a tiny CNN that detects 10 voice commands in under 50 ms")
    assert "too_short" in _ids("Helped with testing")
    assert "too_long" in _ids(" ".join(["Built"] + ["word"] * 40))


def test_repeated_verbs_are_reported():
    verified = {"projects": [{"title": "A", "description": "Built x for 5 users\nBuilt y for 6 users\nBuilt z for 7"}]}
    summary = review_points(verified)["summary"]
    assert summary["total"] == 3 and summary["repeated_verbs"] == ["Built"]
