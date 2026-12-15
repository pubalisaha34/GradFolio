"""In-app notifications: the events that create them and the API that reads them."""

from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models import (
    Company,
    Department,
    Notification,
    Project,
    RecruiterProfile,
    Role,
    Skill,
)
from tests.conftest import create_user, login


def notes(db, user, kind: str | None = None) -> list[Notification]:
    db.expire_all()
    query = select(Notification).where(Notification.user_id == user.user_id)
    if kind:
        query = query.where(Notification.type == kind)
    return list(db.scalars(query.order_by(Notification.notification_id)))


@pytest.fixture
def campus(db):
    """Acme with one recruiter; three IT students: Riya knows Python, Kabir knows nothing listed,
    Meera knows Python but has a low CGPA."""
    it = Department(code="IT", name="Information Technology")
    acme = Company(name="Acme")
    hr = create_user(db, "hr@acme.dev", Role.RECRUITER)
    hr.recruiter_profile = RecruiterProfile(full_name="Acme HR", company=acme)
    tpo = create_user(db, "tpo@test.dev", Role.PLACEMENT_CELL)
    python = Skill(canonical_name="Python")
    db.add_all([it, python])
    db.commit()

    students = {}
    for name, cgpa, skills in [("Riya", "8.5", [python]), ("Kabir", "8.0", []), ("Meera", "6.0", [python])]:
        profile = create_user(db, f"{name.lower()}@test.dev", Role.STUDENT, name).student_profile
        profile.department, profile.cgpa, profile.graduation_year = it, Decimal(cgpa), 2026
        profile.skills = skills
        students[name] = profile
    # Kabir lists Flask in a project, which is not one of the job's skills.
    students["Kabir"].projects.append(Project(title="Blog", tech_stack="Flask"))
    db.commit()
    return {"it": it, "acme": acme, "hr": hr, "tpo": tpo, "students": students}


def job_form(**overrides) -> dict:
    form = {
        "title": "Backend Developer",
        "description": "Python APIs.",
        "status": "open",
        "required_skills": ["Python", "SQL"],
        "preferred_skills": [],
        "min_cgpa": "7.0",
        "preferred_certifications": [],
    }
    form.update(overrides)
    return form


def post_job(client, **overrides) -> dict:
    response = client.post("/api/recruiter/jobs", json=job_form(**overrides), headers=login(client, "hr@acme.dev"))
    assert response.status_code == 201, response.text
    return response.json()


# --- Events --------------------------------------------------------------------------


def test_new_open_job_notifies_only_eligible_matching_students(client, db, campus):
    job = post_job(client)
    s = campus["students"]
    [note] = notes(db, s["Riya"].user, "job_match")
    assert note.title == "New job matching your profile"
    assert "Acme posted Backend Developer" in note.message and "1 of its 2 key skills" in note.message
    assert note.link == f"/student/jobs?job={job['job_id']}"
    assert notes(db, s["Kabir"].user) == []  # eligible, but none of the skills
    assert notes(db, s["Meera"].user) == []  # has the skill, but CGPA below 7.0
    [posted] = notes(db, campus["tpo"], "job_posted")
    assert posted.message == "Acme opened Backend Developer. 1 matching student notified."


def test_draft_job_notifies_only_when_opened(client, db, campus):
    job = post_job(client, status="draft")
    riya = campus["students"]["Riya"].user
    assert notes(db, riya) == []
    headers = login(client, "hr@acme.dev")
    assert client.put(f"/api/recruiter/jobs/{job['job_id']}", json=job_form(), headers=headers).status_code == 200
    assert len(notes(db, riya, "job_match")) == 1
    # Editing an already open job does not notify again.
    client.put(f"/api/recruiter/jobs/{job['job_id']}", json=job_form(title="Backend Dev"), headers=headers)
    assert len(notes(db, riya, "job_match")) == 1


def test_application_lifecycle_notifies_student_and_recruiter(client, db, campus):
    job = post_job(client)
    riya = campus["students"]["Riya"]
    hr = campus["hr"]
    student_headers, hr_headers = login(client, "riya@test.dev"), login(client, "hr@acme.dev")

    applied = client.post(f"/api/jobs/{job['job_id']}/apply", headers=student_headers)
    assert applied.status_code == 201, applied.text
    application_id = applied.json()["application_id"]
    assert [n.title for n in notes(db, riya.user, "application_submitted")] == ["Application submitted"]
    [new_applicant] = notes(db, hr, "new_applicant")
    assert new_applicant.message == "Riya applied for Backend Developer."
    assert new_applicant.link == f"/recruiter/applicants?job={job['job_id']}"

    # Shortlist
    response = client.put(
        f"/api/recruiter/applications/{application_id}/status", headers=hr_headers, json={"status": "shortlisted"}
    )
    assert response.status_code == 200, response.text
    [shortlisted] = notes(db, riya.user, "shortlisted")
    assert shortlisted.message == "You have been shortlisted for Backend Developer at Acme."

    # Interview scheduled, then rescheduled
    round_ = client.post(
        f"/api/recruiter/jobs/{job['job_id']}/rounds",
        headers=hr_headers,
        json={"name": "Technical interview", "scheduled_at": "2027-01-10T10:00:00Z"},
    ).json()
    client.put(
        f"/api/recruiter/rounds/{round_['round_id']}/candidates",
        headers=hr_headers,
        json={"application_id": application_id, "result": "scheduled"},
    )
    client.put(
        f"/api/recruiter/rounds/{round_['round_id']}",
        headers=hr_headers,
        json={"name": "Technical interview", "scheduled_at": "2027-01-12T11:00:00Z"},
    )
    scheduled = notes(db, riya.user, "interview_scheduled")
    assert [("10 Jan 2027" in n.message, "12 Jan 2027" in n.message) for n in scheduled] == [(True, False), (False, True)]

    # Round result, then offer
    client.put(
        f"/api/recruiter/rounds/{round_['round_id']}/candidates",
        headers=hr_headers,
        json={"application_id": application_id, "result": "passed"},
    )
    assert "You cleared Technical interview" in notes(db, riya.user, "round_result")[0].message
    offer = client.post(f"/api/recruiter/applications/{application_id}/offer", headers=hr_headers, json={"ctc_lpa": "8"})
    assert offer.status_code == 201, offer.text
    [offer_note] = notes(db, riya.user, "offer_made")
    assert offer_note.message == "You have an offer for Backend Developer at Acme (8 LPA)."
    [recorded] = notes(db, campus["tpo"], "offer_recorded")
    assert recorded.message == "Acme made an offer to Riya for Backend Developer (8 LPA)."


