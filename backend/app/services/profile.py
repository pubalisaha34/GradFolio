"""Profile completeness: how much of the student profile has been filled in.

This is simple bookkeeping, not an AI score. Each item below is worth an equal
share of 100. The dashboard shows the score and lists what is still missing.
"""

from app.models import StudentProfile
from app.schemas.student import ProfileCompleteness

# (label shown to the student, check that returns True when the item is done)
_CHECKS = [
    ("Department", lambda p: p.department_id is not None),
    ("Roll number", lambda p: bool(p.roll_number)),
    ("CGPA", lambda p: p.cgpa is not None),
    ("Graduation year", lambda p: p.graduation_year is not None),
    ("At least 3 skills", lambda p: len(p.skills) >= 3),
    ("At least 1 project", lambda p: len(p.projects) >= 1),
    ("At least 1 internship or experience", lambda p: len(p.experiences) >= 1),
    ("At least 1 certification", lambda p: len(p.certifications) >= 1),
]


def profile_completeness(profile: StudentProfile) -> ProfileCompleteness:
    missing = [label for label, is_done in _CHECKS if not is_done(profile)]
    done = len(_CHECKS) - len(missing)
    return ProfileCompleteness(score=round(100 * done / len(_CHECKS)), missing=missing)
