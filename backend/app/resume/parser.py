"""Step 3.7: turn a PDF or Word file into one structured, editable result.

    parsed = parse_file(file_bytes, "resume.docx")   # PDF or Word
    parsed = parse_resume(pdf_bytes)                 # the same, kept for older callers

The result is a plain dictionary (stored as JSON in `resumes.parsed_data`):

    {
      "contact":        {"name", "email", "phone", "linkedin", "github", "website", "confidence": {...}},
      "summary":        "..." or None,
      "education":      [{"institution", "degree", "start_year", "end_year", "score", "score_type", "confidence"}],
      "skills":         [{"name", "known", "source", "confidence"}],
      "projects":       [{"title", "description", "tech_stack", "confidence"}],
      "experience":     [{"organization", "role_title", "start_date", "end_date", "description", "confidence"}],
      "certifications": [{"name", "issuer", "issue_date", "confidence"}],
      "achievements":   [{"text", "confidence"}],
      "sections":       [{"name", "heading", "confidence"}],   # the headings we found
      "layout":         {...},  # page count, fonts, columns: used by the ATS-style checks
      "warnings":       ["..."],  # things the student should check
      "raw_text":       "...",
    }

Nothing here is final: the student reviews and corrects it on the review screen.
"""

from app.resume import entities as ent
from app.resume.extract import extract_file
from app.resume.sections import split_sections

# The sections a student resume is expected to have, in a friendly wording.
EXPECTED_SECTIONS = {
    "education": "Education",
    "skills": "Skills",
    "projects": "Projects",
    "experience": "Experience / Internships",
}


def parse_resume(data: bytes) -> dict:
    return parse_file(data)


def parse_file(data: bytes, filename: str = "") -> dict:
    """Parse a PDF or .docx resume. The file type is read from the bytes, not the name."""
    pdf = extract_file(data)
    full_text = pdf.text
    sections = split_sections(pdf.lines, pdf.body_font_size)

    def lines_of(name: str):
        """All lines of every section with this name (a resume may repeat a heading)."""
        return [line for section in sections if section.name == name for line in section.lines]

    # A "Contact" heading (common in sidebars) holds what is normally in the header.
    header = lines_of("header") + lines_of("contact")
    summary_text = " ".join(line.text for line in lines_of("summary")).strip()

    parsed = {
        "contact": ent.extract_contact(header, full_text),
        "summary": summary_text or None,
        "education": ent.extract_education(lines_of("education")),
        "skills": ent.extract_skills(lines_of("skills"), full_text),
        "projects": ent.extract_projects(lines_of("projects")),
        "experience": ent.extract_experience(lines_of("experience")),
        "certifications": ent.extract_certifications(lines_of("certifications")),
        "achievements": ent.extract_achievements(lines_of("achievements")),
        "sections": [
            {"name": s.name, "heading": s.heading, "confidence": s.confidence}
            for s in sections
            if s.heading is not None and s.name != "contact"
        ],
        "layout": {
            "format": pdf.stats.get("format", "pdf"),
            "page_count": pdf.page_count,
            "word_count": len(full_text.split()),
            "fonts": pdf.fonts,
            "image_count": pdf.image_count,
            "multi_column": pdf.multi_column,
            "body_font_size": pdf.body_font_size,
        },
        "raw_text": full_text,
    }
    parsed["warnings"] = _warnings(parsed)
    return parsed


def _warnings(parsed: dict) -> list[str]:
    """Plain-language notes shown at the top of the review screen."""
    warnings = []
    found = {s["name"] for s in parsed["sections"]}
    for name, label in EXPECTED_SECTIONS.items():
        if name not in found:
            warnings.append(f"No '{label}' heading was found, so that part may be empty or incomplete.")
    if not parsed["contact"]["email"]:
        warnings.append("No e-mail address was found.")
    if not parsed["contact"]["phone"]:
        warnings.append("No phone number was found.")
    if parsed["layout"]["multi_column"]:
        warnings.append("The resume seems to use two columns, so some text may be in the wrong section.")
    for entry in parsed["education"]:
        if entry.get("original_score"):
            warnings.append(
                f"Your GPA {entry['original_score']} was converted to {entry['score']} on a 10-point scale. "
                "Change it if your college uses a different conversion."
            )
    return warnings
