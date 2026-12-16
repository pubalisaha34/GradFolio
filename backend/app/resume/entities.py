"""Step 3.5: pick out the useful facts inside each section.

Two tools work together here:

- **Custom rules** (regular expressions and keyword lists) for things with a fixed
  shape: e-mail, phone, links, years, CGPA, dates such as "Jun 2023 - Present".
- **spaCy** for things that need language knowledge: its pre-trained named-entity
  recogniser labels names of people (PERSON) and organisations (ORG), which helps
  find the student's name, colleges and companies. Its PhraseMatcher also finds known
  skills anywhere in the text.

Every extracted item carries a `confidence` between 0 and 1. It is our own estimate
of how sure the rule is (for example an e-mail found by its pattern is 0.99, a company
name guessed from the line layout is 0.6). The review screen highlights low values so
the student checks those first.
"""

import logging
import re
from dataclasses import replace
from datetime import date
from functools import lru_cache

import spacy
from spacy.language import Language
from spacy.matcher import PhraseMatcher
from spacy.util import filter_spans

from app.resume.extract import COLUMN_SEPARATOR, Line
from app.resume.skills import AMBIGUOUS, alias_table, normalise_skill

log = logging.getLogger(__name__)


# --- spaCy -------------------------------------------------------------------


@lru_cache
def get_nlp() -> Language:
    """Load spaCy's small English model once. Without it, fall back to rules only."""
    try:
        return spacy.load("en_core_web_sm", disable=["lemmatizer"])
    except OSError:
        log.warning("spaCy model en_core_web_sm is not installed; using rules only.")
        return spacy.blank("en")


def entities(text: str, label: str) -> list[str]:
    """Names in `text` that spaCy labels with `label` (e.g. "ORG" or "PERSON")."""
    return [ent.text for ent in get_nlp()(text).ents if ent.label_ == label]


@lru_cache
def _skill_matcher() -> PhraseMatcher:
    """A spaCy PhraseMatcher that finds every known skill spelling, ignoring case."""
    nlp = get_nlp()
    matcher = PhraseMatcher(nlp.vocab, attr="LOWER")
    spellings = [s for s in alias_table() if s not in AMBIGUOUS]
    matcher.add("SKILL", list(nlp.tokenizer.pipe(spellings)))
    return matcher


def skills_mentioned(text: str) -> set[str]:
    """Canonical names of known skills mentioned anywhere in `text`."""
    doc = get_nlp().make_doc(text)
    table = alias_table()
    # filter_spans keeps the longest match when matches overlap ("Tailwind CSS", not "CSS").
    spans = filter_spans(_skill_matcher()(doc, as_spans=True))
    return {table[span.text.lower()] for span in spans}


# --- Shared patterns ---------------------------------------------------------

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Indian mobile numbers (+91 98765 43210) and most other formats with 10 to 13 digits.
# A run of digits with the spaces, dashes and brackets people put in phone numbers:
# "+91 98765 43210", "+91-9123456780", "(+91) 98450 12345", "+91 8017 654321", "080-2345 6789".
# The digit count is checked afterwards (see _find_phone).
PHONE = re.compile(r"(?<![\w+/.])[(+]{0,2}\d[\d \t()\-]{7,20}\d(?![\w/.%])")
URL = re.compile(r"(?:https?://)?(?:www\.)?[\w-]+(?:\.[\w-]+)+(?:/[\w./%-]*)?", re.IGNORECASE)
YEAR = re.compile(r"\b(19[89]\d|20\d\d)\b")
BULLET = re.compile(r"^\s*(?:[•●▪◦‣∙·➢➤►▸\-*–]|\d{1,2}[.)])\s*")

MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}
_MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
# One date: "Jun 2023", "June, 2023", "Jun '23", "06/2023", "05/23", "2023"
_DATE = rf"(?:{_MONTH},?\s*(?:\d{{4}}|['’`]\s?\d{{2}}(?!\d))|\d{{1,2}}/\d{{4}}|\d{{1,2}}/\d{{2}}(?!\d)|\d{{1,2}}-\d{{4}}|\d{{4}})"
_PRESENT = r"(?:present|current|currently|now|ongoing|till date|till now|to date|today|date|pursuing|expected\s+\d{4})"
# "Jun 2023 - Present", "Aug. 2024 -- Dec. 2024" (LaTeX/Markdown), "2022 to 2026", "Jan'25 – Mar'25"
DATE_RANGE = re.compile(rf"({_DATE})\s*(?:--?|–|—|to|till|until)\s*({_DATE}|{_PRESENT})", re.IGNORECASE)
SINGLE_DATE = re.compile(rf"\b{_DATE}\b", re.IGNORECASE)


def parse_date(text: str) -> date | None:
    """'Jun 2023' -> 2023-06-01;  '06/2023' -> 2023-06-01;  '2023' -> 2023-01-01;  'Present' -> None"""
    text = text.strip().lower().replace(",", " ")
    if match := re.match(rf"({_MONTH})\s*(\d{{4}})", text):
        return date(int(match.group(2)), MONTHS[match.group(1)[:3].rstrip(".")], 1)
    if match := re.match(rf"({_MONTH})\s*['’`]\s?(\d{{2}})", text):
        return date(2000 + int(match.group(2)), MONTHS[match.group(1)[:3].rstrip(".")], 1)
    if match := re.match(r"expected\s+(\d{4})", text):
        return date(int(match.group(1)), 1, 1)
    if match := re.match(r"(\d{1,2})[/-](\d{4}|\d{2})(?!\d)", text):
        month, year = int(match.group(1)), int(match.group(2))
        year = year + 2000 if year < 100 else year  # "05/23" means May 2023
        return date(year, month, 1) if 1 <= month <= 12 else None
    if match := re.match(r"(\d{4})", text):
        return date(int(match.group(1)), 1, 1)
    return None


