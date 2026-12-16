"""Module 4: the indicative Resume Quality Score and ATS-style Compatibility Score.

IMPORTANT: these are GradFolio's own rule-based checks, written for student resumes.
They are a guide for improving a resume, not the score of any commercial Applicant
Tracking System (every company's ATS works differently). The UI says so next to the scores.

How a score is worked out:

1. Each check looks at one thing (for example "has at least 2 projects") and gives a
   value from 0 (not met) to 1 (fully met). Partly met gives something in between.
2. Each check has a weight, read from scoring_weights.json (or SCORING_WEIGHTS_PATH).
3. Score = sum(weight x value) / sum(weights) x 100, rounded to one decimal place.

- The **Resume Quality Score** asks "is the resume complete and well written?" It uses the
  data the student verified on the review screen, so corrections count.
- The **ATS-style score** asks "can software read this file reliably?" It uses the layout
  facts PyMuPDF found in the PDF (text layer, headings, columns, fonts, images, pages).

Every check comes back with a short explanation and, if not fully met, a suggestion.

On top of the two scores, every bullet point gets its own feedback (see bullets.py):
what is good about it, what to fix and how. That list is returned as `bullet_feedback`.
"""

import json
import re
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path

from app.core.config import get_settings
from app.resume.bullets import FIRST_PERSON, opening_verb, review_points
from app.resume.entities import DATE_RANGE, skills_mentioned
from app.resume.parser import EXPECTED_SECTIONS
from app.resume.skills import category_of

DEFAULT_WEIGHTS_FILE = Path(__file__).with_name("scoring_weights.json")

DISCLAIMER = (
    "Indicative scores from GradFolio's own rule-based checks. "
    "They are a guide to improve your resume, not the result of any company's ATS."
)

NUMBER = re.compile(r"\d")


@dataclass
class Check:
    id: str
    label: str  # what is checked, shown to the student
    weight: float
    value: float  # 0 to 1
    detail: str  # what we found
    suggestion: str | None  # how to improve; None when the check is fully met

    @property
    def passed(self) -> bool:
        return self.value >= 0.999


# --- Weights -----------------------------------------------------------------


@lru_cache
def load_weights(path: str | None = None) -> dict:
    """Read the weights file. With no path, use SCORING_WEIGHTS_PATH or the default file."""
    chosen = path or get_settings().scoring_weights_path or DEFAULT_WEIGHTS_FILE
    with open(chosen, encoding="utf-8") as file:
        weights = json.load(file)
    for group in ("quality", "ats", "limits"):
        if group not in weights:
            raise ValueError(f"Scoring weights file {chosen} has no '{group}' section")
    return weights


def _total(checks: list[Check]) -> float:
    total_weight = sum(c.weight for c in checks)
    if total_weight == 0:
        return 0.0
    return round(100 * sum(c.weight * c.value for c in checks) / total_weight, 1)


def _ratio(have: float, want: float) -> float:
    """have / want, capped at 1. Used for "at least N" checks."""
    return 1.0 if want <= 0 else min(have / want, 1.0)


# --- Public entry point ------------------------------------------------------


def score_resume(verified: dict, parsed: dict, weights: dict | None = None) -> dict:
    """Both scores with their checks, ready to store and to send to the frontend."""
    weights = weights or load_weights()
    points = review_points(verified)
    quality = quality_checks(verified, parsed, weights, points)
    ats = ats_checks(verified, parsed, weights)
    return {
        "quality_score": _total(quality),
        "ats_score": _total(ats),
        "quality_checks": [asdict(c) | {"passed": c.passed} for c in quality],
        "ats_checks": [asdict(c) | {"passed": c.passed} for c in ats],
        "bullet_feedback": points["points"],
        "bullet_summary": points["summary"],
        "disclaimer": DISCLAIMER,
    }


