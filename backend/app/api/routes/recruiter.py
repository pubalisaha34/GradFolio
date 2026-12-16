"""Recruiter screens (module 8): company profile, ranked applicants, comparison,
shortlisting, interview rounds and offers (FR-R1, FR-R3 to FR-R6).

Every route works only on the recruiter's own company: jobs, applications, rounds
and offers of other companies answer 404, exactly as if they did not exist.

Job posting itself (FR-R2) and the matching engine are separate modules; this file
only reads jobs and their match results.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.db.session import get_db
from app.models import (
    Application,
    ApplicationStatus,
    InterviewRound,
    Job,
    JobStatus,
    Offer,
    OfferStatus,
    RecruiterProfile,
    RequirementType,
    Role,
    RoundResult,
    User,
    application_round,
)
from app.schemas.recruiter import (
    ApplicantDetail,
    ApplicantList,
    ApplicantRow,
    CompanyProfile,
    CompanyProfileUpdate,
    HiringFunnel,
    OfferIn,
    OfferOut,
    OfferUpdate,
    RecruiterJob,
    RecruiterOverview,
    RoundCandidate,
    RoundIn,
    RoundOut,
    RoundResultIn,
    RoundResultOut,
    StatusUpdate,
)
from app.services.eligibility import check_eligibility
from app.services.notifications import (
    notify_interview_scheduled,
    notify_offer_made,
    notify_round_result,
    notify_status_changed,
)
from app.services.placement import check_drive_eligibility, eligibility_summary
from app.services.ranking import match_for, rank_scores, required_matched, score_parts, skill_names
from app.services.recruiter_insights import (
    WhyInput,
    build_funnel,
    funnel_stage,
    job_domain,
    matches_filter,
    readiness_for,
    relevant_projects,
    skill_counts,
    student_skill_names,
    why_matches,
)
from app.services.resumes import latest_analysis

router = APIRouter(prefix="/recruiter", tags=["recruiter"])

# Statuses a recruiter may set. "withdrawn" belongs to the student.
RECRUITER_STATUSES = {
    ApplicationStatus.APPLIED,
    ApplicationStatus.SHORTLISTED,
    ApplicationStatus.INTERVIEWING,
    ApplicationStatus.SELECTED,
    ApplicationStatus.REJECTED,
}

# --- Helpers ------------------------------------------------------------------


def get_current_recruiter(user: User = Depends(require_roles(Role.RECRUITER))) -> RecruiterProfile:
    """The logged-in recruiter's profile (and through it, their company)."""
    if user.recruiter_profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recruiter profile not found")
    return user.recruiter_profile


def _not_found() -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")


def _own_job(db: Session, recruiter: RecruiterProfile, job_id: int) -> Job:
    job = db.get(Job, job_id)
    if job is None or job.company_id != recruiter.company_id:
        raise _not_found()
    return job


def _own_application(db: Session, recruiter: RecruiterProfile, application_id: int) -> Application:
    application = db.get(Application, application_id)
    if application is None or application.job.company_id != recruiter.company_id:
        raise _not_found()
    return application


def _own_round(db: Session, recruiter: RecruiterProfile, round_id: int) -> InterviewRound:
    interview_round = db.get(InterviewRound, round_id)
    if interview_round is None:
        raise _not_found()
    _own_job(db, recruiter, interview_round.job_id)
    return interview_round


def ineligibility_reasons(application: Application) -> list[str]:
    """The job's own rules plus the drive's institution-level rules, if the job is in a drive."""
    reasons = check_eligibility(application.student, application.job)
    if application.job.drive is not None:
        reasons += [r for r in check_drive_eligibility(application.student, application.job.drive) if r not in reasons]
    return reasons


def _job_eligibility(job: Job) -> str:
    """The job's own rules as one readable line."""
    codes = [d.code for d in job.eligible_departments]
    return eligibility_summary(job.min_cgpa, job.max_active_backlogs, job.eligible_grad_year, codes)


def _required_skill_count(job: Job) -> int:
    return sum(1 for r in job.requirements if r.requirement_type == RequirementType.REQUIRED)


