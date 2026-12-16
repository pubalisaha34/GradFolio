"""Parser accuracy on realistic resumes, and the rules behind it.

The evaluation set in tests/eval_resumes (made by scripts/make_eval_resumes.py) covers
LaTeX, Word, two-column, Indian table-style CVs and non-software branches, each with the
right answers in truth.json. `python -m scripts.eval_parser -v` prints a full report.
"""

from pathlib import Path

import pytest

from app.resume import entities as ent
from app.resume.extract import Line, ResumeValidationError, validate_upload
from app.resume.parser import parse_file
from app.resume.sections import heading_section, inline_heading
from app.resume.skills import normalise_skill
from scripts.eval_parser import run

EVAL = Path(__file__).parent / "eval_resumes"


def _line(text: str, bold: bool = False, size: float = 10.0) -> Line:
    return Line(text=text, page=0, size=size, bold=bold, x0=50, x1=400, y0=0, y1=12)


# --- Whole resumes ---------------------------------------------------------------


@pytest.mark.parametrize("folder", [EVAL, EVAL / "holdout", EVAL / "holdout2"])
def test_field_accuracy_on_the_evaluation_sets(folder, capsys):
    summary = run(folder)
    capsys.readouterr()
    # Every field group, not only the overall figure, must stay high.
    assert summary["overall"] >= 97, summary
    for field, value in summary.items():
        assert value >= 90, (field, summary)


def test_word_files_are_parsed_like_pdfs():
    parsed = parse_file((EVAL / "word_styled.docx").read_bytes(), "word_styled.docx")
    assert parsed["layout"]["format"] == "docx"
    # The contact details are in the Word page header.
    assert parsed["contact"]["email"] == "ishita.sen.demo@example.com"
    assert parsed["contact"]["name"] == "Ishita Sen"
    degree = parsed["education"][0]
    assert (degree["institution"], degree["score"], degree["end_year"]) == ("Techno Main Salt Lake", 8.45, 2026)
    # Bullet styles become bullet points under the right entry.
    assert parsed["experience"][0]["description"].startswith("Migrated 12 legacy reports")


def test_word_layout_table_is_read_column_by_column():
    parsed = parse_file((EVAL / "word_two_column.docx").read_bytes())
    assert parsed["layout"]["multi_column"] is True
    assert {"Django", "Celery", "Redis"} <= {s["name"] for s in parsed["skills"]}
    assert parsed["experience"][0]["organization"] == "Zoho Corporation"


def test_upload_accepts_docx_and_explains_old_doc_files():
    data = (EVAL / "word_plain.docx").read_bytes()
    validate_upload(data, "cv.docx", None, 5 * 1024 * 1024, 4)
    with pytest.raises(ResumeValidationError, match=r"\.docx or PDF"):
        validate_upload(data, "cv.doc", "application/msword", 5 * 1024 * 1024, 4)
    with pytest.raises(ResumeValidationError, match="not a valid Word"):
        validate_upload(b"PK\x03\x04 not really a zip", "cv.docx", None, 5 * 1024 * 1024, 4)


# --- Headings ----------------------------------------------------------------------


@pytest.mark.parametrize("text, section", [
    ("E D U C A T I O N", "education"),
    ("W O R K  E X P E R I E N C E", "experience"),
    ("PROJECTS UNDERTAKEN", "projects"),
    ("INTERNSHIPS / TRAININGS", "experience"),
    ("Awards & Honours", "achievements"),
    ("POSITIONS OF RESPONSIBILITY", "achievements"),
    ("ACADEMIC QUALIFICATIONS", "education"),
    ("TECHNICAL TOOLKIT", "skills"),  # not listed: found by its give-away word
    ("Educational Qualification:", "education"),
])
def test_heading_variants(text, section):
    assert heading_section(_line(text, bold=True), 10.0)[0] == section