# "May–July 2025": two months sharing one year.
_MONTH_RANGE = re.compile(rf"({_MONTH})\s*(?:-|–|—|to)\s*({_MONTH}),?\s*(\d{{4}})", re.IGNORECASE)


def find_date_range(text: str) -> tuple[date | None, date | None, str | None]:
    """Find "start - end" in a line. Returns (start, end, the matched text). End is None for "Present"."""
    if match := _MONTH_RANGE.search(text):
        year = match.group(3)
        return parse_date(f"{match.group(1)} {year}"), parse_date(f"{match.group(2)} {year}"), match.group(0)
    match = DATE_RANGE.search(text)
    if match:
        return parse_date(match.group(1)), parse_date(match.group(2)), match.group(0)
    match = SINGLE_DATE.search(text)
    if match and (YEAR.search(match.group(0)) or "/" in match.group(0)) and parse_date(match.group(0)):
        return parse_date(match.group(0)), None, match.group(0)
    return None, None, None


def is_bullet(text: str) -> bool:
    return bool(BULLET.match(text))


def strip_bullet(text: str) -> str:
    return BULLET.sub("", text).strip()


def _iso(value: date | None) -> str | None:
    return value.isoformat() if value else None


# --- Contact details (the header) --------------------------------------------


def extract_contact(header: list[Line], full_text: str) -> dict:
    """Name, e-mail, phone and profile links. Looks in the header first, then everywhere."""
    header_text = "\n".join(line.text for line in header)
    search_in = header_text if EMAIL.search(header_text) else full_text

    email = EMAIL.search(search_in)
    phone = _find_phone(header_text) or _find_phone(full_text[:1500])
    links = [m.group(0) for m in URL.finditer(search_in) if not EMAIL.search(m.group(0))]
    # A URL match can also be part of an e-mail address; drop pieces of the e-mail.
    if email:
        links = [link for link in links if link not in email.group(0)]
    linkedin = next((link for link in links if "linkedin" in link.lower()), None)
    github = next((link for link in links if "github" in link.lower()), None)
    website = next(
        (link for link in links if link not in (linkedin, github) and "." in link and len(link) > 6), None
    )

    name, name_confidence = _find_name(header)
    return {
        "name": name,
        "email": email.group(0) if email else None,
        "phone": phone,
        "linkedin": linkedin,
        "github": github,
        "website": website,
        "confidence": {
            "name": name_confidence,
            "email": 0.99 if email else 0.0,
            "phone": 0.9 if phone else 0.0,
            "linkedin": 0.95 if linkedin else 0.0,
            "github": 0.95 if github else 0.0,
            "website": 0.6 if website else 0.0,
        },
    }


def _find_phone(text: str) -> str | None:
    for line in text.splitlines():
        for match in PHONE.finditer(line):
            candidate = match.group(0).strip(" -()")
            digits = re.sub(r"\D", "", candidate)
            groups = re.findall(r"\d+", candidate)
            # A phone number has 10 to 13 digits; "2021 - 2025" or "2020 2024" (years) is not one.
            if not 10 <= len(digits) <= 13:
                continue
            if all(len(g) == 4 and g[:2] in ("19", "20") for g in groups):
                continue
            if candidate.startswith("(+") and ")" not in candidate:
                candidate = candidate[1:]
            return " ".join(candidate.split())
    return None


# Titles some students put above their name.
_DOCUMENT_TITLE = re.compile(r"^\s*(curriculum\s+vitae|resume|résumé|cv|bio\s*-?\s*data|profile)\s*$", re.IGNORECASE)


def _find_name(header: list[Line]) -> tuple[str | None, float]:
    """The student's name is normally the first, largest line at the top of page one."""
    candidates = [
        line for line in header[:8]
        if not EMAIL.search(line.text) and not re.search(r"\d{4}", line.text) and "http" not in line.text
        and not _DOCUMENT_TITLE.match(line.text)
    ]
    if not candidates:
        return None, 0.0
    # Prefer the largest text near the top.
    top = max(candidates[:3], key=lambda line: line.size)
    text = re.sub(r"^\s*name\s*[:\-]\s*", "", top.text, flags=re.IGNORECASE)
    name = re.split(r"[|,•·]|\s{3,}", text)[0].strip()
    words = name.split()
    if not (1 <= len(words) <= 5 and all(re.fullmatch(r"[A-Za-z.'-]+", w) for w in words)):
        return None, 0.0
    name = name.title() if name.isupper() else name
    # spaCy agreeing that it is a person's name raises our confidence.
    return name, 0.9 if entities(name, "PERSON") else 0.7


# --- Education ---------------------------------------------------------------