def _round_results(db: Session, application_id: int) -> list[RoundResultOut]:
    rows = db.execute(
        select(InterviewRound, application_round.c.result)
        .join(application_round, application_round.c.round_id == InterviewRound.round_id)
        .where(application_round.c.application_id == application_id)
        .order_by(InterviewRound.round_no)
    )
    return [RoundResultOut(round_id=r.round_id, round_no=r.round_no, name=r.name, result=result) for r, result in rows]


def build_applicant_rows(db: Session, job: Job) -> list[ApplicantRow]:
    """Every application to the job, ranked among the eligible, scored applicants.

    Order: ranked applicants (best first), then eligible ones without a score yet,
    then ineligible ones (never ranked: the eligibility gate comes first).
    """
    applications = list(
        db.scalars(
            select(Application)
            .where(Application.job_id == job.job_id, Application.status != ApplicationStatus.WITHDRAWN)
            .order_by(Application.applied_at)
        )
    )
    required_total = _required_skill_count(job)

    rows: list[ApplicantRow] = []
    for a in applications:
        reasons = ineligibility_reasons(a)
        match = match_for(db, a)
        eligible = not reasons
        score = match.overall_score if (match is not None and eligible and match.is_eligible) else None
        student = a.student
        rows.append(
            ApplicantRow(
                application_id=a.application_id,
                student_id=student.student_id,
                full_name=student.full_name,
                department_code=student.department_code,
                graduation_year=student.graduation_year,
                cgpa=student.cgpa,
                status=a.status,
                applied_at=a.applied_at,
                is_eligible=eligible,
                ineligibility_reasons=reasons,
                match_score=score,
                rank=None,
                percentile=None,
                matched_skills=skill_names(match.matched_skills) if match else [],
                missing_skills=skill_names(match.missing_skills) if match else [],
                required_skills_matched=required_matched(match.matched_skills) if match else 0,
                required_skills_total=required_total,
                has_offer=a.offer is not None,
                skills=student_skill_names(student),
            )
        )

    ranks = rank_scores({r.application_id: r.match_score for r in rows if r.match_score is not None})
    for row in rows:
        if row.application_id in ranks:
            row.rank = ranks[row.application_id].rank
            row.percentile = ranks[row.application_id].percentile

    def sort_key(row: ApplicantRow):
        if row.rank is not None:
            return (0, row.rank, row.full_name)
        return (1 if row.is_eligible else 2, 0, row.full_name)

    return sorted(rows, key=sort_key)


def _offer_out(offer: Offer) -> OfferOut:
    a = offer.application
    return OfferOut(
        offer_id=offer.offer_id,
        application_id=a.application_id,
        student_name=a.student.full_name,
        department_code=a.student.department_code,
        job_title=a.job.title,
        company_name=a.job.company.name,
        ctc_lpa=offer.ctc_lpa,
        joining_date=offer.joining_date,
        status=offer.status,
        created_at=offer.created_at,
    )


def _round_out(db: Session, interview_round: InterviewRound) -> RoundOut:
    rows = db.execute(
        select(Application, application_round.c.result)
        .join(application_round, application_round.c.application_id == Application.application_id)
        .where(application_round.c.round_id == interview_round.round_id)
    )
    candidates = [
        RoundCandidate(
            application_id=a.application_id,
            full_name=a.student.full_name,
            department_code=a.student.department_code,
            result=result,
        )
        for a, result in rows
    ]
    candidates.sort(key=lambda c: c.full_name)
    job = db.get(Job, interview_round.job_id)
    return RoundOut(
        round_id=interview_round.round_id,
        job_id=interview_round.job_id,
        job_title=job.title,
        round_no=interview_round.round_no,
        name=interview_round.name,
        scheduled_at=interview_round.scheduled_at,
        candidates=candidates,
    )


# --- Company profile (FR-R1) ------------------------------------------------


@router.get("/company", response_model=CompanyProfile)
def get_company(recruiter: RecruiterProfile = Depends(get_current_recruiter)):
    return recruiter.company


