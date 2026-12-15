# GradFolio

**An AI-enabled campus placement management and intelligent candidate–job matching platform.**
Final-year project, Department of Information Technology, Netaji Subhash Engineering College.

GradFolio is one web application for four kinds of users: **students**, **recruiters**, the
**placement cell (TPO)** and **administrators**. This repository holds the whole project:

```
gradfolio/
├── backend/            FastAPI + SQLAlchemy + PostgreSQL (the API)
│   ├── app/
│   │   ├── api/        routes (auth, students, admin) and shared dependencies (login, role checks)
│   │   ├── core/       settings, password hashing, JWT
│   │   ├── db/         database engine, session, base model class
│   │   ├── models/     one table per entity in the ER design (project guide, section 11)
│   │   ├── resume/     resume intelligence: PDF reading, section detection, field extraction, scoring
│   │   ├── schemas/    request / response shapes (Pydantic)
│   │   └── services/   business rules (profile completeness, eligibility gate, skills, file storage)
│   ├── alembic/        database migrations
│   ├── scripts/        seed.py (demo data), make_sample_resumes.py
│   └── tests/          pytest tests; tests/samples/ has sample resume PDFs
├── frontend/           Next.js + Tailwind CSS + shadcn/ui (the web app)
│   └── src/
│       ├── app/        pages: /login, /register, /student, /student/profile, /student/resume, /recruiter, /placement-cell, /admin
│       ├── components/ shared UI (sidebar shell, score ring) and shadcn/ui components in components/ui
│       └── lib/        API client, login state (useAuth), data loading hook
└── docker-compose.yml  runs PostgreSQL, the backend and the frontend together (MinIO optional)
```

## What works in this version

The placement-portal foundation plus the first part of the intelligence layer: resume upload,
parsing and indicative scoring.

| Area | Status |
| --- | --- |
| Database | All 22 tables from the ER design (Part A and Part B), with an Alembic migration |
| Login | Email + password, bcrypt hashing, JWT tokens that expire |
| Roles | Student, recruiter, placement cell, admin. Every API route checks the role; students only ever see their own data |
| Student profile | Academic details, skills, projects, internships, certifications (`/api/students/me...`) |
| Student dashboard | Matches mockup 1: resume scores, profile completeness, open jobs with the eligibility check, application status |
| Resume upload and parsing | Upload a PDF (checked for type, size, pages and a text layer), stored as a new version; PyMuPDF + spaCy + rules extract contact details, education, skills, projects, experience, certifications and achievements. See [Resume module](#resume-module) |
| Review screen | `/student/resume` (mockup 2): edit what was extracted, with a confidence badge per field, then save it to the profile |
| Resume scores | Indicative Resume Quality Score and ATS-style score, with a pass/fix list and suggestions. Weights are configurable |
| Placement cell | List of registered students |
| Admin | List of users; create accounts of any role through the API |
| Not built yet | Domain readiness, job matching and ranking, recruiter job posting, drives, interviews, offers, reports, OCR for scanned resumes. The dashboard shows empty states for these |

## Running it with Docker (easiest)

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/).

```bash
docker compose up --build                            # first time takes a few minutes
docker compose exec backend python -m scripts.seed   # in a second terminal, once: adds demo data
```

Then open:

- **Web app:** http://localhost:3000
- **API documentation (try every endpoint):** http://localhost:8000/docs

Demo accounts (password for all: `Password123`):

| Email | Role |
| --- | --- |
| `student@gradfolio.dev` | Student (profile partly filled in) |
| `recruiter@gradfolio.dev` | Recruiter |
| `tpo@gradfolio.dev` | Placement cell |
| `admin@gradfolio.dev` | Administrator |

Stop with `Ctrl+C`, or `docker compose down`. Add `-v` to also delete the database and uploaded files.

Uploaded resume PDFs are kept in a Docker volume (`resumefiles`). To store them in MinIO, an
S3-compatible object store, start it as well:

```bash
STORAGE_BACKEND=minio docker compose --profile minio up -d --build
```

MinIO's console is then at http://localhost:9001 (user `gradfolio`, password `gradfolio-secret`).
If MinIO is not running, uploads are saved to the volume instead, so they never fail because of it.

### In GitHub Codespaces

The same commands work in a codespace. Run them in the codespace terminal, then open the
**Ports** tab and click the globe icon next to port **3000**. The web app forwards every
`/api/...` request to the backend for you, so you only ever need port 3000.

To try the resume module, log in as `student@gradfolio.dev`, open **Resume analysis** and upload
one of the sample PDFs from `backend/tests/samples/` (download it from the codespace's file explorer
with right-click > Download, or use your own resume).

If you stop the codespace (or it times out), your files and database are kept. When you open
it again, run `docker compose up -d` to start the app again.

## Running it without Docker (for development)

You need Python 3.12+, Node.js 22+ and PostgreSQL 16 (or just start the database with
`docker compose up db`).

**Backend**

```bash
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                 # then edit if your database is different
alembic upgrade head                 # create the tables
python -m scripts.seed               # optional demo data
uvicorn app.main:app --reload        # http://localhost:8000/docs
```

Without Docker, uploaded resumes are saved in `backend/storage/` (set by `STORAGE_BACKEND=local`
and `LOCAL_STORAGE_DIR` in `.env`). The spaCy English model is installed by `requirements.txt`.