_INSTITUTION_WORDS = re.compile(
    r"\b(university|universit[a-z]+|college|institute|institution|school|academy|vidyalaya|vidyapith|vidyapeeth|"
    r"vidya\s+mandir|vidyamandir|mahavidyalaya|vishwavidyalaya|polytechnic|iit|nit|iiit|bits|iim|iiser|nsec|"
    r"high\s+school|public\s+school|convent|campus)\b",
    re.IGNORECASE,
)
# Exam boards and affiliating universities that sit in their own table column.
_BOARDS = re.compile(
    r"^(?:cbse|icse|isc|wbbse|wbchse|wbscvet|cisce|nios|state board|hsc|ssc|matriculation|bseb|bieap|upmsp|"
    r"rbse|mpbse|gseb|pseb|hbse|jac|chse|bse odisha|ahsec|seba|kseeb|tnbse|makaut|wbut|aktu|vtu|rgpv|jntu|"
    r"au|mu|du|board|university)$",
    re.IGNORECASE,
)
# The header row of an education table: "Qualification | Institute | Board | Year | Marks".
_TABLE_HEADER_WORDS = {"qualification", "qualifications", "degree", "course", "examination", "exam", "institute",
                       "institution", "school", "college", "board", "university", "year", "years", "marks",
                       "percentage", "cgpa", "gpa", "score", "result", "grade", "passing", "of", "and", "class",
                       "stream", "board/university", "duration", "aggregate", "specialization", "branch", "name"}
_DEGREE = re.compile(
    r"\b(b\.?\s?tech|m\.?\s?tech|b\.?\s?e\.?|m\.?\s?e\.?|b\.?\s?sc|m\.?\s?sc|bca|mca|mba|bba|b\.?\s?com|ph\.?\s?d|"
    r"diploma|bachelor[a-z]*|master[a-z]*|higher secondary|senior secondary|secondary|hsc|ssc|"
    r"class\s*(?:x|xii|10|12)(?:th)?|(?:10|12)th|std\.?\s*(?:x|xii|10|12)|x(?:ii)?th|cbse|icse|isc|wbbse|wbchse|"
    r"aissce|aisse|sslc|puc|pre-university|intermediate|matriculation|madhyamik|uchha madhyamik|"
    r"b\.?\s?arch|b\.?\s?pharm|m\.?\s?pharm|b\.?\s?des|llb|ll\.?b|m\.?\s?a\.?|b\.?\s?a\.?(?=\s|,|\(|$)|"
    r"pgdm|pgdba|m\.?\s?com|ca\s+inter|ca\s+foundation|bba|bms|bcom|btech|mtech|bsc|msc|be|me(?=\s*\())\b",
    re.IGNORECASE,
)
# "CGPA: 8.62/10", "GPA 3.6/4.0", "CPI - 8.1", "SGPA 9", "OGPA: 7.9 / 10"
_CGPA = re.compile(r"(?:c?gpa|sgpa|dgpa|ogpa|cpi|cqpi|spi|ygpa)\s*(?:of\s*)?[:\-–]?\s*(\d{1,2}(?:\.\d{1,3})?)"
                   r"(?:\s*(?:/|out\s+of)\s*(10|4|5)(?:\.0+)?)?", re.IGNORECASE)
# "8.62/10", "3.7 / 4.0", "8.21 CGPA"
_CGPA_AFTER = re.compile(r"(\d{1,2}\.\d{1,3})\s*/\s*(10|4|5)(?:\.0+)?\b|(\d{1,2}\.\d{1,3})\s*(?:c?gpa|cpi|sgpa|dgpa|ygpa|ogpa)",
                         re.IGNORECASE)
_PERCENT = re.compile(r"(\d{2}(?:\.\d{1,2})?)\s*%|(?:percentage|marks|aggregate)\s*[:\-]?\s*(\d{2}(?:\.\d{1,2})?)\b",
                      re.IGNORECASE)
# "2022-26" or "2022 – 26": a start year with a short end year.
_SHORT_YEAR_RANGE = re.compile(r"\b((?:19|20)\d\d)\s*(?:-|–|—|to)\s*(\d\d)\b(?!\s*[/%.])")


def extract_education(lines: list[Line]) -> list[dict]:
    """One entry per institution or degree, with years and CGPA / percentage."""
    entries: list[dict] = []
    current: dict | None = None
    for line in lines:
        text = strip_bullet(line.text)
        if not text or _is_table_header(text):
            continue
        institution = _institution_in(text)
        degree = _DEGREE.search(text)
        # A new institution or a second degree means a new entry has started.
        starts_new = current is None or (institution and current["institution"]) or (
            degree and current["degree"] and not institution
        )
        if starts_new and (institution or degree or current is None):
            current = {
                "institution": None, "degree": None, "start_year": None, "end_year": None,
                "score": None, "score_type": None, "confidence": 0.6,
            }
            entries.append(current)
        assert current is not None
        if institution and not current["institution"]:
            current["institution"] = institution
            current["confidence"] = 0.85
        if degree and not current["degree"]:
            current["degree"] = _degree_text(text, degree, institution)
        years = [int(y) for y in YEAR.findall(text)]
        if len(years) == 1 and (short := _SHORT_YEAR_RANGE.search(text)):
            years = [int(short.group(1)), int(short.group(1)[:2] + short.group(2))]
        if not years and (found := DATE_RANGE.search(text)):
            # Short dates such as "05/23 - 05/27" have no four-digit year in the text.
            years = [d.year for d in (parse_date(found.group(1)), parse_date(found.group(2))) if d]
        if years:
            if len(years) >= 2:
                current["start_year"], current["end_year"] = years[0], years[-1]
            else:
                current["end_year"] = current["end_year"] or years[0]
        if current["score"] is None:
            score, score_type, original = _score_in(text)
            current["score"], current["score_type"] = score, score_type
            if original:
                current["original_score"] = original
    # Drop lines that were neither an institution nor a degree.
    return [e for e in entries if e["institution"] or e["degree"]]