@router.put("/company", response_model=CompanyProfile)
def update_company(
    data: CompanyProfileUpdate,
    recruiter: RecruiterProfile = Depends(get_current_recruiter),
    db: Session = Depends(get_db),
):
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(recruiter.company, field, value)
    db.commit()
    db.refresh(recruiter.company)
    return recruiter.company


# --- Overview and jobs --------------------------------------------------------


def _job_rows(db: Session, recruiter: RecruiterProfile) -> list[RecruiterJob]:
    jobs = db.scalars(select(Job).where(Job.company_id == recruiter.company_id).order_by(Job.created_at.desc()))
    rows = []
    for job in jobs:
        applications = list(
            db.scalars(
                select(Application).where(
                    Application.job_id == job.job_id, Application.status != ApplicationStatus.WITHDRAWN
                )
            )
        )
        rows.append(
            RecruiterJob(
                job_id=job.job_id,
                title=job.title,
                status=job.status,
                drive_title=job.drive.title if job.drive else None,
                eligibility=_job_eligibility(job),
                applicants=len(applications),
                shortlisted=sum(
                    1
                    for a in applications
                    if a.status
                    in (ApplicationStatus.SHORTLISTED, ApplicationStatus.INTERVIEWING, ApplicationStatus.SELECTED)
                ),
                offers=sum(1 for a in applications if a.offer is not None),
            )
        )
    return rows


@router.get("/jobs", response_model=list[RecruiterJob])
def list_jobs(recruiter: RecruiterProfile = Depends(get_current_recruiter), db: Session = Depends(get_db)):
    """The company's jobs with applicant counts, for the job picker."""
    return _job_rows(db, recruiter)


@router.get("/overview", response_model=RecruiterOverview)
def overview(recruiter: RecruiterProfile = Depends(get_current_recruiter), db: Session = Depends(get_db)):
    jobs = _job_rows(db, recruiter)
    now = datetime.now(UTC)
    company_job_ids = select(Job.job_id).where(Job.company_id == recruiter.company_id)
    upcoming = db.scalar(
        select(func.count())
        .select_from(InterviewRound)
        .where(InterviewRound.job_id.in_(company_job_ids), InterviewRound.scheduled_at >= now)
    )
    offers = list(
        db.scalars(
            select(Offer).join(Application).where(Application.job_id.in_(company_job_ids))
        )
    )
    return RecruiterOverview(
        company_name=recruiter.company.name,
        open_jobs=sum(1 for j in jobs if j.status == JobStatus.OPEN),
        applicants=sum(j.applicants for j in jobs),
        shortlisted=sum(j.shortlisted for j in jobs),
        upcoming_rounds=upcoming or 0,
        offers_extended=sum(1 for o in offers if o.status == OfferStatus.EXTENDED),
        offers_accepted=sum(1 for o in offers if o.status == OfferStatus.ACCEPTED),
        jobs=jobs,
    )


# --- Ranked applicants, details and comparison (FR-R3, FR-R4) ---------------


@router.get("/jobs/{job_id}/applicants", response_model=ApplicantList)
def list_applicants(
    job_id: int,
    skill: list[str] = Query(default=[], description="Only applicants with all of these skills"),
    q: str | None = Query(default=None, max_length=100, description="Part of the applicant's name"),
    recruiter: RecruiterProfile = Depends(get_current_recruiter),
    db: Session = Depends(get_db),
):
    """The job's applicants, ranked. The skills filter and name search narrow the list
    but never change a rank: ranks always come from the whole eligible pool."""
    job = _own_job(db, recruiter, job_id)
    rows = build_applicant_rows(db, job)
    eligible = sum(1 for r in rows if r.is_eligible)
    shown = [r for r in rows if matches_filter(r.skills, r.full_name, skill, q)]
    return ApplicantList(
        job_id=job.job_id,
        job_title=job.title,
        company_name=job.company.name,
        eligibility=_job_eligibility(job),
        total=len(rows),
        eligible=eligible,
        ineligible=len(rows) - eligible,
        scored=sum(1 for r in rows if r.rank is not None),
        shown=len(shown),
        skill_counts=skill_counts([r.skills for r in rows]),
        applicants=shown,
    )


