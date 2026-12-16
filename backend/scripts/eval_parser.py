"""Measure how accurately the resume parser extracts each field.

Run from the backend folder:

    python -m scripts.eval_parser                 # the evaluation set in tests/eval_resumes
    python -m scripts.eval_parser --verbose       # also list every miss
    python -m scripts.eval_parser --dir DIR       # another folder with its own truth.json

Each resume's right answers are in truth.json (see scripts/make_eval_resumes.py). A field
counts as correct when it matches after ignoring case, punctuation and small differences
(for example "CMATER Lab, Jadavpur University" matches "CMATER Lab Jadavpur University").

Scores:
- contact      name, e-mail, phone, LinkedIn and GitHub (a link counts when its profile path matches)
- sections     each expected section heading was found
- education    institution, degree, final year and CGPA / percentage of each entry
- skills       share of the listed skills that were found (recall) and share of the
               skills-section items that are real skills (precision)
- projects     each project title was found
- experience   organisation, role and start month of each entry
- certifications  each certification name was found
"""

import argparse
import json
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

from app.resume.skills import normalise_skill

DEFAULT_DIR = Path(__file__).resolve().parent.parent / "tests" / "eval_resumes"


def parse(path: Path) -> dict:
    data = path.read_bytes()
    try:
        from app.resume.parser import parse_file
    except ImportError:  # older versions only read PDFs
        from app.resume.parser import parse_resume

        if path.suffix.lower() != ".pdf":
            raise ValueError("only PDF files are supported")
        return parse_resume(data)
    return parse_file(data, path.name)


def norm(text) -> str:
    text = str(text or "").lower().replace("&", " and ")
    return " ".join(re.sub(r"[^a-z0-9+#]", " ", text).split())


def same(expected, found) -> bool:
    a, b = norm(expected), norm(found)
    if not a or not b:
        return a == b
    if a == b:
        return True
    shorter, longer = sorted((a, b), key=len)
    if shorter in longer and len(shorter) / len(longer) >= 0.6:
        return True
    return SequenceMatcher(None, a, b).ratio() >= 0.85


def link_path(url) -> str:
    url = re.sub(r"^(https?://)?(www\.)?", "", str(url or "").lower()).rstrip("/")
    return url


def skill_key(name: str) -> str:
    return normalise_skill(name)[0].lower()


class Tally:
    def __init__(self) -> None:
        self.fields: dict[str, list[int]] = {}
        self.misses: list[str] = []

    def add(self, field: str, ok: bool, miss: str = "") -> None:
        right, total = self.fields.setdefault(field, [0, 0])
        self.fields[field] = [right + int(ok), total + 1]
        if not ok and miss:
            self.misses.append(f"{field}: {miss}")

    def score(self, field: str | None = None) -> tuple[int, int]:
        items = [self.fields[field]] if field else self.fields.values()
        return sum(r for r, _ in items), sum(t for _, t in items)