def _is_table_header(text: str) -> bool:
    """True for the first row of an education table, e.g. 'Degree | Institute | Year | CGPA'."""
    if re.search(r"\d", text):
        return False
    words = re.findall(r"[a-z/]+", text.lower())
    known = sum(1 for w in words if w in _TABLE_HEADER_WORDS or w.split("/")[0] in _TABLE_HEADER_WORDS)
    return len(words) >= 3 and known >= max(3, len(words) - 1)


def _cells(text: str) -> list[str]:
    return [c.strip() for c in re.split(rf"{COLUMN_SEPARATOR}+|\s+\|\s+|\t", text) if c.strip()]


def _institution_in(text: str) -> str | None:
    """The part of the line that names the school or college."""
    if not _INSTITUTION_WORDS.search(text):
        cells = _cells(text)
        if len(cells) >= 3 and _DEGREE.search(text):
            # A table row: "B.Tech | Techno Main Salt Lake | 2026 | 8.45". The institution is the
            # cell that is not the degree, a board, a year or a score.
            candidates = [
                cell for cell in cells
                if not (_DEGREE.search(cell) or _BOARDS.match(cell) or re.search(r"\d", cell)
                        or len(cell.split()) < 2 or cell.isupper() and len(cell) <= 8)
            ]
            if candidates:
                # A specialisation cell ("Data Science") can sit next to it; the name is usually longer.
                return _clean(_strip_location(max(candidates, key=len)))
        # No keyword such as "College": ask spaCy, but only on lines without a degree,
        # because spaCy often mistakes "Class XII" or "CBSE" for an organisation.
        # "12th passed from UP Board in 2021", "B.Sc. from Presidency, Kolkata"
        if found := re.search(r"\bfrom\s+(?:the\s+)?([A-Z][\w.&'\- ]+?)(?=\s+(?:in|with|during|securing|scoring)\b|,|\(|$)",
                              text):
            return _clean(found.group(1))
        if _DEGREE.search(text):
            return None
        orgs = entities(text, "ORG")
        return orgs[0] if orgs else None
    # Split the line on common separators and keep the piece with the keyword.
    parts = re.split(rf"\s+[|–—-]{{1,2}}\s+|,\s+(?=[A-Z])|\t|\s{{3,}}|;\s*", text)
    for i, part in enumerate(parts):
        # "Anna University, College of Engineering Guindy": a college named after its university.
        if (i + 1 < len(parts) and _INSTITUTION_WORDS.search(part) and _INSTITUTION_WORDS.search(parts[i + 1])
                and f"{part}, {parts[i + 1]}" in text and not _DEGREE.search(parts[i + 1])):
            part = f"{part}, {parts[i + 1]}"
        if _INSTITUTION_WORDS.search(part) and not _BOARDS.match(part.strip()):
            # "B.Tech (CSE) from Heritage Institute of Technology in 2025 with 72%" -> the name only.
            part = re.split(r"\s+(?:from|at)\s+", part)[-1]
            part = re.sub(r"\s+(?:in|with|during|securing|scoring)\s+(?:\d|the\s+year).*$", "", part)
            part = re.sub(r"\(\s*(?:affiliated|under|makaut|wbut|aktu|vtu|autonomous)[^)]*\)?", "", part,
                          flags=re.IGNORECASE)
            return _clean(_strip_location(YEAR.sub("", DATE_RANGE.sub("", part))))
    return _clean(text)


def _degree_text(text: str, match: re.Match, institution: str | None) -> str:
    """The degree part of a line, e.g. 'B.Tech in Information Technology'."""
    piece = text
    if institution and institution in piece:
        piece = piece.replace(institution, " ")
    # "12th passed from UP Board in 2021" -> "12th"
    piece = re.split(r"\s+(?:from|at)\s+", piece)[0]
    piece = re.sub(r"\s+(?:passed|completed|pursuing|with|in)\s*$", "", piece.strip(" ,.;"))
    for pattern in (DATE_RANGE, _CGPA, _CGPA_AFTER, _PERCENT, YEAR):
        piece = pattern.sub(" ", piece)
    parts = [p.strip(" ,|-–;") for p in re.split(r"\s+(?:[|–—]|--)\s+|\s{3,}|\t|;\s+", piece)]
    for part in parts:
        if _DEGREE.search(part):
            part = re.sub(r"\(\s*\)", "", part)  # brackets left empty after removing a year
            return " ".join(part.split())
    return match.group(0)


def _score_in(text: str) -> tuple[float | None, str | None, str | None]:
    """(score, "cgpa" or "percentage", the original text if it was converted).

    A GPA out of 4 or 5 is converted to the 10-point scale used in India (3.6/4 -> 9.0),
    and the original is kept so the review screen can show it.
    """
    value, scale = None, None
    if match := _CGPA.search(text):
        value, scale = float(match.group(1)), match.group(2)
    elif match := _CGPA_AFTER.search(text):
        value = float(match.group(1) or match.group(3))
        scale = match.group(2)
    if value is not None:
        if scale in ("4", "5") or (scale is None and value <= 4.0 and re.search(r"\bgpa\b", text, re.IGNORECASE)
                                   and not re.search(r"c\s*gpa", text, re.IGNORECASE)):
            out_of = float(scale or 4)
            return round(value * 10 / out_of, 2), "cgpa", f"{value:g}/{out_of:g}"
        if value <= 10:
            return value, "cgpa", None
    if match := _PERCENT.search(text):
        found = float(match.group(1) or match.group(2))
        if 30 <= found <= 100:
            return found, "percentage", None
    # A bare score cell in a table row: "Class X | DPS | CBSE | 2020 | 95.2"
    cells = _cells(text)
    if len(cells) >= 3 and re.fullmatch(r"\d{1,2}\.\d{1,2}", cells[-1]):
        found = float(cells[-1])
        return (found, "cgpa", None) if found <= 10 else (found, "percentage", None)
    return None, None, None