@router.get("/jobs/{job_id}/funnel", response_model=HiringFunnel)
def hiring_funnel(
    job_id: int, recruiter: RecruiterProfile = Depends(get_current_recruiter), db: Session = Depends(get_db)
):
    """How many applicants reached each hiring stage, and the conversion between stages.

    Withdrawn applications are left out of the stages and counted on their own.
    """
    job = _own_job(db, recruiter, job_id)
    applications = list(db.scalars(select(Application).where(Application.job_id == job.job_id)))
    active = [a for a in applications if a.status != ApplicationStatus.WITHDRAWN]
    reached = [funnel_stage(a, not ineligibility_reasons(a)) for a in active]
    funnel = build_funnel(
        reached,
        withdrawn=len(applications) - len(active),
        rejected=sum(1 for a in active if a.status == ApplicationStatus.REJECTED),
    )
    return HiringFunnel(job_id=job.job_id, job_title=job.title, **funnel)


def _detail(
    db: Session, application: Application, row: ApplicantRow, pool_size: int, domain: dict | None
) -> ApplicantDetail:
    student = application.student
    match = match_for(db, application)
    analysis = latest_analysis(student)
    parts = score_parts(match)
    partial = skill_names(match.partial_skills) if match else []
    projects = relevant_projects(match)
    readiness = readiness_for(student, domain)
    components = (getattr(match, "explanation", None) or {}).get("components", []) if match else []
    why = why_matches(
        WhyInput(
            first_name=student.full_name.split(" ")[0],
            is_eligible=row.is_eligible,
            match_score=row.match_score,
            rank=row.rank,
            pool_size=pool_size,
            percentile=row.percentile,
            required_matched=row.required_skills_matched,
            required_total=row.required_skills_total,
            matched_skills=row.matched_skills,
            partial_skills=partial,
            missing_skills=row.missing_skills,
            components=components,
            projects=projects,
            cgpa=student.cgpa,
            min_cgpa=application.job.min_cgpa,
            readiness=readiness,
        )
    )
    return ApplicantDetail(
        **row.model_dump(),
        email=student.email,
        active_backlogs=student.active_backlogs,
        # Related skills that count half, e.g. "Flask ≈ Django".
        partial_skills=partial,
        score_parts=parts,
        resume_quality_score=analysis.quality_score if analysis else None,
        ats_score=analysis.ats_score if analysis else None,
        projects=[p.title for p in student.projects],
        relevant_projects=projects,
        readiness=readiness,
        why=why,
        experiences=[f"{e.role_title}, {e.organization}" for e in student.experiences],
        certifications=[c.name for c in student.certifications],
        rounds=_round_results(db, application.application_id),
    )


@router.get("/applications/{application_id}", response_model=ApplicantDetail)
def get_applicant(
    application_id: int, recruiter: RecruiterProfile = Depends(get_current_recruiter), db: Session = Depends(get_db)
):
    """One applicant with the reasons behind their score (the "why this score" panel)."""
    application = _own_application(db, recruiter, application_id)
    all_rows = build_applicant_rows(db, application.job)
    rows = {r.application_id: r for r in all_rows}
    if application_id not in rows:  # withdrawn
        raise _not_found()
    pool = sum(1 for r in all_rows if r.rank is not None)
    return _detail(db, application, rows[application_id], pool, job_domain(application.job))


@router.get("/jobs/{job_id}/compare", response_model=list[ApplicantDetail])
def compare_applicants(
    job_id: int,
    ids: list[int] = Query(description="Application ids to compare, 2 or 3", min_length=2, max_length=3),
    recruiter: RecruiterProfile = Depends(get_current_recruiter),
    db: Session = Depends(get_db),
):
    """Side-by-side details of two or three applicants to the same job."""
    job = _own_job(db, recruiter, job_id)
    all_rows = build_applicant_rows(db, job)
    rows = {r.application_id: r for r in all_rows}
    pool = sum(1 for r in all_rows if r.rank is not None)
    domain = job_domain(job)
    unique = list(dict.fromkeys(ids))  # keeps order, drops repeats
    if len(unique) < 2:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Pick two or three applicants")
    result = []
    for application_id in unique:
        if application_id not in rows:
            raise _not_found()
        result.append(_detail(db, db.get(Application, application_id), rows[application_id], pool, domain))
    return result


