"""Step 3.4: split the resume into sections by finding its headings.

A line is a heading when its words match one of the known heading names below
(after removing punctuation and ignoring case) and it is short. Bold, upper-case
or larger text makes us more sure, which is recorded as the heading's confidence.

Everything before the first heading is the "header": usually the name and contact details.
"""

import re
from dataclasses import dataclass, field

from app.resume.extract import Line

# Section name -> heading texts that introduce it (lower case, letters and spaces only).
HEADINGS: dict[str, list[str]] = {
    "summary": [
        "summary", "profile", "profile summary", "professional summary", "career objective", "objective",
        "about me", "about", "career summary",
    ],
    "education": [
        "education", "academics", "academic details", "academic background", "academic qualifications",
        "educational qualifications", "educational qualification", "education and qualifications",
        "academic profile", "qualifications",
    ],
    "skills": [
        "skills", "technical skills", "key skills", "core skills", "skill set", "skillset", "technologies",
        "technical expertise", "core competencies", "tools and technologies", "skills and tools",
        "technical proficiency", "programming skills", "skills and interests",
    ],
    "projects": [
        "projects", "academic projects", "personal projects", "key projects", "major projects",
        "project work", "selected projects", "technical projects", "project experience",
    ],
    "experience": [
        "experience", "work experience", "professional experience", "internships", "internship",
        "internship experience", "employment", "employment history", "work history", "industrial training",
        "training", "experience and internships",
    ],
    "certifications": [
        "certifications", "certification", "certificates", "courses", "certifications and courses",
        "licenses and certifications", "online courses", "courses and certifications", "trainings and certifications",
    ],
    "achievements": [
        "achievements", "awards", "honors", "honours", "awards and achievements", "accomplishments",
        "achievements and awards", "extracurricular activities", "extra curricular activities",
        "co curricular activities", "positions of responsibility", "leadership", "activities",
        "hackathons", "competitions",
    ],
    # Recognised so they end the previous section, but not parsed further.
    "other": [
        "hobbies", "interests", "languages", "languages known", "personal details", "personal information",
        "declaration", "references", "strengths", "publications", "volunteering", "volunteer experience",
    ],
}

# Headings that are also ordinary words in a list (e.g. "Leadership" in a skills list).
# These only count as headings when they are styled: bold, upper case or larger.
_NEEDS_STYLE = {"leadership", "languages", "training", "activities", "about", "profile", "qualifications",
                "competitions", "hackathons", "strengths", "interests", "hobbies", "courses", "internship"}

_LOOKUP = {heading: section for section, headings in HEADINGS.items() for heading in headings}


@dataclass
class Section:
    name: str  # "header", "education", "skills", ... or "other"
    heading: str | None  # the heading text exactly as written, None for the header
    confidence: float  # how sure we are that `heading` really is a heading
    lines: list[Line] = field(default_factory=list)

    @property
    def text(self) -> str:
        return "\n".join(line.text for line in self.lines)


def _heading_key(text: str) -> str:
    """'TECHNICAL SKILLS:' -> 'technical skills';  'Awards & Achievements' -> 'awards and achievements'"""
    text = text.replace("&", " and ")
    text = re.sub(r"[^a-zA-Z ]", " ", text)
    return " ".join(text.lower().split())


def heading_section(line: Line, body_size: float) -> tuple[str, float] | None:
    """If `line` is a section heading, return (section name, confidence); otherwise None."""
    key = _heading_key(line.text)
    if not key or len(key.split()) > 5 or key not in _LOOKUP:
        return None
    is_larger = line.size > body_size + 0.5
    is_styled = line.bold or is_larger or line.text.isupper()
    if key in _NEEDS_STYLE and not is_styled:
        return None
    # A known heading on its own line is likely; style makes it more likely.
    confidence = 0.6
    if line.bold:
        confidence += 0.15
    if is_larger:
        confidence += 0.15
    if line.text.isupper():
        confidence += 0.1
    return _LOOKUP[key], round(min(confidence, 0.99), 2)


def split_sections(lines: list[Line], body_size: float) -> list[Section]:
    """Walk through the lines; each heading starts a new section."""
    sections = [Section(name="header", heading=None, confidence=1.0)]
    for line in lines:
        found = heading_section(line, body_size)
        if found:
            name, confidence = found
            sections.append(Section(name=name, heading=line.text, confidence=confidence))
        else:
            sections[-1].lines.append(line)
    return sections
