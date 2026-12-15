"""Fixed lists of values used by the models.

They are stored in the database as plain strings (not native PostgreSQL enum
types), which keeps migrations simple when a value is added later.
"""

import enum


class Role(str, enum.Enum):
    """The four kinds of users (section 5.5 of the project guide)."""

    STUDENT = "student"
    RECRUITER = "recruiter"
    PLACEMENT_CELL = "placement_cell"  # the Training and Placement Officer (TPO)
    ADMIN = "admin"


class ParseStatus(str, enum.Enum):
    PENDING = "pending"
    PARSED = "parsed"
    VERIFIED = "verified"  # the student has reviewed the extracted fields
    FAILED = "failed"


class DriveStatus(str, enum.Enum):
    DRAFT = "draft"
    ACTIVE = "active"
    CLOSED = "closed"


class JobStatus(str, enum.Enum):
    DRAFT = "draft"
    PENDING_APPROVAL = "pending_approval"  # waiting for the placement cell
    OPEN = "open"
    CLOSED = "closed"


class RequirementType(str, enum.Enum):
    REQUIRED = "required"
    PREFERRED = "preferred"


class ApplicationStatus(str, enum.Enum):
    APPLIED = "applied"
    SHORTLISTED = "shortlisted"
    INTERVIEWING = "interviewing"
    SELECTED = "selected"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class RoundResult(str, enum.Enum):
    SCHEDULED = "scheduled"
    PASSED = "passed"
    FAILED = "failed"
    ABSENT = "absent"


class OfferStatus(str, enum.Enum):
    EXTENDED = "extended"
    ACCEPTED = "accepted"
    DECLINED = "declined"