def feedback_summary(result: dict, limit: int = 4) -> str:
    """Top suggestions as plain text, for `resume_analyses.feedback_text`."""
    failed = [c for c in result["quality_checks"] + result["ats_checks"] if c["suggestion"]]
    failed.sort(key=lambda c: c["weight"] * (1 - c["value"]), reverse=True)
    lines = [f"- {c['suggestion']}" for c in failed[:limit]]
    # The weakest bullet point, quoted, so the student knows exactly where to start.
    weakest = min(result.get("bullet_feedback", []), key=lambda b: b["score"], default=None)
    if weakest and weakest["issues"]:
        short = weakest["text"] if len(weakest["text"]) <= 70 else weakest["text"][:67] + "..."
        lines.append(f"- Rewrite \u201c{short}\u201d: {weakest['issues'][0]['message']}")
    if not lines:
        return "Every check passed. Keep your resume up to date as you add new work."
    return "\n".join(lines)


# --- Resume Quality checks ---------------------------------------------------


def _bullet_lines(verified: dict) -> list[str]:
    """The descriptive lines a reader judges: project, experience and achievement points."""
    lines: list[str] = []
    for item in verified.get("projects", []) + verified.get("experience", []):
        lines += [ln.strip() for ln in (item.get("description") or "").splitlines() if ln.strip()]
    lines += [a.strip() for a in verified.get("achievements", []) if a.strip()]
    return lines


