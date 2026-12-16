"""Why this job matches: how much each factor adds to the Job Match Score.

The match engine (app/matching/engine.py) stores one entry per component with its
score (0-100), its weight and its contribution. The contribution is the component's
share of the final score:

    contribution = score x weight / (sum of the weights of the components that apply)

So the most a component can add is weight / (sum of weights) x 100 points, and the
contributions add up to the Job Match Score. This file turns that into bars a student
can read ("Skills add 21 of 30 points") and a two-line summary of what helps most and
what holds the match back. It is pure logic with no database code.
"""

# A factor counts as a strength when its own score is at least this (0-100).
STRONG_SCORE = 70
# A factor is called out as holding the match back when it leaves at least this many points.
GAP_POINTS = 3.0


def factor_breakdown(components: list[dict]) -> list[dict]:
    """One bar per factor: points added, the most it could add, and the points left on the table.

    Factors that do not apply to the job (for example skills, when the job lists none) are
    kept with max_points 0 so the student can see why they are missing.
    """
    used_weight = sum(c["weight"] for c in components if c.get("applies"))
    factors = []
    for c in components:
        applies = bool(c.get("applies")) and used_weight > 0
        max_points = c["weight"] / used_weight * 100 if applies else 0.0
        points = float(c.get("contribution") or 0.0) if applies else 0.0
        factors.append({
            "id": c["id"],
            "label": c["label"],
            "applies": applies,
            "score": c.get("score"),
            "points": round(points, 1),
            "max_points": round(max_points, 1),
            "missed_points": round(max(0.0, max_points - points), 1),
            "detail": c.get("detail", ""),
        })
    return factors


def why_this_job_matches(components: list[dict]) -> dict:
    """The factor bars plus plain sentences on the strongest factors and the biggest gaps."""
    factors = factor_breakdown(components)
    applying = [f for f in factors if f["applies"]]

    strong = sorted(
        (f for f in applying if (f["score"] or 0) >= STRONG_SCORE and f["points"] > 0),
        key=lambda f: f["points"], reverse=True,
    )[:2]
    weak = sorted(
        (f for f in applying if f["missed_points"] >= GAP_POINTS),
        key=lambda f: f["missed_points"], reverse=True,
    )[:2]

    strengths = [f"{f['label']}: +{_num(f['points'])} of {_num(f['max_points'])} points. {f['detail']}." for f in strong]
    gaps = [
        f"{f['label']}: {_num(f['missed_points'])} of {_num(f['max_points'])} points still open. {f['detail']}."
        for f in weak
    ]
    if strong:
        names = " and ".join(f["label"] for f in strong)
        headline = f"{names} do the most for this match."
    elif applying:
        headline = "No single factor is strong for this job yet. The bars show where points are being missed."
    else:
        headline = "There is nothing to compare for this job yet."
    return {"headline": headline, "factors": factors, "strengths": strengths, "gaps": gaps}


def _num(value: float) -> str:
    """12.0 -> '12', 12.5 -> '12.5'."""
    return f"{value:.1f}".rstrip("0").rstrip(".")
