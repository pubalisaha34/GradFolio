"""Step 3.4: split the resume into sections by finding its headings.

A line is a heading when its words match one of the known heading names below
(after removing punctuation and ignoring case) and it is short. Bold, upper-case
or larger text makes us more sure, which is recorded as the heading's confidence.

Everything before the first heading is the "header": usually the name and contact details.
"""

import re
from dataclasses import dataclass, field, replace

from app.resume.extract import Line

# Section name -> heading texts that introduce it (lower case, letters and spaces only;
# "&" is read as "and"). Headings that join two known ones ("Awards & Honours",
# "Internships / Trainings") are recognised without being listed: see heading_section().
HEADINGS: dict[str, list[str]] = {
    "contact": [
        "contact", "contact details", "contact information", "contact info", "get in touch", "reach me",
    ],
    "summary": [
        "summary", "profile", "profile summary", "professional summary", "career objective", "objective",
        "about me", "about", "career summary", "professional profile", "summary of qualifications",
        "executive summary", "career profile", "personal statement", "objective statement", "overview",
        "introduction", "professional overview", "career goal", "career objectives", "objectives",
    ],
    "education": [
        "education", "academics", "academic details", "academic background", "academic qualifications",
        "academic qualification", "educational qualifications", "educational qualification",
        "education and qualifications", "academic profile", "qualifications", "educational background",
        "education details", "educational details", "academic record", "scholastic record", "academia",
        "education and training", "academic credentials", "educational credentials", "academic history",
        "qualification", "academic information", "education background", "academic summary",
    ],
    "skills": [
        "skills", "technical skills", "key skills", "core skills", "skill set", "skillset", "technologies",
        "technical expertise", "core competencies", "tools and technologies", "skills and tools",
        "technical proficiency", "programming skills", "skills and interests", "technical skill", "skill",
        "software skills", "software proficiency", "it skills", "computer skills", "computer proficiency",
        "technical skills and tools", "technical competencies", "competencies", "areas of expertise",
        "expertise", "skills summary", "technical summary", "tech stack", "technology stack", "soft skills",
        "professional skills", "relevant skills", "key competencies", "domain skills", "programming languages",
        "technical knowledge", "it proficiency", "software known", "tools", "functional skills",
        "technical skills and interests", "additional skills", "skills and expertise", "skills and abilities",
        "skills highlights", "tools and frameworks", "frameworks and tools", "languages and tools",
    ],
    "projects": [
        "projects", "academic projects", "personal projects", "key projects", "major projects",
        "project work", "selected projects", "technical projects", "project experience", "projects undertaken",
        "project", "project details", "projects and research", "research projects", "notable projects",
        "relevant projects", "minor projects", "mini projects", "major project", "minor project", "mini project",
        "final year project", "capstone project", "academic project", "project highlights", "side projects",
        "open source", "open source contributions", "projects and publications", "college projects",
        "course projects", "featured projects", "projects and hackathons", "project portfolio", "portfolio",
    ],
    "experience": [
        "experience", "work experience", "professional experience", "internships", "internship",
        "internship experience", "employment", "employment history", "work history", "industrial training",
        "training", "experience and internships", "internships and trainings", "internships and training",
        "trainings", "summer internship", "summer internships", "summer training", "vocational training",
        "industrial experience", "industry experience", "relevant experience", "research experience",
        "work and research experience", "professional background", "career history", "internship details",
        "experience summary", "job experience", "freelance experience", "freelance", "teaching experience",
        "internships and projects", "work exposure", "industrial exposure", "industry exposure",
        "internship and industrial training", "professional training", "apprenticeship", "employment details",
    ],
    "certifications": [
        "certifications", "certification", "certificates", "courses", "certifications and courses",
        "licenses and certifications", "online courses", "courses and certifications",
        "trainings and certifications", "certificate courses", "professional certifications",
        "certifications and trainings", "certifications and training", "relevant certifications",
        "certifications and licenses", "online certifications", "moocs", "workshops", "workshops attended",
        "workshops and certifications", "seminars and workshops", "additional courses", "courses completed",
        "certifications and achievements", "technical certifications", "licences and certifications",
        "accreditations", "credentials",
    ],
    "achievements": [
        "achievements", "awards", "honors", "honours", "awards and achievements", "accomplishments",
        "achievements and awards", "extracurricular activities", "extra curricular activities",
        "co curricular activities", "positions of responsibility", "leadership", "activities",
        "hackathons", "competitions", "position of responsibility", "por", "pors", "responsibilities",
        "extracurriculars", "extra curriculars", "extracurricular", "extra curricular", "co curricular",
        "cocurricular activities", "co and extra curricular activities", "academic achievements",
        "scholastic achievements", "awards and honors", "honors and awards", "awards and honours",
        "honours and awards", "achievements and activities", "leadership experience", "leadership and activities",
        "leadership roles", "volunteering and leadership", "awards and recognition", "recognition",
        "key achievements", "notable achievements", "achievements and extracurriculars", "scholarships",
        "clubs and societies", "student activities", "campus involvement", "extra curricular achievements",
        "hackathons and competitions", "competitive programming", "coding profiles", "sports",
    ],
    # Recognised so they end the previous section, but not parsed further.
    "other": [
        "hobbies", "interests", "languages", "languages known", "personal details", "personal information",
        "declaration", "references", "strengths", "publications", "volunteering", "volunteer experience",
        "hobbies and interests", "areas of interest", "area of interest", "personal profile", "personal data",
        "relevant coursework", "coursework", "key courses", "courses taken", "subjects", "core subjects",
        "additional information", "other information", "miscellaneous", "personal skills", "soft skill",
        "research", "research papers", "papers", "patents", "conferences", "volunteer work",
        "community service", "social work", "nss", "ncc", "affiliations", "memberships",
        "professional memberships", "interpersonal skills", "personal strengths", "strength", "weaknesses",
        "references available upon request", "reference", "passport details", "date", "place", "links",
        "profiles", "online profiles", "social links",
    ],
}