def quality_checks(verified: dict, parsed: dict, weights: dict, points: dict | None = None) -> list[Check]:
    w, limits = weights["quality"], weights["limits"]
    points = points or review_points(verified)
    contact = verified.get("contact", {})
    skills = verified.get("skills", [])
    projects = verified.get("projects", [])
    experience = verified.get("experience", [])
    lines = _bullet_lines(verified)
    checks: list[Check] = []

    # Contact details: e-mail and phone are essential; a LinkedIn or GitHub link helps.
    has = [bool(contact.get("email")), bool(contact.get("phone")), bool(contact.get("linkedin") or contact.get("github"))]
    value = 0.4 * has[0] + 0.4 * has[1] + 0.2 * has[2]
    missing = [name for name, ok in zip(["e-mail", "phone number", "LinkedIn or GitHub link"], has) if not ok]
    checks.append(Check("contact_details", "Contact details", w["contact_details"], value,
                        "Missing: " + ", ".join(missing) if missing else "E-mail, phone and a profile link found",
                        f"Add your {', '.join(missing)} at the top." if missing else None))

    # Education with a score (CGPA or percentage) and the year.
    education = verified.get("education", [])
    complete = [e for e in education if e.get("institution") and e.get("degree")]
    with_score = [e for e in complete if e.get("score") is not None and e.get("end_year")]
    value = 0.0 if not education else (1.0 if with_score else 0.6 if complete else 0.3)
    checks.append(Check("education", "Education details", w["education"], value,
                        f"{len(education)} entr{'y' if len(education) == 1 else 'ies'}, {len(with_score)} with year and CGPA/percentage",
                        None if value == 1 else "List your degree and college with the year and your CGPA or percentage."))

    # Enough technical skills (soft skills such as "Communication" do not count here).
    technical = [s for s in skills if category_of(s) != "soft"]
    want = limits["good_skill_count"]
    checks.append(Check("skills", "Technical skills listed", w["skills"], _ratio(len(technical), want),
                        f"{len(technical)} technical skills",
                        None if len(technical) >= want else f"List at least {want} technical skills you can discuss in an interview."))

    # Projects, and whether they are described properly.
    want = limits["good_project_count"]
    checks.append(Check("projects", "Projects", w["projects"], _ratio(len(projects), want),
                        f"{len(projects)} project(s)",
                        None if len(projects) >= want else f"Add at least {want} projects; they are the main evidence of your skills."))

    min_words = limits["project_description_words"]
    # A project names its tools either in a tech-stack field or in the description itself.
    detailed = [p for p in projects
                if len((p.get("description") or "").split()) >= min_words
                and (p.get("tech_stack") or skills_mentioned(p.get("description") or ""))]
    value = len(detailed) / len(projects) if projects else 0.0
    thin = [p["title"] for p in projects if p not in detailed]
    checks.append(Check("project_detail", "Projects explain what and with what", w["project_detail"], value,
                        f"{len(detailed)} of {len(projects)} projects name their tools and have {min_words}+ words of description",
                        None if projects and value == 1 else
                        ("Say what you built, the tools you used and the result for: " + ", ".join(thin) + "." if thin
                         else "Add projects that say what you built, the tools you used and the result.")))

    # Internship or work experience.
    checks.append(Check("experience", "Internship or work experience", w["experience"], 1.0 if experience else 0.0,
                        f"{len(experience)} entr{'y' if len(experience) == 1 else 'ies'}",
                        None if experience else "Add any internship, training, freelance or volunteer work."))

    # Bullet points that start with an action verb ("Built", "Led"), also after a label
    # such as "Hult Prize Runner-Up: Developed ...".
    starts = [ln for ln in lines if opening_verb(ln)]
    share = len(starts) / len(lines) if lines else 0.0
    target = limits["action_verb_share"]
    checks.append(Check("action_verbs", "Points start with action verbs", w["action_verbs"], _ratio(share, target),
                        f"{len(starts)} of {len(lines)} points start with an action verb",
                        None if lines and share >= target else "Start each point with a strong verb such as Built, Designed, Led or Improved."))

    # Results with numbers ("cut load time by 35%", "used by 180 students").
    with_numbers = [ln for ln in lines if NUMBER.search(ln)]
    want = limits["quantified_lines"]
    checks.append(Check("quantified_results", "Results with numbers", w["quantified_results"], _ratio(len(with_numbers), want),
                        f"{len(with_numbers)} point(s) contain a number",
                        None if len(with_numbers) >= want else "Show impact with numbers: users, accuracy, time saved, rank."))

    # How strong the bullet points are, one by one (see bullets.py).
    summary = points["summary"]
    if w.get("bullet_strength", 0):
        weak = [p for p in points["points"] if p["verdict"] == "weak"]
        # An average of 85 or more with no weak point is full marks.
        value = min(1.0, summary["average"] / 85) if summary["total"] else 0.0
        if weak:
            value = min(value, 0.95)
        if value >= 0.999:
            suggestion = None
        elif not summary["total"]:
            suggestion = "Add bullet points under each project and internship: what you built, how, and the result."
        elif weak:
            suggestion = f"Rewrite your {len(weak)} weakest point(s): see the line-by-line feedback for each one."
        else:
            suggestion = "Sharpen your points with numbers and results: see the line-by-line feedback."
        checks.append(Check("bullet_strength", "Bullet point strength", w["bullet_strength"], value,
                            f"Average {summary['average']:.0f}/100 over {summary['total']} points: {summary['strong']} strong, "
                            f"{summary['good']} good, {summary['weak']} weak", suggestion))
    if w.get("verb_variety", 0):
        repeated = summary["repeated_verbs"]
        checks.append(Check("verb_variety", "Varied opening verbs", w["verb_variety"],
                            1.0 if not repeated else max(0.0, 1 - 0.34 * len(repeated)),
                            "No verb starts more than two points" if not repeated
                            else "Used 3+ times: " + ", ".join(repeated),
                            None if not repeated else
                            f"Vary your verbs: instead of repeating {repeated[0]}, try Engineered, Implemented, "
                            "Designed, Automated or Delivered where they fit."))

    # Certifications or achievements.
    extra = len(verified.get("certifications", [])) + len(verified.get("achievements", []))
    checks.append(Check("certifications_or_achievements", "Certifications or achievements",
                        w["certifications_or_achievements"], 1.0 if extra else 0.0,
                        f"{extra} found", None if extra else "Add relevant certifications, hackathons, awards or positions of responsibility."))

    # Length: not too thin, not too long.
    words = parsed.get("layout", {}).get("word_count", 0)
    low, high = limits["min_words"], limits["max_words"]
    value = 1.0 if low <= words <= high else (_ratio(words, low) if words < low else _ratio(high, words))
    checks.append(Check("length", "Resume length", w["length"], value, f"About {words} words",
                        None if value == 1 else (f"Your resume is short. Aim for {low} to {high} words." if words < low
                                                 else f"Your resume is long. Aim for {low} to {high} words.")))

    # Resumes are written without "I" and "my" ("we" is fine in a summary but not in points).
    text = " ".join([verified.get("summary") or ""] + lines)
    text = re.sub(r"\b(we|our)\b", "", text, flags=re.IGNORECASE)
    count = len(FIRST_PERSON.findall(text))
    checks.append(Check("no_first_person", "No first-person words (I, my)", w["no_first_person"],
                        1.0 if count == 0 else max(0.0, 1 - count / 5), f"{count} found",
                        None if count == 0 else "Drop 'I' and 'my': write 'Built a ...' instead of 'I built a ...'."))
    return checks


