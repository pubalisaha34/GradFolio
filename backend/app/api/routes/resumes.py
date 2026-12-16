"""Resume upload, parsing, review and scoring (modules 3 and 4).

The flow for a student (DFD process 3.0, then 4.0):

1. POST /students/me/resumes              upload a PDF or .docx -> it is checked, stored and parsed
2. GET  /students/me/resumes/{id}         read what the parser found (with confidence values)
3. PUT  /students/me/resumes/{id}/verify  send back the corrected data -> it is saved to the
                                          profile and the indicative scores are computed
4. GET  /students/me/dashboard            now shows the Resume Quality and ATS-style scores

Every route works only on the logged-in student's own resumes.
"""

import logging
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_student
from app.core.config import get_settings
from app.db.session import get_db
from app.domains.service import save_assessment
from app.models import ParseStatus, Resume, StudentProfile
from app.resume.extract import DOCX_TYPE, ResumeValidationError, file_kind, validate_upload
from app.resume.parser import parse_file
from app.schemas.resume import ResumeDetail, ResumeSummary, VerifiedResume, VerifyResult
from app.services.resumes import (
    analyse_resume,
    apply_verified_resume,
    next_version_no,
    resume_detail,
    resume_summary,
)
from app.services.storage import Storage, get_storage

log = logging.getLogger(__name__)

router = APIRouter(prefix="/students/me/resumes", tags=["resumes"])


def _own_resume(student: StudentProfile, resume_id: int) -> Resume:
    """Find the resume among the student's own; anyone else's gives 404."""
    for resume in student.resumes:
        if resume.resume_id == resume_id:
            return resume
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Resume not found")


@router.post("", response_model=ResumeDetail, status_code=status.HTTP_201_CREATED)
def upload_resume(
    file: UploadFile = File(description="The resume as a PDF or Word (.docx) file"),
    student: StudentProfile = Depends(get_current_student),
    db: Session = Depends(get_db),
    storage: Storage = Depends(get_storage),
) -> ResumeDetail:
    """Upload a new resume version. It is validated, stored and parsed straight away."""
    settings = get_settings()
    max_bytes = settings.max_resume_size_mb * 1024 * 1024
    # Read one byte more than allowed, so a too-large file is detected without reading all of it.
    data = file.file.read(max_bytes + 1)
    filename = file.filename or "resume.pdf"

    # Step 3.1: validate. Nothing is stored if the file is not usable.
    try:
        validate_upload(data, filename, file.content_type, max_bytes, settings.max_resume_pages)
    except ResumeValidationError as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(error))

    # Step 3.2: store the file under a new version number. The database keeps only the key.
    version_no = next_version_no(student)
    extension = "docx" if file_kind(data) == "docx" else "pdf"
    file_key = f"resumes/{student.student_id}/v{version_no}-{uuid.uuid4().hex[:8]}.{extension}"
    storage.save(file_key, data, DOCX_TYPE if extension == "docx" else "application/pdf")

    resume = Resume(file_key=file_key, version_no=version_no, original_filename=filename[:255])

    # Steps 3.3 to 3.7: parse. A parser error should not lose the upload, so it is recorded.
    try:
        resume.parsed_data = parse_file(data, filename)
        resume.parse_status = ParseStatus.PARSED
    except Exception:
        log.exception("Parsing resume %s failed", file_key)
        resume.parsed_data = {"error": "The resume could not be read automatically. Please fill in your profile by hand."}
        resume.parse_status = ParseStatus.FAILED

    student.resumes.append(resume)
    db.commit()
    db.refresh(resume)
    return resume_detail(resume)


@router.get("", response_model=list[ResumeSummary])
def list_resumes(student: StudentProfile = Depends(get_current_student)) -> list[ResumeSummary]:
    """All uploaded versions, newest first."""
    resumes = sorted(student.resumes, key=lambda r: r.version_no, reverse=True)
    return [resume_summary(r) for r in resumes]


@router.get("/{resume_id}", response_model=ResumeDetail)
def get_resume(resume_id: int, student: StudentProfile = Depends(get_current_student)) -> ResumeDetail:
    return resume_detail(_own_resume(student, resume_id))


@router.get("/{resume_id}/file", response_class=Response)
def download_resume(
    resume_id: int,
    student: StudentProfile = Depends(get_current_student),
    storage: Storage = Depends(get_storage),
) -> Response:
    """The original file (PDF or .docx), so the student can compare it with the extracted fields."""
    resume = _own_resume(student, resume_id)
    try:
        data = storage.load(resume.file_key)
    except Exception:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="The file is no longer in storage")
    is_docx = resume.file_key.endswith(".docx")
    extension = "docx" if is_docx else "pdf"
    return Response(
        content=data,
        media_type=DOCX_TYPE if is_docx else "application/pdf",
        headers={"Content-Disposition": f'{"attachment" if is_docx else "inline"}; filename="resume-v{resume.version_no}.{extension}"'},
    )


@router.put("/{resume_id}/verify", response_model=VerifyResult)
def verify_resume(
    resume_id: int,
    data: VerifiedResume,
    student: StudentProfile = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> VerifyResult:
    """Save the student's corrected data to the profile, then score the resume (steps 3.8, 3.9, 4.0)."""
    resume = _own_resume(student, resume_id)
    if resume.parse_status == ParseStatus.FAILED:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This resume could not be parsed")

    changes = apply_verified_resume(db, student, data)
    # Keep what the student confirmed next to the parser's original output.
    resume.parsed_data = {**(resume.parsed_data or {}), "verified": data.model_dump(mode="json")}
    resume.parse_status = ParseStatus.VERIFIED
    analyse_resume(resume, data)
    db.flush()
    # Module 5: the profile changed, so save a new domain readiness snapshot.
    save_assessment(db, student)
    db.commit()
    db.refresh(resume)
    return VerifyResult(resume=resume_detail(resume), changes=changes)