# Headings that are also ordinary words in a list (e.g. "Leadership" in a skills list).
# These only count as headings when they are styled: bold, upper case or larger.
_NEEDS_STYLE = {"leadership", "languages", "training", "activities", "about", "profile", "qualifications",
                "competitions", "hackathons", "strengths", "interests", "hobbies", "courses", "internship",
                "contact", "project", "skill", "tools", "expertise", "competencies", "overview", "introduction",
                "qualification", "trainings", "freelance", "responsibilities", "recognition", "scholarships",
                "sports", "research", "papers", "patents", "conferences", "subjects", "links", "profiles",
                "date", "place", "reference", "strength", "weaknesses", "nss", "ncc", "portfolio", "open source",
                "programming languages", "soft skills", "tech stack", "employment", "summary", "objective",
                "moocs", "workshops", "accreditations", "credentials", "academia", "affiliations", "memberships",
                "por", "pors", "coursework", "experience", "education", "projects", "certifications", "skills",
                "achievements", "awards", "honors", "honours", "internships", "certificates", "certification",
                "technologies", "objectives", "apprenticeship", "extracurricular", "co curricular",
                "extra curricular", "extracurriculars", "extra curriculars", "miscellaneous", "publications",
                "declaration", "references", "volunteering", "personal details", "personal information"}
# A single plain word in normal type ("Education" in a sentence-case Word file) is still a
# heading when it is alone on its line and is one of the main section names.
_PLAIN_OK = {"education", "experience", "projects", "skills", "certifications", "achievements", "awards",
             "internships", "summary", "objective", "publications", "declaration", "references",
             "certificates", "employment", "volunteering", "extracurricular", "extracurriculars"}

_LOOKUP = {heading: section for section, headings in HEADINGS.items() for heading in headings}
# The same headings with the spaces removed, to read spaced-out headings ("E D U C A T I O N")
# and ones written as one word ("WORKEXPERIENCE").
_COMPACT = {heading.replace(" ", ""): section for heading, section in _LOOKUP.items()}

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


def _lookup(key: str) -> tuple[str, str] | None:
    """(section name, the heading words it matched) for a heading key, or None."""
    if key in _LOOKUP:
        return _LOOKUP[key], key
    words = key.split()
    # Spaced-out letters: "e d u c a t i o n" or "w o r k e x p e r i e n c e".
    if len(words) >= 4 and sum(len(w) == 1 for w in words) >= len(words) - 1:
        compact = "".join(words)
        if compact in _COMPACT:
            return _COMPACT[compact], compact
    if len(words) <= 2 and "".join(words) in _COMPACT:
        return _COMPACT["".join(words)], "".join(words)
    # Two known headings joined: "awards and honours", "internships trainings", "skills and certifications".
    for joiner in (" and ", " or "):
        if joiner in f" {key} ":
            parts = [p.strip() for p in f" {key} ".split(joiner) if p.strip()]
            found = [_LOOKUP.get(p) for p in parts]
            if len(parts) >= 2 and all(found):
                return found[0], key  # the first one decides, e.g. "Certifications & Achievements"
    if 2 <= len(words) <= 4:
        # "internships trainings" (from "Internships / Trainings"): every word is a heading of one section.
        found = {_LOOKUP.get(w) for w in words}
        if len(found) == 1 and None not in found:
            return found.pop(), key
    return None


