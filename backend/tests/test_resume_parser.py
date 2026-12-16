"""The resume parser on the sample resumes in tests/samples (no database or API involved)."""

import pymupdf
import pytest

from app.resume.extract import ResumeValidationError, validate_upload
from app.resume.parser import parse_resume
from app.resume.skills import normalise_skill
from tests.conftest import sample_pdf

MB = 1024 * 1024


@pytest.fixture(scope="module")
def strong() -> dict:
    return parse_resume(sample_pdf("strong_single_column.pdf"))


def test_contact_details(strong):
    contact = strong["contact"]
    assert contact["name"] == "Ananya Roy"
    assert contact["email"] == "ananya.roy@example.com"
    assert contact["phone"] == "+91 98765 43210"
    assert contact["linkedin"] == "linkedin.com/in/ananya-roy-demo"
    assert contact["github"] == "github.com/ananya-demo"
    assert contact["confidence"]["email"] > 0.9


def test_all_sections_found(strong):
    names = [s["name"] for s in strong["sections"]]
    assert names == ["summary", "education", "skills", "projects", "experience", "certifications", "achievements"]
    assert strong["warnings"] == []


def test_education(strong):
    college, school = strong["education"]
    assert college["institution"] == "Netaji Subhash Engineering College"
    assert college["degree"] == "B.Tech in Information Technology"
    assert (college["start_year"], college["end_year"]) == (2023, 2027)
    assert (college["score"], college["score_type"]) == (8.62, "cgpa")
    assert school["institution"] == "Sunrise Public School"
    assert (school["score"], school["score_type"]) == (91.4, "percentage")


def test_skills_are_normalised(strong):
    names = {s["name"] for s in strong["skills"]}
    # "OOP" and "DBMS" in the PDF become their canonical names.
    assert {"Python", "React", "Node.js", "Object-Oriented Programming", "Database Management Systems"} <= names
    # Skills used in projects but not listed under Skills are found too, with lower confidence.
    mentioned = {s["name"]: s for s in strong["skills"] if s["source"] == "mentioned"}
    assert "OpenCV" in mentioned and mentioned["OpenCV"]["confidence"] < 0.95


def test_projects(strong):
    titles = [p["title"] for p in strong["projects"]]
    assert titles == ["Smart Attendance System", "Campus Marketplace", "Movie Recommender"]
    assert strong["projects"][0]["tech_stack"] == "Python, OpenCV, Flask"
    # "Tech stack:" written as a bullet point is picked up as well.
    assert strong["projects"][2]["tech_stack"] == "Python, Scikit-learn, Pandas"
    assert "70%" in strong["projects"][0]["description"]


def test_experience(strong):
    first = strong["experience"][0]
    assert first["role_title"] == "Web Development Intern"
    assert first["organization"] == "Brightpath Software Pvt Ltd"
    assert (first["start_date"], first["end_date"]) == ("2025-06-01", "2025-08-01")
    assert len(strong["experience"]) == 2


def test_certifications_and_achievements(strong):
    first = strong["certifications"][0]
    assert (first["name"], first["issuer"], first["issue_date"]) == (
        "Machine Learning Specialization", "Coursera", "2025-03-01"
    )
    assert len(strong["achievements"]) == 2


def test_sparse_resume_warns_about_missing_sections():
    parsed = parse_resume(sample_pdf("sparse_resume.pdf"))
    assert parsed["projects"] == [] and parsed["experience"] == []
    assert any("Projects" in w for w in parsed["warnings"])
    assert any("phone" in w for w in parsed["warnings"])


def test_two_column_layout_is_detected():
    parsed = parse_resume(sample_pdf("two_column.pdf"))
    assert parsed["layout"]["multi_column"] is True
    assert parse_resume(sample_pdf("strong_single_column.pdf"))["layout"]["multi_column"] is False


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("reactjs", ("React", True)), ("JS", ("JavaScript", True)), ("Python (3.11)", ("Python", True)),
     ("Prolog", ("Prolog", False))],
)
def test_normalise_skill(raw, expected):
    assert normalise_skill(raw) == expected


