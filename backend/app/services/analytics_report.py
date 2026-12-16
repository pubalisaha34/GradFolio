"""The placement analytics report as downloadable files: CSV (for Excel) and PDF (for
printing or sharing with the department). Both carry the same sections as the page.
"""

import csv
import io
from html import escape

import pymupdf

from app.schemas.analytics import PlacementAnalytics

_STAGES = [("eligible", "Eligible"), ("applied", "Applied"), ("shortlisted", "Shortlisted"),
           ("interviewed", "Interviewed"), ("offered", "Offered")]


def _blank(value) -> object:
    return "" if value is None else value


def analytics_csv(report: PlacementAnalytics) -> str:
    """Sections one after another, each with a title row and its own header row."""
    buffer = io.StringIO()
    w = csv.writer(buffer)
    s = report.summary

    w.writerow(["GradFolio placement analytics"])
    w.writerow(["Cohort", report.cohort])
    w.writerow(["Generated", f"{report.generated_at:%Y-%m-%d %H:%M} UTC"])
    w.writerow([])
    w.writerow(["Summary"])
    w.writerow(["Students", "Placed", "Placement rate %", "Students who applied", "Average best readiness", "At risk"])
    w.writerow([s.students, s.placed, s.placement_rate, s.students_applied, _blank(s.average_best_readiness), s.at_risk])

    w.writerow([])
    w.writerow(["Placement by department"])
    w.writerow(["Department", "Name", "Students", "Placed", "Placed %", "Offers", "Highest CTC (LPA)",
                "Average CTC (LPA)", "Median CTC (LPA)"])
    for r in report.departments:
        w.writerow([r.department_code, r.department_name, r.students, r.placed, r.placed_percent, r.offers,
                    _blank(r.highest_ctc_lpa), _blank(r.average_ctc_lpa), _blank(r.median_ctc_lpa)])

    w.writerow([])
    w.writerow(["Readiness by domain"])
    w.writerow(["Domain", "Average readiness", "Students with strong evidence", "Best-fit students"])
    for r in report.readiness:
        w.writerow([r.name, r.average_score, r.strong_students, r.best_fit_students])

    w.writerow([])
    w.writerow([f"Skills in demand ({report.skills.jobs_considered} published jobs)"])
    w.writerow(["Skill", "Jobs asking", "Required in", "Jobs %", "Students with it", "Students %", "Shortfall (jobs % - students %)"])
    for r in report.skills.in_demand:
        w.writerow([r.skill, r.jobs, r.required_in, r.jobs_percent, r.students, r.students_percent, r.gap])

    w.writerow([])
    w.writerow(["Most common student skills"])
    w.writerow(["Skill", "Students with it", "Students %", "Jobs asking", "Jobs %"])
    for r in report.skills.common:
        w.writerow([r.skill, r.students, r.students_percent, r.jobs, r.jobs_percent])

    w.writerow([])
    w.writerow(["Drive funnel (distinct students)"])
    w.writerow(["Drive", "Company", *[label for _, label in _STAGES]])
    for f in report.funnels:
        w.writerow([f.title, _blank(f.company_name), *[getattr(f, key) for key, _ in _STAGES]])

    w.writerow([])
    w.writerow([f"Students at risk (unplaced, best readiness below {report.low_readiness_threshold}% "
                "or no live applications)"])
    w.writerow(["Name", "Roll number", "Email", "Department", "Batch", "CGPA", "Best domain", "Best readiness",
                "Applications", "Reasons", "Last nudged"])
    for r in report.at_risk:
        w.writerow([r.full_name, _blank(r.roll_number), r.email, _blank(r.department_code), _blank(r.graduation_year),
                    _blank(r.cgpa), _blank(r.best_domain), r.best_readiness, r.applications, "; ".join(r.reasons),
                    f"{r.last_nudged_at:%Y-%m-%d}" if r.last_nudged_at else ""])
    return buffer.getvalue()


# --- PDF ------------------------------------------------------------------------

_CSS = """
* { font-family: sans-serif; }
body { font-size: 9pt; color: #1b2541; }
h1 { font-size: 17pt; margin: 0 0 2pt 0; }
h2 { font-size: 11.5pt; margin: 14pt 0 4pt 0; color: #2f5bd3; }
p { margin: 0 0 3pt 0; }
.muted { color: #5b6478; }
table { border-collapse: collapse; width: 100%; }
th { background-color: #eef2fb; text-align: left; font-size: 8pt; padding: 3pt 4pt; }
td { border-bottom: 0.5pt solid #d9deea; padding: 3pt 4pt; font-size: 8.5pt; }
.r { text-align: right; }
.big { font-size: 15pt; font-weight: bold; }
"""