**Frontend**

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev                          # http://localhost:3000
```

## Tests

```bash
cd backend
pytest                               # uses an in-memory SQLite database, no setup needed
```

To run the same tests against PostgreSQL, set `TEST_DATABASE_URL` to an **empty** database
(the tests create and drop tables):

```bash
TEST_DATABASE_URL=postgresql+psycopg://gradfolio:gradfolio@localhost:5432/gradfolio_test pytest
```

For the frontend, `npm run lint` and `npm run build` check for errors. GitHub Actions runs all of
these on every pull request (`.github/workflows/ci.yml`).

## Changing the database

1. Edit or add a model in `backend/app/models/`.
2. Create a migration: `alembic revision --autogenerate -m "short description"`.
3. Read the generated file in `backend/alembic/versions/`, then apply it: `alembic upgrade head`.

## Main API endpoints

All routes are under `/api`. The full, interactive list is at http://localhost:8000/docs.

| Method and path | Who | What |
| --- | --- | --- |
| `POST /auth/register` | anyone | Create a student account |
| `POST /auth/login` | anyone | Log in (form fields `username`, `password`); returns a JWT |
| `GET /auth/me` | logged in | The current user |
| `GET /departments` | anyone | Departments for the profile form |
| `GET`, `PUT /students/me` | student | Read or update own profile (incl. skills) |
| `POST`, `DELETE /students/me/projects`, `/experiences`, `/certifications` | student | Add or remove items |
| `GET /students/me/dashboard` | student | Everything the dashboard shows |
| `POST /students/me/resumes` | student | Upload a resume PDF (form field `file`); it is stored and parsed |
| `GET /students/me/resumes` | student | All uploaded versions, newest first, with their scores |
| `GET /students/me/resumes/{id}` | student | What the parser extracted, with confidence values, and the latest scores |
| `GET /students/me/resumes/{id}/file` | student | The original PDF |
| `PUT /students/me/resumes/{id}/verify` | student | Send the corrected data: it is added to the profile and the resume is scored |
| `GET /students` | placement cell, admin | All students |
| `GET`, `POST /admin/users` | admin | List or create user accounts |

## Resume module

The resume module follows DFD process 3.0 (Resume Processing) and 4.0 (evaluation) from the
project guide. The code is in `backend/app/resume/`, one file per step:

| Step | File | What it does |
| --- | --- | --- |
| 3.1 Validate | `extract.py` | Only PDFs, up to `MAX_RESUME_SIZE_MB` (5) and `MAX_RESUME_PAGES` (4), not password-protected, and with real text (scanned images are rejected with a clear message) |
| 3.2 Store | `app/services/storage.py` | Saves the PDF as a new version, either on disk (`local`) or in MinIO/S3 (`minio`, falling back to disk if MinIO is down). The database keeps only the file key |
| 3.3 Extract | `extract.py` | PyMuPDF reads every line with its font, size, boldness and position; also counts fonts, images, pages and detects two-column layouts |
| 3.4 Sections | `sections.py` | Finds headings such as Education, Skills, Projects, Experience (a list of common wordings; style raises the confidence) |
| 3.5 Entities | `entities.py` | Regular expressions for e-mail, phone, links, dates and CGPA; spaCy's named-entity recogniser for names, colleges and companies |
| 3.6 Skills | `skills.py` | A skill dictionary maps spellings to one name ("reactjs" to "React"); spaCy's PhraseMatcher finds skills mentioned in projects too |
| 3.7 Structure | `parser.py` | One JSON result with a confidence value (0 to 1) per field, stored in `resumes.parsed_data` |
| 3.8, 3.9 Review | `/student/resume` page, `app/services/resumes.py` | The student corrects the fields; new items are **added** to the profile (nothing is deleted), CGPA and graduation year only fill empty fields |
| 4.0 Score | `scoring.py`, `scoring_weights.json` | Rule-based checks with weights, giving the two scores and suggestions |

**About the scores.** Both are GradFolio's own rule-based checks and are labelled *indicative*
everywhere they appear. The "ATS-style" score estimates whether software can read the file
(text layer, standard headings, one column, contact details as text, few fonts, no images,
page count); it is **not** the result of any commercial Applicant Tracking System.

**Changing the weights.** Edit `backend/app/resume/scoring_weights.json`, or copy it and point
`SCORING_WEIGHTS_PATH` at your copy. Each check's weight is its share of the score; 0 turns a
check off. The `limits` section holds the targets (for example how many skills count as "enough").
Restart the backend after changing it.

**Sample resumes** (all made up) are in `backend/tests/samples/`: a strong single-column resume,
a sparse one, a two-column one, a scanned image (rejected on upload) and a Word-style export
where bullets and right-aligned dates are separate pieces of text. Recreate them with
`python -m scripts.make_sample_resumes`.

**Known limits.** Scanned resumes need OCR (future scope). Unusual layouts, tables and heading
names that are not in the list can put text in the wrong section; that is why the student
reviews every field before anything is saved or scored.

## Security notes

- Change `JWT_SECRET_KEY` to a long random value anywhere outside your own laptop.
- The frontend hides pages a role cannot use, but the real protection is the backend:
  every route checks the token and the role (`backend/app/api/deps.py`).
- Uploaded resumes are checked before anything is stored (PDF signature, size, page count), file
  keys are generated by the server, and students can only read their own resumes.
- Change the MinIO user and password in `docker-compose.yml` anywhere outside local development.