def evaluate(truth: dict, parsed: dict, tally: Tally) -> None:
    contact = parsed.get("contact", {})
    for key, expected in truth["contact"].items():
        found = contact.get(key)
        if key == "phone":
            ok = (re.sub(r"\D", "", found or "")[-10:] == expected) if expected else not found
        elif key in ("linkedin", "github"):
            ok = (link_path(found) == link_path(expected)) if expected else not found
        elif key == "email":
            ok = (found or "").lower() == (expected or "").lower()
        else:
            ok = same(expected, found)
        tally.add("contact", ok, f"{key}: expected {expected!r}, got {found!r}")

    found_sections = {s["name"] for s in parsed.get("sections", [])}
    for name in truth["sections"]:
        tally.add("sections", name in found_sections, f"no {name} section (found {sorted(found_sections)})")

    entries = list(parsed.get("education", []))
    for expected in truth["education"]:
        # Pair each expected entry with one parsed entry: same institution and degree first,
        # then the same institution or degree. A parsed entry is used once.
        match = (next((e for e in entries if same(expected["institution"], e.get("institution"))
                       and same(expected["degree"], e.get("degree"))), None)
                 or next((e for e in entries if same(expected["institution"], e.get("institution"))), None)
                 or next((e for e in entries if same(expected["degree"], e.get("degree"))), None))
        if match is not None:
            entries.remove(match)
        label = expected["institution"]
        tally.add("education", bool(match) and same(expected["institution"], match.get("institution")),
                  f"institution {label!r}, got {match and match.get('institution')!r}")
        tally.add("education", bool(match) and same(expected["degree"], match.get("degree")),
                  f"degree {expected['degree']!r}, got {match and match.get('degree')!r}")
        tally.add("education", bool(match) and match.get("end_year") == expected["end_year"],
                  f"end year of {label!r}: {expected['end_year']}, got {match and match.get('end_year')}")
        score = match and match.get("score")
        ok = bool(match) and (score is None if expected["score"] is None
                              else score is not None and abs(score - expected["score"]) < 0.05)
        tally.add("education", ok, f"score of {label!r}: {expected['score']}, got {score}")

    got_skills = parsed.get("skills", [])
    found_keys = {skill_key(s["name"]) for s in got_skills}
    expected_keys = {skill_key(s) for s in truth["skills"]}
    for name in truth["skills"]:
        tally.add("skills_recall", skill_key(name) in found_keys, f"missed {name!r}")
    for skill in got_skills:
        if skill.get("source") == "skills_section":
            tally.add("skills_precision", skill_key(skill["name"]) in expected_keys, f"not a skill: {skill['name']!r}")

    projects = parsed.get("projects", [])
    for title in truth["projects"]:
        tally.add("projects", any(same(title, p.get("title")) for p in projects),
                  f"missed {title!r} (got {[p.get('title') for p in projects]})")
    for project in projects:
        tally.add("projects_precision", any(same(t, project.get("title")) for t in truth["projects"]),
                  f"extra project {project.get('title')!r}")

    items = list(parsed.get("experience", []))
    for expected in truth["experience"]:
        match = next((e for e in items if same(expected["organization"], e.get("organization"))
                      or same(expected["role"], e.get("role_title"))), None)
        if match is not None:
            items.remove(match)
        label = expected["organization"]
        tally.add("experience", bool(match) and same(expected["organization"], match.get("organization")),
                  f"organisation {label!r}, got {match and match.get('organization')!r}")
        tally.add("experience", bool(match) and same(expected["role"], match.get("role_title")),
                  f"role {expected['role']!r}, got {match and match.get('role_title')!r}")
        tally.add("experience", bool(match) and (match.get("start_date") or "")[:7] == expected["start"],
                  f"start of {label!r}: {expected['start']}, got {match and match.get('start_date')}")

    certs = parsed.get("certifications", [])
    for name in truth["certifications"]:
        tally.add("certifications", any(same(name, c.get("name")) for c in certs),
                  f"missed {name!r} (got {[c.get('name') for c in certs]})")


FIELDS = ["contact", "sections", "education", "skills_recall", "skills_precision", "projects",
          "projects_precision", "experience", "certifications"]


def run(folder: Path, verbose: bool = False) -> dict:
    truths = json.loads((folder / "truth.json").read_text(encoding="utf-8"))
    overall = Tally()
    rows = []
    for name, truth in truths.items():
        tally = Tally()
        try:
            parsed = parse(folder / name)
        except Exception as error:  # an unreadable file scores zero on every field
            parsed = {}
            tally.misses.append(f"could not parse: {error}")
        evaluate(truth, parsed, tally)
        for field, (right, total) in tally.fields.items():
            r, t = overall.fields.get(field, [0, 0])
            overall.fields[field] = [r + right, t + total]
        right, total = tally.score()
        rows.append((name, right, total, tally))

    width = max(len(name) for name, *_ in rows)
    print(f"{'resume':<{width}}  fields correct")
    for name, right, total, tally in rows:
        print(f"{name:<{width}}  {right:>3}/{total:<3} {100 * right / total:5.1f}%")
        if verbose:
            for miss in tally.misses:
                print(f"{'':<{width}}    - {miss}")
    print()
    summary = {}
    for field in FIELDS:
        right, total = overall.score(field) if field in overall.fields else (0, 0)
        if total:
            summary[field] = round(100 * right / total, 1)
            print(f"{field:<20} {right:>4}/{total:<4} {summary[field]:5.1f}%")
    right, total = overall.score()
    summary["overall"] = round(100 * right / total, 1)
    print(f"{'overall':<20} {right:>4}/{total:<4} {summary['overall']:5.1f}%")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--verbose", "-v", action="store_true")
    parser.add_argument("--json", action="store_true", help="print the summary as JSON at the end")
    args = parser.parse_args()
    summary = run(args.dir, args.verbose)
    if args.json:
        json.dump(summary, sys.stdout)


if __name__ == "__main__":
    main()