def _table(headers: list[str], rows: list[list], right_from: int = 1) -> str:
    def cell(tag: str, i: int, value) -> str:
        cls = ' class="r"' if i >= right_from else ""
        return f"<{tag}{cls}>{escape(str(_blank(value)) or '–')}</{tag}>"

    head = "".join(cell("th", i, h) for i, h in enumerate(headers))
    body = "".join("<tr>" + "".join(cell("td", i, v) for i, v in enumerate(row)) + "</tr>" for row in rows)
    return f"<table><tr>{head}</tr>{body}</table>"


def _html(report: PlacementAnalytics) -> str:
    s = report.summary
    tiles = [
        ("Students", s.students),
        ("Placed", f"{s.placed} ({s.placement_rate}%)"),
        ("Applied", s.students_applied),
        ("Avg. best readiness", f"{s.average_best_readiness}%" if s.average_best_readiness is not None else "–"),
        ("At risk", s.at_risk),
    ]
    summary = "<table><tr>" + "".join(
        f'<td><p class="muted">{escape(label)}</p><p class="big">{escape(str(value))}</p></td>' for label, value in tiles
    ) + "</tr></table>"

    parts = [
        "<h1>Placement analytics</h1>",
        f'<p class="muted">{escape(report.cohort)} · generated {report.generated_at:%d %b %Y, %H:%M} UTC</p>',
        summary,
        "<h2>Placement by department</h2>",
        _table(
            ["Department", "Students", "Placed", "Placed %", "Offers", "Highest CTC", "Average CTC", "Median CTC"],
            [[f"{r.department_code} · {r.department_name}", r.students, r.placed, f"{r.placed_percent}%", r.offers,
              r.highest_ctc_lpa, r.average_ctc_lpa, r.median_ctc_lpa] for r in report.departments],
        ),
        '<p class="muted">CTC in lakh per annum, from each placed student\'s best offer.</p>',
        "<h2>Readiness by domain</h2>",
        _table(
            ["Domain", "Average readiness", "Strong evidence (70+)", "Best-fit students"],
            [[r.name, f"{r.average_score:g}%", r.strong_students, r.best_fit_students] for r in report.readiness],
        ),
        f"<h2>Skills in demand vs. student skills ({report.skills.jobs_considered} published jobs)</h2>",
        _table(
            ["Skill", "Jobs asking", "Jobs %", "Students with it", "Students %", "Shortfall"],
            [[r.skill, r.jobs, f"{r.jobs_percent}%", r.students, f"{r.students_percent}%", f"{r.gap:+d}"]
             for r in report.skills.in_demand],
        ),
        "<h2>Most common student skills</h2>",
        _table(
            ["Skill", "Students with it", "Students %", "Jobs asking", "Jobs %"],
            [[r.skill, r.students, f"{r.students_percent}%", r.jobs, f"{r.jobs_percent}%"] for r in report.skills.common],
        ),
        "<h2>Drive funnel</h2>",
        _table(
            ["Drive", *[label for _, label in _STAGES]],
            [[f"{f.company_name}: {f.title}" if f.company_name else f.title, *[getattr(f, k) for k, _ in _STAGES]]
             for f in report.funnels],
        ),
        '<p class="muted">Distinct students at each stage. Offered includes offers later declined.</p>',
        f"<h2>Students at risk ({len(report.at_risk)})</h2>",
        f'<p class="muted">Unplaced students whose best domain readiness is below {report.low_readiness_threshold}% '
        "or who have no live applications.</p>",
        _table(
            ["Student", "Dept.", "Batch", "Best domain", "Readiness", "Apps", "Reasons"],
            [[f"{r.full_name}" + (f" ({r.roll_number})" if r.roll_number else ""), r.department_code,
              r.graduation_year, r.best_domain, f"{r.best_readiness}%", r.applications, "; ".join(r.reasons)]
             for r in report.at_risk],
            right_from=99,
        ),
    ]
    return "".join(parts)


def analytics_pdf(report: PlacementAnalytics) -> bytes:
    """An A4 PDF of the report, laid out by PyMuPDF's HTML story engine."""
    story = pymupdf.Story(html=_html(report), user_css=_CSS)
    buffer = io.BytesIO()
    writer = pymupdf.DocumentWriter(buffer)
    page = pymupdf.paper_rect("a4")
    content = page + (40, 40, -40, -40)
    more = True
    while more:
        device = writer.begin_page(page)
        more, _ = story.place(content)
        story.draw(device)
        writer.end_page()
    writer.close()
    return buffer.getvalue()