# --- Skills section ----------------------------------------------------------


def extract_skills(lines: list[Line], full_text: str) -> list[dict]:
    """Skills listed in the skills section, plus known skills mentioned elsewhere."""
    found: dict[str, dict] = {}
    for line in lines:
        text = strip_bullet(line.text)
        # "Languages: Python, Java" -> drop the label before the colon.
        if ":" in text:
            text = text.split(":", 1)[1]
        # "AWS (EC2, S3)" -> "AWS, EC2, S3": items in brackets are skills too.
        text = re.sub(r"\(([^)]*)\)", r", \1", text)
        for piece in re.split(r"[,|;•·●▪]|\s{2,}", text):
            for name, known in _skill_pieces(piece):
                if name.lower() not in found:
                    found[name.lower()] = {
                        "name": name,
                        "known": known,
                        "source": "skills_section",
                        "confidence": 0.95 if known else 0.5,
                    }
    # Known skills used in projects or experience but not listed under "Skills".
    for name in sorted(skills_mentioned(full_text)):
        if name.lower() not in found:
            found[name.lower()] = {"name": name, "known": True, "source": "mentioned", "confidence": 0.75}
    return list(found.values())


# Words that are not skills when they appear alone in a skills list.
_NOT_SKILLS = {"etc", "and more", "others", "basic", "basics", "intermediate", "advanced", "beginner", "familiar",
               "proficient", "knowledge", "good", "excellent", "working knowledge", "and", "with", "of", "in"}


def _skill_pieces(piece: str) -> list[tuple[str, bool]]:
    """One item of a skills list -> one or more (name, known) skills.

    A known name is kept whole ("CI/CD", "A/B Testing", "Data Structures and Algorithms");
    otherwise "/" and "and" separate skills ("HTML/CSS" -> HTML, CSS).
    """
    piece = re.sub(r"^\s*(?:basic|basics of|intermediate|advanced|proficient in|familiar with|knowledge of)\s+", "",
                   piece.strip(" .()*-–:"), flags=re.IGNORECASE).strip()
    if not piece or piece.lower() in _NOT_SKILLS or len(piece) > 40 or len(piece.split()) > 4:
        return []
    name, known = normalise_skill(piece)
    if known:
        return [(name, True)]
    parts = [p.strip(" .()") for p in re.split(r"/|\band\b|&", piece) if p.strip(" .()")]
    if len(parts) > 1:
        results = [normalise_skill(p) for p in parts]
        # Split only when it helps: "HTML/CSS" -> both known; "Client/Server" stays as it is.
        if sum(known for _, known in results) >= len(results) - 1 and all(len(p) > 1 for p in parts):
            return [r for r in results if r[0].lower() not in _NOT_SKILLS]
    if re.fullmatch(r"[\d\W]+", piece):
        return []
    return [(name, False)]


# --- Projects, experience and other lists of entries -------------------------


def _group_entries(lines: list[Line]) -> list[tuple[list[Line], list[str]]]:
    """Group lines into entries: (title lines, description lines).

    An entry starts with one or more non-bullet lines (the title, company, dates)
    followed by bullet points. A short or bold non-bullet line after bullets starts the
    next entry; a line starting in lower case continues the previous bullet point.
    """
    groups: list[tuple[list[Line], list[str]]] = []
    for line in lines:
        text = line.text.strip()
        if not text:
            continue
        bullet = is_bullet(text)
        if bullet and _bullet_is_title(line, text):
            # "1. Online Blood Bank System" in bold, or "• Web Intern – Acme (Jan 2025 – Mar 2025)":
            # numbered or bulleted titles, not description points.
            groups.append(([replace(line, text=strip_bullet(text))], []))
            continue
        if bullet:
            if not groups:
                groups.append(([], []))
            groups[-1][1].append(strip_bullet(text))
            continue
        current = groups[-1] if groups else None
        # Titles start with a capital letter or digit; "vulnerabilities with ..." is a wrapped line.
        title_like = not text[:1].islower() and (line.bold or (len(text.split()) <= 14 and not text.endswith(".")))
        if current is None or (current[1] and title_like):
            groups.append(([line], []))
        elif current[1]:
            # A wrapped bullet point continues on the next line.
            current[1][-1] += " " + text
        elif len(current[0]) < 3 and title_like:
            current[0].append(line)
        else:
            current[1].append(text)
    return groups


def _bullet_is_title(line: Line, text: str) -> bool:
    body = strip_bullet(text)
    words = len(body.split())
    if _TITLE_LABEL.match(body):
        return True
    if line.bold and words <= 14 and not body.endswith("."):
        return True
    # A short bullet holding a date range and a role or company, with no verb-led sentence.
    if words <= 22 and DATE_RANGE.search(body) and (_ROLE_WORDS.search(body) or _COMPANY_WORDS.search(body)):
        return True
    return False