# Words that give away a section even in a heading we have not listed ("Technical Toolkit",
# "Internship Highlights"). Only used for short, styled lines (see heading_section).
_KEYWORDS = [
    ("experience", re.compile(r"\b(experience|internships?|employment|work history|career history|trainings?)\b")),
    ("projects", re.compile(r"\bprojects?\b")),
    ("education", re.compile(r"\b(education|educational|academics?|academic|qualifications?|schooling)\b")),
    ("certifications", re.compile(r"\b(certifications?|certificates?|courses|licen[cs]es|moocs)\b")),
    ("skills", re.compile(r"\b(skills?|toolkit|toolbox|tools|technologies|tech stack|competenc(?:y|ies)|"
                          r"proficienc(?:y|ies)|expertise)\b")),
    ("achievements", re.compile(r"\b(achievements?|awards?|honou?rs|accomplishments?|extra ?curricular|"
                                r"co ?curricular|responsibilit(?:y|ies)|leadership|hackathons?|activities)\b")),
    ("summary", re.compile(r"\b(summary|objective|profile|about)\b")),
]


def _keyword_section(key: str) -> str | None:
    for name, pattern in _KEYWORDS:
        if pattern.search(key):
            return name
    return None


def heading_section(line: Line, body_size: float, current: str | None = None) -> tuple[str, float] | None:
    """If `line` is a section heading, return (section name, confidence); otherwise None."""
    text = line.text.strip()
    # A heading is short and does not read like a sentence.
    if len(text) > 60 or text.endswith((".", ",", ";")):
        return None
    key = _heading_key(text)
    if not key or len(key.split()) > 14:
        return None
    letters = re.sub(r"[^A-Za-z]", "", text)
    is_upper = len(letters) >= 3 and letters.isupper()
    is_larger = line.size > body_size + 0.5
    is_styled = line.bold or is_larger or is_upper
    found = _lookup(key)
    if found is None:
        # An unlisted heading: short, styled, on its own line, with a give-away word.
        # Upper case or larger text only: a bold project title such as "Library Project" is not a heading,
        # and neither is a line that names the section we are already in.
        plain_title = not (is_upper or is_larger) or re.search(r"[|,:\d]", text[:-1])
        guess = None if plain_title or len(key.split()) > 4 else _keyword_section(key)
        if guess is None or guess == current:
            return None
        return guess, 0.55
    name, matched = found
    if not is_styled and (matched in _NEEDS_STYLE and matched not in _PLAIN_OK):
        return None
    if not is_styled and len(matched.split()) == 1 and matched not in _PLAIN_OK:
        return None
    # Headings rarely carry numbers or dates, apart from a leading "1." or "II.".
    if re.search(r"\d", re.sub(r"^\s*[\dIVX]+[.)]\s*", "", text)):
        return None
    # A known heading on its own line is likely; style makes it more likely.
    confidence = 0.6
    if line.bold:
        confidence += 0.15
    if is_larger:
        confidence += 0.15
    if is_upper:
        confidence += 0.1
    return name, round(min(confidence, 0.99), 2)


# "Skills: Python, Java, SQL" - a heading and its content on one line.
_INLINE = re.compile(r"^\s*([A-Za-z][A-Za-z &/]{2,40}?)\s*[:\-–—]\s+(\S.*)$")


def inline_heading(line: Line, current: str) -> tuple[str, str] | None:
    """If the line starts with a main section's heading and a colon, return (section, rest of the line).

    Labels that are ordinary words inside a section ("Languages:", "Tools:") do not count,
    and a label of the section we are already in ("Technical Skills:" under Skills) is just content.
    """
    match = _INLINE.match(line.text)
    if not match:
        return None
    key = _heading_key(match.group(1))
    found = _LOOKUP.get(key)
    if not found or found in ("other", "contact") or key in _NEEDS_STYLE - _PLAIN_OK or found == current:
        return None
    return found, match.group(2).strip()


def split_sections(lines: list[Line], body_size: float) -> list[Section]:
    """Walk through the lines; each heading starts a new section."""
    sections = [Section(name="header", heading=None, confidence=1.0)]
    for line in lines:
        found = heading_section(line, body_size, sections[-1].name)
        if found:
            name, confidence = found
            sections.append(Section(name=name, heading=line.text, confidence=confidence))
            continue
        inline = inline_heading(line, sections[-1].name) if sections[-1].name != "header" or len(sections) > 1 else None
        if inline:
            name, rest = inline
            label = line.text[: len(line.text) - len(rest)].strip(" :-–—")
            sections.append(Section(name=name, heading=label, confidence=0.6))
            sections[-1].lines.append(replace(line, text=rest))
            continue
        sections[-1].lines.append(line)
    return sections
