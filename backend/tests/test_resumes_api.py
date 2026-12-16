"""Resume upload, review and scoring through the API."""

from app.models import Role
from app.services.storage import LocalStorage
from tests.conftest import create_user, login, sample_pdf


def _upload(client, headers, name="strong_single_column.pdf", data: bytes | None = None, content_type="application/pdf"):
    files = {"file": (name, data if data is not None else sample_pdf(name), content_type)}
    return client.post("/api/students/me/resumes", headers=headers, files=files)


def _verified_payload(parsed: dict) -> dict:
    """Build the review screen's request from the parser output (student accepts everything)."""
    return {
        "contact": {k: v for k, v in parsed["contact"].items() if k != "confidence"},
        "summary": parsed["summary"],
        "education": [{k: e[k] for k in ("institution", "degree", "start_year", "end_year", "score", "score_type")}
                      for e in parsed["education"]],
        "skills": [s["name"] for s in parsed["skills"]],
        "projects": [{k: p[k] for k in ("title", "description", "tech_stack")} for p in parsed["projects"]],
        "experience": [{k: e[k] for k in ("organization", "role_title", "start_date", "end_date", "description")}
                       for e in parsed["experience"]],
        "certifications": [{k: c[k] for k in ("name", "issuer", "issue_date")} for c in parsed["certifications"]],
        "achievements": [a["text"] for a in parsed["achievements"]],
    }


def test_upload_parses_and_stores_the_pdf(client, users):
    headers = login(client, "student@test.dev")
    response = _upload(client, headers)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["version_no"] == 1
    assert body["parse_status"] == "parsed"
    assert body["original_filename"] == "strong_single_column.pdf"
    assert body["parsed_data"]["contact"]["email"] == "ananya.roy@example.com"
    assert "raw_text" not in body["parsed_data"]

    # The original PDF can be downloaded again.
    pdf = client.get(f"/api/students/me/resumes/{body['resume_id']}/file", headers=headers)
    assert pdf.status_code == 200
    assert pdf.content == sample_pdf("strong_single_column.pdf")


def test_each_upload_is_a_new_version(client, users):
    headers = login(client, "student@test.dev")
    _upload(client, headers)
    _upload(client, headers, "sparse_resume.pdf")
    versions = client.get("/api/students/me/resumes", headers=headers).json()
    assert [v["version_no"] for v in versions] == [2, 1]


def test_invalid_uploads_are_rejected_and_not_stored(client, users):
    headers = login(client, "student@test.dev")
    assert _upload(client, headers, "notes.txt", b"plain text", "text/plain").status_code == 422
    scanned = _upload(client, headers, "scanned_image.pdf")
    assert scanned.status_code == 422
    assert "scanned" in scanned.json()["detail"]
    assert client.get("/api/students/me/resumes", headers=headers).json() == []


def test_verify_saves_profile_and_scores(client, users):
    headers = login(client, "student@test.dev")
    uploaded = _upload(client, headers).json()
    payload = _verified_payload(uploaded["parsed_data"])
    # The student corrects a field on the review screen before saving.
    payload["projects"][0]["title"] = "Face Recognition Attendance"

    response = client.put(f"/api/students/me/resumes/{uploaded['resume_id']}/verify", headers=headers, json=payload)
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["resume"]["parse_status"] == "verified"
    assert result["changes"]["projects_added"] == 3
    assert result["changes"]["filled_in"] == ["CGPA", "Graduation year"]
    analysis = result["resume"]["analysis"]
    assert float(analysis["quality_score"]) > 80
    assert analysis["ats_checks"] and analysis["quality_checks"]
    assert "not the result of any company's ATS" in analysis["disclaimer"]

    profile = client.get("/api/students/me", headers=headers).json()
    assert profile["cgpa"] == "8.62"
    assert profile["graduation_year"] == 2027
    assert "Face Recognition Attendance" in [p["title"] for p in profile["projects"]]
    assert {"Python", "React", "Docker"} <= {s["canonical_name"] for s in profile["skills"]}
    assert len(profile["experiences"]) == 2
    assert len(profile["certifications"]) == 3

    dashboard = client.get("/api/students/me/dashboard", headers=headers).json()
    assert dashboard["resume_quality_score"] == analysis["quality_score"]
    assert dashboard["ats_score"] == analysis["ats_score"]


def test_verifying_twice_does_not_duplicate_profile_items(client, users):
    headers = login(client, "student@test.dev")
    uploaded = _upload(client, headers).json()
    payload = _verified_payload(uploaded["parsed_data"])
    url = f"/api/students/me/resumes/{uploaded['resume_id']}/verify"
    client.put(url, headers=headers, json=payload)
    second = client.put(url, headers=headers, json=payload).json()
    assert second["changes"]["projects_added"] == 0
    assert second["changes"]["skills_added"] == 0
    assert len(client.get("/api/students/me", headers=headers).json()["projects"]) == 3


def test_students_cannot_see_each_others_resumes(client, db, users):
    create_user(db, "other@test.dev", Role.STUDENT)
    uploaded = _upload(client, login(client, "student@test.dev")).json()
    other = login(client, "other@test.dev")
    assert client.get(f"/api/students/me/resumes/{uploaded['resume_id']}", headers=other).status_code == 404
    assert client.get(f"/api/students/me/resumes/{uploaded['resume_id']}/file", headers=other).status_code == 404


def test_only_students_can_upload(client, users):
    assert _upload(client, login(client, "recruiter@test.dev")).status_code == 403
    assert client.post("/api/students/me/resumes").status_code == 401