# --- Validation (step 3.1) ---------------------------------------------------


def _validate(data: bytes, filename: str = "cv.pdf", max_pages: int = 4) -> None:
    validate_upload(data, filename, "application/pdf", 5 * MB, max_pages)


def test_valid_pdf_passes():
    _validate(sample_pdf("strong_single_column.pdf"))


def test_scanned_pdf_is_rejected():
    with pytest.raises(ResumeValidationError, match="scanned"):
        _validate(sample_pdf("scanned_image.pdf"))


def test_non_pdf_is_rejected():
    with pytest.raises(ResumeValidationError, match="PDF"):
        validate_upload(b"hello", "cv.docx", "application/msword", 5 * MB, 4)
    with pytest.raises(ResumeValidationError, match="not a valid PDF"):
        _validate(b"PK\x03\x04 this is really a zip file")


def test_empty_and_too_large_files_are_rejected():
    with pytest.raises(ResumeValidationError, match="empty"):
        _validate(b"")
    with pytest.raises(ResumeValidationError, match="too large"):
        validate_upload(b"%PDF-" + b"0" * 2000, "cv.pdf", "application/pdf", 1000, 4)


def test_too_many_pages_is_rejected():
    doc = pymupdf.open()
    for _ in range(5):
        doc.new_page().insert_text((50, 72), "Some resume text " * 20)
    with pytest.raises(ResumeValidationError, match="5 pages"):
        _validate(doc.tobytes())


# --- A resume exported from Word (regression: real student resume) -----------
# Bullet glyphs and right-aligned "05/25 - 06/25" dates are separate text pieces,
# and the company and the role sit on separate lines.


@pytest.fixture(scope="module")
def word_style() -> dict:
    return parse_resume(sample_pdf("word_style_resume.pdf"))


def test_word_style_education_with_short_dates_and_gpa(word_style):
    (degree,) = word_style["education"]
    assert degree["institution"] == "RIVERSIDE INSTITUTE OF TECHNOLOGY (DEMO UNIVERSITY)"
    assert degree["degree"] == "Bachelor of Technology in Computer Science"
    assert (degree["start_year"], degree["end_year"]) == (2023, 2027)
    assert (degree["score"], degree["score_type"]) == (8.12, "cgpa")


def test_word_style_experience_on_two_lines(word_style):
    roles = [(e["organization"], e["role_title"], e["start_date"], e["end_date"]) for e in word_style["experience"]]
    assert roles == [
        ("NORTHSTAR LABS - DEMO.AI", "Machine Learning Fellowship (Vision Systems)", "2026-05-01", "2026-08-01"),
        ("BLUEWAVE TELECOM", "Summer intern", "2025-05-01", "2025-07-01"),
    ]
    # Bullet points (with their wrapped second lines) are the description.
    first = word_style["experience"][0]["description"].splitlines()
    assert first[0].startswith("Built an image-labelling pipeline") and first[0].endswith("six annotators.")


def test_word_style_projects(word_style):
    titles = [p["title"] for p in word_style["projects"]]
    assert titles == ["CAMPUS PARKING PREDICTOR", "OPENWIKI - OFFLINE ENCYCLOPEDIA READER (OPEN-SOURCE CONTRIBUTION)"]
    # The tech stack is kept; the guide's name ("Prof. ...") is not.
    assert word_style["projects"][0]["tech_stack"] == "PYTHON, SCIKIT-LEARN, PANDAS"


def test_word_style_skills_in_brackets(word_style):
    names = {s["name"] for s in word_style["skills"]}
    assert {"Bash", "Linux", "Apache HTTP Server", "MySQL", "PHP", "AWS", "Docker", "React"} <= names
    assert not any("(" in n or ")" in n for n in names)
