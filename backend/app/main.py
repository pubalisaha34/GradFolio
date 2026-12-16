"""Entry point of the GradFolio API.

Run locally with:  uvicorn app.main:app --reload
Interactive docs:  http://localhost:8000/docs
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    admin,
    applications,
    auth,
    domains,
    jobs,
    meta,
    notifications,
    placement,
    placement_analytics,
    recruiter,
    recruiter_jobs,
    resumes,
    roadmap,
    students,
)
from app.core.config import get_settings

settings = get_settings()
settings.check_production_settings()

app = FastAPI(title=settings.app_name, version="0.1.0")

# Allow the Next.js frontend (a different origin) to call the API from the browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (
    meta.router,
    auth.router,
    students.router,
    resumes.router,
    admin.router,
    domains.router,  # domain readiness
    recruiter_jobs.router,  # recruiter job postings
    jobs.router,  # jobs, match scores and applying, for students
    applications.router,  # the student's own applications
    recruiter.router,  # recruiter company profile, ranked applicants, rounds and offers
    placement.router,  # placement cell dashboard, drives and reports
    placement_analytics.router,  # placement cell analytics, nudges and report exports
    notifications.router,  # in-app notifications, for every role
    roadmap.router,  # skill-gap roadmap for a target job or domain, for students
):
    app.include_router(router, prefix=settings.api_prefix)