def test_local_storage_stays_inside_its_folder(tmp_path):
    storage = LocalStorage(tmp_path)
    storage.save("resumes/1/v1.pdf", b"%PDF-1.7")
    assert storage.load("resumes/1/v1.pdf") == b"%PDF-1.7"
    storage.delete("resumes/1/v1.pdf")
    try:
        storage.save("../outside.pdf", b"x")
        raise AssertionError("a key outside the folder must be refused")
    except ValueError:
        pass


def test_minio_storage_creates_its_bucket_once():
    """MinioStorage talks to MinIO through its client; a fake client stands in for the server here."""
    from app.services.storage import MinioStorage

    class FakeResponse:
        def __init__(self, data):
            self.data = data

        def read(self):
            return self.data

        def close(self):
            pass

        def release_conn(self):
            pass

    class FakeMinio:
        def __init__(self):
            self.buckets, self.objects = set(), {}

        def bucket_exists(self, bucket):
            return bucket in self.buckets

        def make_bucket(self, bucket):
            self.buckets.add(bucket)

        def put_object(self, bucket, key, stream, length, content_type):
            self.objects[key] = stream.read(length)

        def get_object(self, bucket, key):
            return FakeResponse(self.objects[key])

        def remove_object(self, bucket, key):
            del self.objects[key]

    storage = MinioStorage("localhost:9000", "user", "secret", "resumes", secure=False)
    storage.client = FakeMinio()
    storage.save("resumes/1/v1.pdf", b"%PDF-1.7")
    assert storage.client.buckets == {"resumes"}
    assert storage.load("resumes/1/v1.pdf") == b"%PDF-1.7"
    storage.delete("resumes/1/v1.pdf")
    assert storage.client.objects == {}


def test_uploads_fall_back_to_local_disk_when_minio_is_down(tmp_path):
    from app.services.storage import FallbackStorage

    class BrokenStorage:
        def save(self, key, data, content_type="application/pdf"):
            raise ConnectionError("MinIO is not running")

        def load(self, key):
            raise ConnectionError("MinIO is not running")

        def delete(self, key):
            raise ConnectionError("MinIO is not running")

    storage = FallbackStorage(BrokenStorage(), LocalStorage(tmp_path))
    storage.save("resumes/1/v1.pdf", b"%PDF-1.7")
    assert storage.load("resumes/1/v1.pdf") == b"%PDF-1.7"
    storage.delete("resumes/1/v1.pdf")
    assert not (tmp_path / "resumes/1/v1.pdf").exists()


def test_new_tech_used_in_several_projects_is_created_once(client, users):
    """A skill that is only in project tech stacks (not the skills list) must not be created twice."""
    headers = login(client, "student@test.dev")
    uploaded = _upload(client, headers).json()
    payload = _verified_payload(uploaded["parsed_data"])
    payload["skills"] = ["Python"]
    payload["projects"] = [
        {"title": "Game engine", "description": None, "tech_stack": "Rust, WebGPU"},
        {"title": "CLI tool", "description": None, "tech_stack": "Rust, Clap"},
    ]
    response = client.put(f"/api/students/me/resumes/{uploaded['resume_id']}/verify", headers=headers, json=payload)
    assert response.status_code == 200, response.text


def test_word_resume_upload_and_download(client, users):
    from pathlib import Path

    headers = login(client, "student@test.dev")
    data = (Path(__file__).parent / "eval_resumes" / "word_styled.docx").read_bytes()
    docx_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    response = _upload(client, headers, name="cv.docx", data=data, content_type=docx_type)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["parse_status"] == "parsed"
    assert body["parsed_data"]["contact"]["email"] == "ishita.sen.demo@example.com"
    download = client.get(f"/api/students/me/resumes/{body['resume_id']}/file", headers=headers)
    assert download.headers["content-type"] == docx_type
    assert download.content == data


def test_verify_returns_line_by_line_feedback(client, users):
    headers = login(client, "student@test.dev")
    uploaded = _upload(client, headers).json()
    url = f"/api/students/me/resumes/{uploaded['resume_id']}/verify"
    analysis = client.put(url, headers=headers, json=_verified_payload(uploaded["parsed_data"])).json()["resume"]["analysis"]
    points = analysis["bullet_feedback"]
    assert points and analysis["bullet_summary"]["total"] == len(points)
    assert {"text", "where", "score", "verdict", "issues", "strengths"} <= set(points[0])


def test_newer_resume_replaces_items_from_the_older_one(client, users):
    headers = login(client, "student@test.dev")
    first = _upload(client, headers).json()
    payload = _verified_payload(first["parsed_data"])
    client.put(f"/api/students/me/resumes/{first['resume_id']}/verify", headers=headers, json=payload)
    # A project added by hand on the profile page must survive.
    client.post("/api/students/me/projects", headers=headers, json={"title": "Hand-made project"})

    second = _upload(client, headers).json()
    newer = _verified_payload(second["parsed_data"])
    dropped = newer["projects"].pop()["title"]
    newer["skills"] = [s for s in newer["skills"] if s != "Docker"]
    result = client.put(f"/api/students/me/resumes/{second['resume_id']}/verify", headers=headers, json=newer).json()
    assert result["changes"]["projects_removed"] == 1
    assert result["changes"]["skills_removed"] >= 1

    profile = client.get("/api/students/me", headers=headers).json()
    titles = [p["title"] for p in profile["projects"]]
    assert dropped not in titles
    assert "Hand-made project" in titles
    assert "Docker" not in {s["canonical_name"] for s in profile["skills"]}