def test_withdrawal_notifies_recruiter(client, db, campus):
    job = post_job(client)
    headers = login(client, "riya@test.dev")
    application_id = client.post(f"/api/jobs/{job['job_id']}/apply", headers=headers).json()["application_id"]
    client.post(f"/api/students/me/applications/{application_id}/withdraw", headers=headers)
    [note] = notes(db, campus["hr"], "application_withdrawn")
    assert note.message == "Riya withdrew their application for Backend Developer."


def test_active_drive_notifies_eligible_students(client, db, campus):
    headers = login(client, "tpo@test.dev")
    body = {
        "company_id": campus["acme"].company_id,
        "title": "Acme campus drive",
        "academic_year": "2026-2027",
        "status": "draft",
        "min_cgpa": "7.0",
        "venue": "Main hall",
        "drive_date": "2027-02-01",
        "department_ids": [campus["it"].department_id],
    }
    drive = client.post("/api/placement/drives", headers=headers, json=body).json()
    s = campus["students"]
    assert notes(db, s["Riya"].user, "drive_created") == []  # a draft tells nobody

    assert client.put(f"/api/placement/drives/{drive['drive_id']}", headers=headers, json={**body, "status": "active"}).status_code == 200
    [note] = notes(db, s["Riya"].user, "drive_created")
    assert note.message == "Acme: Acme campus drive on 01 Feb 2027 at Main hall. You are eligible."
    assert len(notes(db, s["Kabir"].user, "drive_created")) == 1
    assert notes(db, s["Meera"].user, "drive_created") == []  # CGPA below the drive's rule


# --- API -----------------------------------------------------------------------------


def test_list_count_and_mark_read(client, db, campus):
    riya = campus["students"]["Riya"].user
    db.add_all([Notification(user_id=riya.user_id, type="job_match", message=f"Note {i}") for i in range(3)])
    db.commit()
    headers = login(client, "riya@test.dev")

    body = client.get("/api/notifications", headers=headers).json()
    assert (body["total"], body["unread_count"]) == (3, 3)
    assert [n["message"] for n in body["items"]] == ["Note 2", "Note 1", "Note 0"]  # newest first
    assert client.get("/api/notifications/unread-count", headers=headers).json() == {"unread_count": 3}

    first = body["items"][0]["notification_id"]
    assert client.post(f"/api/notifications/{first}/read", headers=headers).json()["is_read"] is True
    unread = client.get("/api/notifications?unread_only=true", headers=headers).json()
    assert (unread["total"], unread["unread_count"]) == (2, 2)
    assert client.post(f"/api/notifications/{first}/unread", headers=headers).json()["is_read"] is False

    assert client.post("/api/notifications/read-all", headers=headers).json() == {"marked": 3, "unread_count": 0}
    assert client.get("/api/notifications/unread-count", headers=headers).json() == {"unread_count": 0}

    assert client.delete(f"/api/notifications/{first}", headers=headers).status_code == 204
    assert client.get("/api/notifications", headers=headers).json()["total"] == 2


def test_users_only_reach_their_own_notifications(client, db, campus):
    riya, kabir = campus["students"]["Riya"].user, campus["students"]["Kabir"].user
    theirs = Notification(user_id=kabir.user_id, type="job_match", message="Kabir's")
    db.add(theirs)
    db.commit()
    headers = login(client, "riya@test.dev")
    assert client.get("/api/notifications", headers=headers).json()["total"] == 0
    for method, path in [
        ("post", f"/api/notifications/{theirs.notification_id}/read"),
        ("post", f"/api/notifications/{theirs.notification_id}/unread"),
        ("delete", f"/api/notifications/{theirs.notification_id}"),
    ]:
        assert getattr(client, method)(path, headers=headers).status_code == 404
    client.post("/api/notifications/read-all", headers=headers)
    db.expire_all()
    assert db.get(Notification, theirs.notification_id).is_read is False
    assert riya.user_id != kabir.user_id


@pytest.mark.parametrize("email", ["student@test.dev", "recruiter@test.dev", "tpo@test.dev", "admin@test.dev"])
def test_every_role_has_notifications(client, users, email):
    assert client.get("/api/notifications", headers=login(client, email)).status_code == 200


def test_notifications_need_login(client):
    assert client.get("/api/notifications").status_code == 401
    assert client.get("/api/notifications/unread-count").status_code == 401