_TECH_LABEL = re.compile(
    r"^(?:tech(?:nologies|nology)?(?:\s*stack)?(?:\s*used)?|tools(?:\s*(?:used|and\s+technologies))?|"
    r"built\s*(?:with|using)|stack|skills\s*used|languages\s*used|software\s*used|environment|platform)"
    r"\s*[:\-–]\s*(.+)$",
    re.IGNORECASE,
)
_TITLE_LABEL = re.compile(r"^(?:project\s+)?(?:title|name)\s*[:\-–]\s*", re.IGNORECASE)
_DESCRIPTION_LABEL = re.compile(r"^(?:description|details|summary|about|overview|objective)\s*[:\-–]\s*",
                                re.IGNORECASE)
_URL_IN_TITLE = re.compile(r"\(?\s*(?:https?://|www\.|github\.com|gitlab\.com)\S*\s*\)?|\[?\b(?:link|github|demo|live|code)\]?\s*$",
                           re.IGNORECASE)


_ADVISOR = re.compile(r"^(?:prof\.?|professor|dr\.?|guide|mentor|advisor|supervisor|under)\b", re.IGNORECASE)


def extract_projects(lines: list[Line]) -> list[dict]:
    projects = []
    for title_lines, description in _group_entries(lines):
        if not title_lines:
            if projects:
                projects[-1]["description"] = _join(projects[-1]["description"], description)
            continue
        title = _URL_IN_TITLE.sub(" ", _TITLE_LABEL.sub("", title_lines[0].text)).strip()
        tech_stack = None
        lead_in = None
        # "Urdu OCR: CRNN model in PyTorch for printed Urdu text" -> title, and a description sentence.
        if ":" in title and len(title.split(":", 1)[1].split()) > 5 and not _looks_like_skills(title.split(":", 1)[1]):
            title, lead_in = (t.strip() for t in title.split(":", 1))
        # "Hotel Booking API (Java, Spring Boot, MySQL)": a list of skills in brackets is the tech stack.
        if (bracket := re.search(r"\s*[(\[]([^()\[\]]+)[)\]]\s*$", title)) and _looks_like_skills(bracket.group(1)):
            tech_stack = bracket.group(1).strip()
            title = title[: bracket.start()].strip()
        # "Smart Attendance | Python, OpenCV | Jan 2024"
        # Split on "|" and wide gaps only: a dash is often part of the name ("QuiDiet – Quantum ...").
        parts = [p.strip() for p in re.split(r"\s+\|\s+|\s{3,}", title) if p.strip()]
        parts = [p for p in parts if not DATE_RANGE.fullmatch(p) and not SINGLE_DATE.fullmatch(p)]
        # Drop the guide's name, e.g. "Prof. A. Sen" or "Mentor: Dr. Roy".
        parts = [p for p in parts if not _ADVISOR.match(p)]
        if parts:
            title = parts[0]
            # The second piece is the tech stack if it is a list or starts with a known skill.
            if len(parts) > 1 and ("," in parts[1] or normalise_skill(parts[1].split(",")[0])[1]):
                tech_stack = parts[1]
            elif ":" in title and _looks_like_skills(title.split(":", 1)[1]) and not tech_stack:
                # "Gitlytics: Python, FastAPI, React"
                title, tech_stack = (t.strip() for t in title.split(":", 1))
        # Extra lines under the title, or a "Tech stack:" bullet.
        other_text = [line.text for line in title_lines[1:]]
        kept = []
        for text in other_text + description:
            if match := _TECH_LABEL.match(text.strip()):
                tech_stack = match.group(1).strip()
            elif not (DATE_RANGE.fullmatch(text.strip()) or SINGLE_DATE.fullmatch(text.strip())):
                kept.append(_DESCRIPTION_LABEL.sub("", text))
        if lead_in:
            kept.insert(0, lead_in)
        projects.append({
            "title": title.strip(" :"),
            "description": "\n".join(kept) or None,
            "tech_stack": tech_stack,
            "confidence": 0.8 if title_lines[0].bold or kept else 0.6,
        })
    return projects


def _looks_like_skills(text: str) -> bool:
    """'Java, Spring Boot, MySQL' or 'PyTorch' -> True;  'Open-Source Contribution' -> False."""
    items = [i.strip() for i in re.split(r"[,/|;]|\band\b", text) if i.strip()]
    if not items:
        return False
    known = sum(1 for i in items if normalise_skill(i)[1])
    return known >= 1 and known >= len(items) / 2


_ROLE_WORDS = re.compile(
    r"\b(intern|interns|internship|trainee|training|developer|engineer|analyst|assistant|associate|consultant|"
    r"lead|manager|designer|researcher|research|volunteer|apprentice|apprenticeship|scientist|programmer|"
    r"tester|member|coordinator|fellow|fellowship|head|president|secretary|director|founder|co-founder|"
    r"executive|officer|specialist|administrator|architect|technician|teaching|tutor|mentor|freelancer|"
    r"freelance|contributor|ambassador|representative|captain|convenor|sde|swe|sde-?\d|summer\s+intern)\b",
    re.IGNORECASE,
)
# Words that mark a company name ("Ardent Computech Pvt. Ltd.", "Zoho Corporation").
_COMPANY_WORDS = re.compile(
    r"\b(pvt|private|ltd|limited|llp|llc|inc|corp|corporation|company|co\.|technologies|technology|solutions|"
    r"services|systems|labs?|software|consultancy|consulting|infotech|group|industries|bank|enterprises|"
    r"global|international|foundation|startup|ventures|studios?|institute|university|college|organisation|"
    r"organization|ngo|agency|motors|steel|securities|capital|partners|associates)\b",
    re.IGNORECASE,
)

