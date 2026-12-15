"""All database models.

Importing this package registers every table on `Base.metadata`, which Alembic
uses to generate migrations. The tables follow the ER design in section 11 of
the project guide.
"""

from app.models.academic import Department, Skill, project_skill, student_skill
from app.models.application import Application, InterviewRound, Offer, application_round
from app.models.company import Company, PlacementDrive, RecruiterProfile, drive_department
from app.models.domain import Domain, DomainAssessment, DomainCompetency
from app.models.enums import (
    ApplicationStatus,
    DriveStatus,
    JobStatus,
    OfferStatus,
    ParseStatus,
    RequirementType,
    Role,
    RoundResult,
)
from app.models.job import Job, JobMatchResult, JobRequirement, job_department
from app.models.resume import Resume, ResumeAnalysis
from app.models.stored_file import StoredFile
from app.models.student import Certification, Experience, Project, StudentProfile
from app.models.user import Notification, User

__all__ = [
    "Application",
    "ApplicationStatus",
    "Certification",
    "Company",
    "Department",
    "Domain",
    "DomainAssessment",
    "DomainCompetency",
    "DriveStatus",
    "Experience",
    "InterviewRound",
    "Job",
    "JobMatchResult",
    "JobRequirement",
    "JobStatus",
    "Notification",
    "Offer",
    "OfferStatus",
    "ParseStatus",
    "PlacementDrive",
    "Project",
    "RecruiterProfile",
    "RequirementType",
    "Resume",
    "ResumeAnalysis",
    "Role",
    "RoundResult",
    "Skill",
    "StoredFile",
    "StudentProfile",
    "User",
    "application_round",
    "drive_department",
    "job_department",
    "project_skill",
    "student_skill",
]