@router.put("/applications/{application_id}/status", response_model=ApplicantDetail)
def set_status(
    application_id: int,
    data: StatusUpdate,
    recruiter: RecruiterProfile = Depends(get_current_recruiter),
    db: Session = Depends(get_db),
):
    """Shortlist, move to interviews, select or reject an applicant. The student is notified."""
    application = _own_application(db, recruiter, application_id)
    if data.status not in RECRUITER_STATUSES:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Recruiters cannot set this status")
    if application.status == ApplicationStatus.WITHDRAWN:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The student withdrew this application")
    reasons = ineligibility_reasons(application)
    if reasons and data.status not in (ApplicationStatus.REJECTED, ApplicationStatus.APPLIED):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Not eligible for this job: {'; '.join(reasons)}",
        )

    if application.status != data.status:
        application.status = data.status
        notify_status_changed(db, application)
        db.commit()
    return get_applicant(application_id, recruiter, db)


# --- Interview rounds (FR-R5) -------------------------------------------------


@router.get("/rounds", response_model=list[RoundOut])
def list_rounds(
    job_id: int | None = None,
    recruiter: RecruiterProfile = Depends(get_current_recruiter),
    db: Session = Depends(get_db),
):
    """All rounds of the company's jobs (or of one job), in job and round order."""
    query = (
        select(InterviewRound)
        .join(Job, Job.job_id == InterviewRound.job_id)
        .where(Job.company_id == recruiter.company_id)
        .order_by(InterviewRound.job_id, InterviewRound.round_no)
    )
    if job_id is not None:
        query = query.where(InterviewRound.job_id == job_id)
    return [_round_out(db, r) for r in db.scalars(query)]


@router.post("/jobs/{job_id}/rounds", response_model=RoundOut, status_code=status.HTTP_201_CREATED)
def create_round(
    job_id: int,
    data: RoundIn,
    recruiter: RecruiterProfile = Depends(get_current_recruiter),
    db: Session = Depends(get_db),
):
    """Add the next round (aptitude, technical, HR...) to a job."""
    _own_job(db, recruiter, job_id)
    last = db.scalar(select(func.max(InterviewRound.round_no)).where(InterviewRound.job_id == job_id)) or 0
    interview_round = InterviewRound(job_id=job_id, round_no=last + 1, **data.model_dump())
    db.add(interview_round)
    db.commit()
    return _round_out(db, interview_round)


@router.put("/rounds/{round_id}", response_model=RoundOut)
def update_round(
    round_id: int,
    data: RoundIn,
    recruiter: RecruiterProfile = Depends(get_current_recruiter),
    db: Session = Depends(get_db),
):
    interview_round = _own_round(db, recruiter, round_id)
    old_time = interview_round.scheduled_at
    for field, value in data.model_dump().items():
        setattr(interview_round, field, value)
    if interview_round.scheduled_at is not None and interview_round.scheduled_at != old_time:
        # Everyone already in the round is told the new date and time.
        for application in interview_round.applications:
            if application.status != ApplicationStatus.WITHDRAWN:
                notify_interview_scheduled(db, application, interview_round)
    db.commit()
    return _round_out(db, interview_round)


@router.delete("/rounds/{round_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_round(
    round_id: int, recruiter: RecruiterProfile = Depends(get_current_recruiter), db: Session = Depends(get_db)
) -> Response:
    interview_round = _own_round(db, recruiter, round_id)
    db.execute(delete(application_round).where(application_round.c.round_id == round_id))
    db.delete(interview_round)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/rounds/{round_id}/candidates", response_model=RoundOut)