# Places that often follow a company name: "Ericsson, Kolkata, India" or "Infosys - Mysuru".
_PLACES = {
    "india", "remote", "onsite", "hybrid", "work from home", "wfh", "usa", "us", "uk", "united states",
    "united kingdom", "germany", "france", "singapore", "canada", "australia", "uae", "dubai", "japan",
    "netherlands", "ireland", "london", "paris", "berlin", "new york", "san francisco", "seattle", "toronto",
    "kolkata", "calcutta", "mumbai", "bombay", "delhi", "new delhi", "bengaluru", "bangalore", "chennai",
    "madras", "hyderabad", "pune", "ahmedabad", "gurgaon", "gurugram", "noida", "greater noida", "jaipur",
    "lucknow", "kanpur", "nagpur", "indore", "bhopal", "patna", "ranchi", "jamshedpur", "bhubaneswar",
    "cuttack", "guwahati", "shillong", "siliguri", "durgapur", "asansol", "kharagpur", "howrah", "salt lake",
    "kochi", "cochin", "trivandrum", "thiruvananthapuram", "kozhikode", "calicut", "coimbatore", "madurai",
    "tiruchirappalli", "trichy", "vellore", "mysuru", "mysore", "mangaluru", "mangalore", "hubli", "belgaum",
    "visakhapatnam", "vizag", "vijayawada", "warangal", "goa", "panaji", "surat", "vadodara", "baroda",
    "rajkot", "chandigarh", "mohali", "ludhiana", "amritsar", "dehradun", "roorkee", "shimla", "jammu",
    "srinagar", "varanasi", "prayagraj", "allahabad", "agra", "meerut", "ghaziabad", "faridabad", "raipur",
    "bilaspur", "nashik", "aurangabad", "thane", "navi mumbai", "manipal", "pilani", "gandhinagar", "jodhpur",
    "udaipur", "kota", "ajmer", "dhanbad", "bokaro", "gaya", "agartala", "imphal", "aizawl", "kohima",
    "itanagar", "gangtok", "port blair", "puducherry", "pondicherry", "west bengal", "wb", "maharashtra",
    "karnataka", "tamil nadu", "kerala", "telangana", "andhra pradesh", "uttar pradesh", "up", "bihar",
    "jharkhand", "odisha", "orissa", "assam", "gujarat", "rajasthan", "punjab", "haryana", "madhya pradesh",
    "mp", "chhattisgarh", "uttarakhand", "himachal pradesh", "meghalaya", "tripura", "sikkim", "ncr",
    "delhi ncr", "bengaluru urban", "garia", "kalyani", "barasat", "rajarhat", "new town", "sector v",
}


def _strip_location(text: str | None) -> str | None:
    """'KIIDO - CALCUL.AI, PARIS, FRANCE (REMOTE)' -> 'KIIDO - CALCUL.AI';  'Infosys, Mysuru' -> 'Infosys'."""
    if not text:
        return text
    text = re.sub(r"\s*\((?:remote|onsite|on-site|hybrid|wfh|work from home)\)\s*$", "", text, flags=re.IGNORECASE)
    # Drop trailing pieces that are places, one at a time: ", France", ", Paris", " - Mysuru".
    while match := re.search(r"(?:,\s*|\s+[–—-]\s+)([^,–—-]+)$", text):
        if match.group(1).strip(" .").lower() not in _PLACES:
            break
        text = text[: match.start()].rstrip()
    return text.strip(" ,–—-") or None


def extract_experience(lines: list[Line]) -> list[dict]:
    items = []
    for title_lines, description in _group_entries(lines):
        if not title_lines:
            if items:
                items[-1]["description"] = _join(items[-1]["description"], description)
            continue
        header = "  |  ".join(line.text for line in title_lines)
        start, end, date_text = find_date_range(header)
        if date_text:
            header = header.replace(date_text, " ")
            header = re.sub(r"\(\s*\)|\[\s*\]", " ", header)  # brackets left empty after removing the dates
        if len(title_lines) > 1:
            # Role and organisation on separate lines, e.g. "ERICSSON, KOLKATA" then "Summer intern".
            role, organization, confidence = _role_and_organization_from_lines(
                [line.text.replace(date_text or "\0", " ") for line in title_lines]
            )
        else:
            role, organization, confidence = _role_and_organization(header)
        if not description and not date_text and items and not _ROLE_WORDS.search(header):
            # A stray line between entries, e.g. a location under the company: keep it with the previous one.
            continue
        items.append({
            "organization": _strip_location(organization),
            "role_title": role,
            "start_date": _iso(start),
            "end_date": _iso(end),
            "description": "\n".join(description) or None,
            "confidence": confidence,
        })
    return [item for item in items if item["organization"] or item["role_title"]]


def _role_and_organization_from_lines(texts: list[str]) -> tuple[str | None, str | None, float]:
    """One line names the role (it has a word such as Intern or Engineer), another the organisation."""
    texts = [_clean(re.sub(r"\(\s*\)", " ", t.split(COLUMN_SEPARATOR)[0])) for t in texts]
    texts = [t for t in texts if t and not re.fullmatch(r"[\W\d]*", t)]
    # A line that is only a place ("Kolkata", "Remote") is the location, not the company.
    texts = [t for t in texts if _strip_location(f"x, {t}") != "x"] or texts
    if len(texts) == 1:
        return _role_and_organization(texts[0])
    # The role line has a word such as Intern or Engineer and no company word; a line with both
    # ("Backend Developer Intern, Zoho Corporation") is split on its own.
    role = next((t for t in texts if _ROLE_WORDS.search(t) and not _COMPANY_WORDS.search(t)), None) \
        or next((t for t in texts if _ROLE_WORDS.search(t)), None)
    if role is None:
        return _role_and_organization("  |  ".join(texts))
    others = [t for t in texts if t != role]
    other = next((t for t in others if _COMPANY_WORDS.search(t)), None) or (others[0] if others else None)
    if other and _strip_location(other) is None:
        other = None
    if other is None or (_COMPANY_WORDS.search(role) and len(others) == 0):
        return _role_and_organization(role)
    # "ERICSSON, KOLKATA, INDIA" -> "ERICSSON": the places after the name are the location.
    organization = _clean(_strip_location(other))
    if organization and organization.lower() in _PLACES:
        organization = None
    return role, organization, 0.85 if organization else 0.5