# --- ATS-style checks --------------------------------------------------------


def ats_checks(verified: dict, parsed: dict, weights: dict) -> list[Check]:
    w, limits = weights["ats"], weights["limits"]
    layout = parsed.get("layout", {})
    found = {s["name"] for s in parsed.get("sections", [])}
    checks: list[Check] = []

    # The file has real, selectable text (uploads without it are rejected, so this normally passes).
    words = layout.get("word_count", 0)
    checks.append(Check("text_layer", "Text can be selected and read", w["text_layer"], 1.0 if words >= 50 else 0.0,
                        f"{words} words read from the PDF",
                        None if words >= 50 else "Export the resume as a text PDF from Word, Google Docs or LaTeX."))

    # Standard headings that software looks for.
    core = [label for name, label in EXPECTED_SECTIONS.items() if name in found]
    missing = [label for name, label in EXPECTED_SECTIONS.items() if name not in found]
    want = limits["core_sections"]
    checks.append(Check("standard_headings", "Standard section headings", w["standard_headings"], _ratio(len(core), want),
                        "Found: " + (", ".join(core) or "none"),
                        None if len(core) >= want else "Use plain headings such as " + ", ".join(missing) + "."))

    # One column: two-column layouts are often read in the wrong order.
    multi = layout.get("multi_column", False)
    checks.append(Check("single_column", "Single-column layout", w["single_column"], 0.0 if multi else 1.0,
                        "Two or more columns detected" if multi else "One column",
                        "Use a single-column layout so software reads sections in the right order." if multi else None))

    # Contact details found automatically in the file (not typed in on the review screen).
    contact = parsed.get("contact", {})
    value = 0.5 * bool(contact.get("email")) + 0.5 * bool(contact.get("phone"))
    checks.append(Check("contact_parsable", "Contact details readable by software", w["contact_parsable"], value,
                        "E-mail " + ("found" if contact.get("email") else "not found") + ", phone "
                        + ("found" if contact.get("phone") else "not found"),
                        None if value == 1 else "Write your e-mail and phone as plain text near the top (not in an image, header or footer)."))

    # Few font families.
    fonts = layout.get("fonts", [])
    max_fonts = limits["max_fonts"]
    checks.append(Check("simple_fonts", "Simple, consistent fonts", w["simple_fonts"],
                        1.0 if len(fonts) <= max_fonts else _ratio(max_fonts, len(fonts)),
                        f"{len(fonts)} font famil{'y' if len(fonts) == 1 else 'ies'}: {', '.join(fonts[:5])}",
                        None if len(fonts) <= max_fonts else f"Use at most {max_fonts} fonts."))

    # No images (photos, icons, charts): software cannot read text inside them.
    images = layout.get("image_count", 0)
    checks.append(Check("no_images", "No images or icons", w["no_images"], 1.0 if images == 0 else 0.5 if images == 1 else 0.0,
                        f"{images} image(s)",
                        None if images == 0 else "Remove photos, skill bars and icons; write the information as text."))

    # Page count.
    pages = layout.get("page_count", 1)
    max_pages = limits["max_pages"]
    checks.append(Check("page_count", "Length in pages", w["page_count"], 1.0 if pages <= max_pages else 0.5,
                        f"{pages} page(s)", None if pages <= max_pages else f"Keep it to {max_pages} pages or fewer."))

    # Formatting: readable body text size.
    if w.get("font_size", 0):
        size = layout.get("body_font_size") or 0
        ok = 9.5 <= size <= 12.5
        checks.append(Check("font_size", "Readable font size", w["font_size"], 1.0 if ok or not size else 0.5,
                            f"Body text is {size:g} pt" if size else "Font size not known",
                            None if ok or not size else
                            ("Body text below 9.5 pt is hard to read; use 10 to 11.5 pt." if size < 9.5
                             else "Body text above 12.5 pt wastes space; use 10 to 11.5 pt.")))

    # Formatting: one date style throughout ("May 2025 - Jul 2025", not mixed with "05/25 - 07/25").
    if w.get("date_consistency", 0):
        styles = _date_styles(parsed.get("raw_text") or "")
        checks.append(Check("date_consistency", "Consistent date format", w["date_consistency"],
                            1.0 if len(styles) <= 1 else 0.5,
                            "Date styles: " + (", ".join(sorted(styles)) if styles else "no date ranges found"),
                            None if len(styles) <= 1 else
                            "Write every date the same way, e.g. \u201cJun 2024 \u2013 Aug 2024\u201d everywhere."))

    # Every internship or job says when it happened.
    if w.get("experience_dates", 0):
        jobs = verified.get("experience", [])
        dated = [e for e in jobs if e.get("start_date")]
        checks.append(Check("experience_dates", "Dates on every internship or job", w["experience_dates"],
                            1.0 if not jobs else len(dated) / len(jobs),
                            f"{len(dated)} of {len(jobs)} entries have dates" if jobs else "No experience entries",
                            None if len(dated) == len(jobs) else
                            "Add start and end dates (e.g. \u201cMay 2025 \u2013 Jul 2025\u201d) to every entry."))

    # Known skill keywords that a keyword search would find.
    known = [s for s in verified.get("skills", []) if category_of(s)]
    want = limits["skills_keywords"]
    checks.append(Check("skills_keywords", "Recognisable skill keywords", w["skills_keywords"], _ratio(len(known), want),
                        f"{len(known)} standard skill names",
                        None if len(known) >= want else "Name skills the standard way (e.g. 'JavaScript', 'PostgreSQL') in a Skills section."))
    return checks


_FULL_MONTHS = {"january", "february", "march", "april", "june", "july", "august", "september", "october",
                "november", "december"}


def _date_styles(text: str) -> set[str]:
    """The kinds of date written in the resume's date ranges: 'Mon YYYY', 'Month YYYY', 'MM/YY', ..."""
    styles = set()
    for match in DATE_RANGE.finditer(text):
        start = match.group(1).strip()
        if re.fullmatch(r"\d{4}", start):
            continue  # year-only ranges ("2022 - 2026") are normal for education next to any style
        if month := re.match(r"[A-Za-z]+", start):
            name = month.group(0).lower()
            if re.search(r"['\u2019`]\s?\d{2}$", start):
                styles.add("Mon 'YY")
            elif name in _FULL_MONTHS:
                styles.add("Month YYYY")
            elif name != "may":  # "May" is both the short and the full name
                styles.add("Mon YYYY")
        elif re.fullmatch(r"\d{1,2}[/-]\d{2}", start):
            styles.add("MM/YY")
        elif re.fullmatch(r"\d{1,2}[/-]\d{4}", start):
            styles.add("MM/YYYY")
    return styles