def set_round_result(
    round_id: int,
    data: RoundResultIn,
    recruiter: RecruiterProfile = Depends(get_current_recruiter),
    db: Session = Depends(get_db),
):
    """Add an applicant to a round, or record their result in it.

    Adding a shortlisted applicant moves their application to "interviewing".
    """
    interview_round = _own_round(db, recruiter, round_id)
    application = _own_application(db, recruiter, data.application_id)
    if application.job_id != interview_round.job_id:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Applicant is for another job")
    if application.status not in (
        ApplicationStatus.SHORTLISTED,
        ApplicationStatus.INTERVIEWING,
        ApplicationStatus.SELECTED,
    ):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Shortlist the applicant first")

    key = (application_round.c.application_id == application.application_id) & (
        application_round.c.round_id == round_id
    )
    existing = db.execute(select(application_round.c.result).where(key)).first()
    if existing is None:
        db.execute(
            insert(application_round).values(
                application_id=application.application_id, round_id=round_id, result=data.result
            )
        )
        if application.status == ApplicationStatus.SHORTLISTED:
            application.status = ApplicationStatus.INTERVIEWING
        notify_interview_scheduled(db, application, interview_round)
    elif existing.result != data.result:
        db.execute(update(application_round).where(key).values(result=data.result))
        if data.result in (RoundResult.PASSED, RoundResult.FAILED):
            notify_round_result(db, application, interview_round, passed=data.result == RoundResult.PASSED)
    db.commit()
    return _round_out(db, interview_round)


@router.delete("/rounds/{round_id}/candidates/{application_id}", response_model=RoundOut)
def remove_from_round(
    round_id: int,
    application_id: int,
    recruiter: RecruiterProfile = Depends(get_current_recruiter),
    db: Session = Depends(get_db),
):
    interview_round = _own_round(db, recruiter, round_id)
    _own_application(db, recruiter, application_id)
    db.execute(
        delete(application_round).where(
            application_round.c.round_id == round_id, application_round.c.application_id == application_id
        )
    )
    db.commit()
    return _round_out(db, interview_round)


# --- Offers (FR-R6) -----------------------------------------------------------


@router.get("/offers", response_model=list[OfferOut])
def list_offers(recruiter: RecruiterProfile = Depends(get_current_recruiter), db: Session = Depends(get_db)):
    offers = db.scalars(
        select(Offer)
        .join(Application)
        .join(Job)
        .where(Job.company_id == recruiter.company_id)
        .order_by(Offer.created_at.desc(), Offer.offer_id.desc())
    )
    return [_offer_out(o) for o in offers]


@router.post("/applications/{application_id}/offer", response_model=OfferOut, status_code=status.HTTP_201_CREATED)
def make_offer(
    application_id: int,
    data: OfferIn,
    recruiter: RecruiterProfile = Depends(get_current_recruiter),
    db: Session = Depends(get_db),
):
    """Record a selection and its offer. The application becomes "selected"."""
    application = _own_application(db, recruiter, application_id)
    if application.offer is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="This applicant already has an offer")
    if application.status in (ApplicationStatus.WITHDRAWN, ApplicationStatus.REJECTED):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"The application is {application.status.value}")
    reasons = ineligibility_reasons(application)
    if reasons:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Not eligible: {'; '.join(reasons)}")

    offer = Offer(application=application, ctc_lpa=data.ctc_lpa, joining_date=data.joining_date)
    application.status = ApplicationStatus.SELECTED
    db.add(offer)
    notify_offer_made(db, offer)
    db.commit()
    db.refresh(offer)
    return _offer_out(offer)


@router.put("/offers/{offer_id}", response_model=OfferOut)
def update_offer(
    offer_id: int,
    data: OfferUpdate,
    recruiter: RecruiterProfile = Depends(get_current_recruiter),
    db: Session = Depends(get_db),
):
    """Change the CTC or joining date, or record that the student accepted or declined."""
    offer = db.get(Offer, offer_id)
    if offer is None:
        raise _not_found()
    _own_application(db, recruiter, offer.application_id)
    for field, value in data.model_dump(exclude_unset=True).items():
        if field == "status" and value is None:
            continue
        setattr(offer, field, value)
    db.commit()
    db.refresh(offer)
    return _offer_out(offer)