def _role_and_organization(header: str) -> tuple[str | None, str | None, float]:
    """Split a header like 'Software Intern, Acme Pvt Ltd' or 'Acme | Web Developer Intern'."""
    if " at " in header:
        role, organization = header.split(" at ", 1)
        # "6 months internship as Java Developer Intern at Ducat India" -> the role after "as".
        role = re.split(r"\s+as\s+(?:an?\s+)?", role)[-1]
        return _clean(role), _clean(_strip_location(_clean(organization.rstrip(". ")))), 0.85
    parts = [_clean(p) for p in re.split(r"\s+[|–—@]\s+|\s+--\s+|,\s+|\s+-\s+|\s{3,}|\t", header)]
    parts = [p for p in parts if p and p.lower().strip(" .") not in _PLACES]
    if not parts:
        return None, None, 0.3
    role = next((p for p in parts if _ROLE_WORDS.search(p) and not _COMPANY_WORDS.search(p)), None) \
        or next((p for p in parts if _ROLE_WORDS.search(p)), None)
    others = [p for p in parts if p != role]
    # spaCy's organisation detector helps pick the company among the other pieces.
    orgs = set(entities(header, "ORG"))
    organization = next((p for p in others if any(o in p or p in o for o in orgs)), None)
    if organization is None and others:
        # No organisation recognised: keep all the remaining pieces, e.g. "Data Lab, ABC College".
        organization = ", ".join(others)
    confidence = 0.8 if role and organization else 0.5
    return role, organization, confidence


def _clean(text: str | None) -> str | None:
    text = " ".join((text or "").split()).strip(" ,|-–—:")
    return text or None


def _join(existing: str | None, more: list[str]) -> str | None:
    lines = ([existing] if existing else []) + more
    return "\n".join(lines) or None


# --- Certifications and achievements -----------------------------------------

_ISSUERS = [
    "Coursera", "Udemy", "NPTEL", "edX", "Google", "AWS", "Amazon", "Microsoft", "IBM", "Cisco", "Oracle",
    "HackerRank", "LinkedIn Learning", "freeCodeCamp", "Meta", "Infosys Springboard", "Great Learning",
    "Simplilearn", "Kaggle", "DataCamp", "Udacity", "Red Hat", "Salesforce", "MongoDB", "Swayam",
    "Internshala", "GeeksforGeeks", "Scaler", "Codecademy", "NVIDIA", "Deeplearning.ai",
]


_ISSUER_SEPARATOR = re.compile(r"\s(?:by|from|[-–—|])\s+[^|–—-]+$|\([^)]+\)\s*$")


def _continues_certificate(last: dict, previous: Line | None, line: Line, text: str) -> bool:
    """True when `line` is the rest of the previous certificate's name, wrapped onto a new line."""
    if previous is None or is_bullet(previous.text) or is_bullet(line.text) or last.get("issue_date"):
        return False
    if _ISSUER_SEPARATOR.search(previous.text) or not (separator := _ISSUER_SEPARATOR.search(text)):
        return False
    return len(text[: separator.start()].split()) <= 3


def extract_certifications(lines: list[Line]) -> list[dict]:
    items = []
    previous: Line | None = None
    for line in lines:
        text = strip_bullet(line.text)
        if not text:
            continue
        if items and not is_bullet(line.text) and text[:1].islower():
            items[-1]["name"] += " " + text  # wrapped line
            continue
        if items and _continues_certificate(items[-1], previous, line, text):
            # A narrow column wrapped the name: "Google Data Analytics" / "Certificate – Coursera".
            text = items.pop()["name"] + " " + text
        previous = line
        start, _, date_text = find_date_range(text)
        if date_text:
            text = _clean(text.replace(date_text, " ")) or ""
        name, issuer = text, None
        if match := re.search(r"\s(?:by|from|[-–—|])\s+([^|–—-]+)$", text):
            name, issuer = text[: match.start()], match.group(1)
        elif match := re.search(r"\(([^)]+)\)\s*$", text):
            name, issuer = text[: match.start()], match.group(1)
        else:
            issuer = next((i for i in _ISSUERS if re.search(rf"\b{re.escape(i)}\b", text, re.IGNORECASE)), None)
        name = _clean(name)
        if not name:
            continue
        items.append({
            "name": name,
            "issuer": _clean(issuer),
            "issue_date": _iso(start),
            "confidence": 0.85 if issuer else 0.65,
        })
    return items


def extract_achievements(lines: list[Line]) -> list[dict]:
    items: list[dict] = []
    for line in lines:
        text = strip_bullet(line.text)
        if not text:
            continue
        if items and not is_bullet(line.text) and text[:1].islower():
            items[-1]["text"] += " " + text  # a long point wrapped onto the next line
        else:
            items.append({"text": text, "confidence": 0.8})
    return items