def test_ordinary_lines_are_not_headings():
    assert heading_section(_line("Library Management Project", bold=True), 10.0) is None
    assert heading_section(_line("Built 3 projects with React."), 10.0) is None
    assert heading_section(_line("Languages"), 10.0) is None  # plain word inside a list


def test_inline_heading_starts_a_section_only_for_main_sections():
    assert inline_heading(_line("Skills: Java, Spring Boot, MySQL"), "projects") == ("skills", "Java, Spring Boot, MySQL")
    assert inline_heading(_line("Languages: Python, Java"), "skills") is None
    assert inline_heading(_line("Technical Skills: Python"), "skills") is None


# --- Dates, scores, contact details --------------------------------------------------


def test_date_ranges_in_many_styles():
    assert ent.find_date_range("Aug. 2024 -- Dec. 2024")[:2] == (ent.date(2024, 8, 1), ent.date(2024, 12, 1))
    assert ent.find_date_range("May–July 2025")[:2] == (ent.date(2025, 5, 1), ent.date(2025, 7, 1))
    assert ent.find_date_range("Jan’25 – Mar’25")[:2] == (ent.date(2025, 1, 1), ent.date(2025, 3, 1))
    assert ent.find_date_range("June 2024 to Present")[:2] == (ent.date(2024, 6, 1), None)


def test_gpa_out_of_four_is_converted_to_ten_point_scale():
    entry = ent.extract_education([_line("B.Tech, VIT Vellore -- GPA 3.6/4.0 -- 2021 -- 2025")])[0]
    assert (entry["score"], entry["score_type"], entry["original_score"]) == (9.0, "cgpa", "3.6/4")
    assert entry["end_year"] == 2025


def test_education_table_rows_and_short_year_ranges():
    rows = ["Qualification   Institute   Board/University   Year   Marks",
            "B.Tech (CSE)   Heritage Institute of Technology   MAKAUT   2022-26   8.21 CGPA",
            "Class X   Delhi Public School, Ruby Park   CBSE   2020   95.2%"]
    entries = ent.extract_education([_line(r) for r in rows])
    assert [e["institution"] for e in entries] == ["Heritage Institute of Technology", "Delhi Public School"]
    assert (entries[0]["start_year"], entries[0]["end_year"], entries[0]["score"]) == (2022, 2026, 8.21)
    assert entries[1]["score_type"] == "percentage"


@pytest.mark.parametrize("text, digits", [
    ("+91 8017 654321", "918017654321"),
    ("(+91) 98450 12345", "919845012345"),
    ("Mobile: +91-9123456780", "919123456780"),
    ("Mob: 9450012345", "9450012345"),
])
def test_phone_formats(text, digits):
    assert "".join(c for c in ent._find_phone(text) if c.isdigit()) == digits


def test_year_ranges_are_not_phone_numbers():
    assert ent._find_phone("B.Tech | 2021 - 2025 | 2019 - 2021") is None


def test_company_names_lose_the_location():
    assert ent._strip_location("KIIDO - CALCUL.AI, PARIS, FRANCE (REMOTE)") == "KIIDO - CALCUL.AI"
    assert ent._strip_location("Infosys, Mysuru") == "Infosys"
    assert ent._strip_location("CMATER Lab, Jadavpur University") == "CMATER Lab, Jadavpur University"


def test_known_skills_with_slashes_stay_whole():
    names = [s["name"] for s in ent.extract_skills([_line("CI/CD, A/B Testing, HTML/CSS, TCP/IP")], "")]
    assert names == ["CI/CD", "A/B Testing", "HTML", "CSS", "TCP/IP"]


def test_larger_skill_dictionary():
    for raw, canonical in [("solid works", "SolidWorks"), ("tally prime", "Tally ERP 9"), ("pyspark", "Apache Spark"),
                           ("llm", "Large Language Models"), ("gd&t", "GD&T"), ("financial modeling", "Financial Modelling")]:
        assert normalise_skill(raw) == (canonical, True)
