# GradFolio

**An AI-enabled campus placement management and intelligent candidate–job matching platform.**
Final-year project, Department of Information Technology, Netaji Subhash Engineering College.

GradFolio is one web application for four kinds of users: **students**, **recruiters**, the
**placement cell (TPO)** and **administrators**. This repository holds the whole project:

```
gradfolio/
├── backend/            FastAPI + SQLAlchemy + PostgreSQL (the API)
│   ├── app/
│   │   ├── api/        routes (auth, students, resumes, domains, jobs, applications, recruiter, placement, admin) and shared dependencies
│   │   ├── core/       settings, password hashing, JWT
│   │   ├── db/         database engine, session, base model class
│   │   ├── domains/    domain readiness: the nine competency frameworks (JSON) and the scoring engine
│   │   ├── matching/   job matching: skill taxonomy, semantic similarity (MiniLM), weighted match score
│   │   ├── models/     one table per entity in the ER design (project guide, section 11)
│   │   ├── resume/     resume intelligence: PDF reading, section detection, field extraction, scoring
│   │   ├── schemas/    request / response shapes (Pydantic)
│   │   └── services/   business rules (profile completeness, eligibility gate, ranking, placement stats, skills, file storage)
│   ├── alembic/        database migrations
│   ├── scripts/        seed.py and seed_placement.py (demo data), make_sample_resumes.py
│   └── tests/          pytest tests; tests/samples/ has sample resume PDFs
├── frontend/           Next.js + Tailwind CSS + shadcn/ui (the web app)
│   └── src/
│       ├── app/        pages: /login, /register, /student/..., /recruiter/..., /placement-cell/..., /admin/...
│       ├── components/ shared UI (sidebar shell, score ring, dashboard pieces in components/dashboard) and shadcn/ui in components/ui
│       └── lib/        API client and types (api.ts, dashboard-api.ts), login state (useAuth), data loading hook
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
| Resume upload and parsing | Upload a PDF or Word .docx (checked for type, size, pages and a text layer), stored as a new version; PyMuPDF + spaCy + rules extract contact details, education, skills, projects, experience, certifications and achievements. See [Resume module](#resume-module) |
| Review screen | `/student/resume` (mockup 2): edit what was extracted, with a confidence badge per field, then save it to the profile |
| Resume scores | Indicative Resume Quality Score and ATS-style score, with a pass/fix list and suggestions. Weights are configurable |
| Domain readiness | Indicative readiness for nine career domains from documented evidence, with per-competency evidence, strengths, gaps and next steps (`/student/readiness`, top domains on the dashboard). Frameworks are configurable. See [Domain readiness module](#domain-readiness-module) |
| Recruiter jobs | `/recruiter/jobs`: post, edit, open/close and delete jobs with required and preferred skills, eligibility rules (minimum CGPA, departments, graduation year, backlogs), experience wanted and valued certifications. Skills can be suggested from the description |
| Job matching | Eligibility gate first, then an explainable Job Match Score per student and job: skills through the skill taxonomy (matched, related, missing), semantic similarity with Sentence Transformers all-MiniLM-L6-v2, and configurable weights. See [Job matching module](#job-matching-module) |
| Student jobs | `/student/jobs`: open jobs with eligibility shown separately from the match score, the full explanation, and Apply. `/student/applications`: status and withdraw |
| Recruiter | Company profile; ranked applicants per job with rank, percentile and a "why this score" panel (mockup 3); compare 2 or 3 applicants side by side with a "why this candidate matches" explanation; skills filter and name search; a hiring funnel per job; shortlist or reject; interview rounds with results; selections and offers. See [Recruiter and placement cell](#recruiter-and-placement-cell) |
| Placement cell | Season dashboard (mockup 4); student records with verification; companies and recruiter logins; placement drives with eligibility rules and attached jobs; monitoring of every application and offer; department-wise reports with CSV download; an analytics page (placement rate, readiness by domain, skills in demand vs. student skills, drive funnels, students at risk with a one-click nudge, CSV and PDF export) |
| Admin | Create accounts of any role, disable or re-enable them; add, rename and delete departments |
| Notifications | In-app notifications for every role: a bell with the unread count in the sidebar and a Notifications page (mark read or unread, mark all as read, delete). See [Notifications](#notifications) |
| Not built yet | OCR for scanned resumes; email and push notifications |

## Putting it online

To get a permanent public link for free (Render + Neon, no installs on your computer), follow
[DEPLOY.md](DEPLOY.md).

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
| `recruiter@gradfolio.dev` | Recruiter (Acme Technologies: 8 applicants, rounds scheduled) |
| `recruiter2@gradfolio.dev` | Recruiter (Northwind Analytics: offers made) |
| `tpo@gradfolio.dev` | Placement cell (3 drives, 15 students across 5 departments) |
| `admin@gradfolio.dev` | Administrator |

Other demo students log in the same way, for example `kabir@gradfolio.dev`. Running the seed
again is safe: it only adds what is missing, so on an older database it fills in the newer demo data.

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

The first time a student opens **Jobs and matches**, the backend downloads the matching model
(about 90 MB), so that page can take up to a minute once. If the download is blocked, matching
uses the built-in fallback instead.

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

Optional, for semantic matching with the MiniLM model: `pip install -r requirements-ml.txt`
(without it, matching uses the built-in fallback).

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
| `POST /students/me/resumes` | student | Upload a resume PDF or .docx (form field `file`); it is stored and parsed |
| `GET /students/me/resumes` | student | All uploaded versions, newest first, with their scores |
| `GET /students/me/resumes/{id}` | student | What the parser extracted, with confidence values, and the latest scores |
| `GET /students/me/resumes/{id}/file` | student | The original PDF or .docx |
| `PUT /students/me/resumes/{id}/verify` | student | Send the corrected data: it is added to the profile and the resume is scored |
| `GET /domains` | logged in | The nine domain frameworks, weights and evidence points in use |
| `GET /students/me/domain-readiness` | student | Readiness for every domain from the current profile (nothing saved) |
| `POST /students/me/domain-readiness` | student | The same, saved as a snapshot (one row per domain) |
| `GET /students/me/domain-readiness/history` | student | Saved snapshots, newest first |
| `GET`, `POST /recruiter/jobs` | recruiter | The company's jobs, or post a new one |
| `GET`, `PUT`, `DELETE /recruiter/jobs/{id}` | recruiter | Read, replace or delete a job (jobs with applicants can only be closed) |
| `POST /recruiter/jobs/extract-skills` | recruiter | Known skills mentioned in a job description |
| `GET /jobs` | student | Open jobs with eligibility and match score (recomputed and stored on every call) |
| `GET /jobs/{id}` | student | One job with the full match explanation |
| `POST /jobs/{id}/apply` | student | Apply; the match result at that moment is frozen with the application |
| `GET /students/me/applications` | student | Own applications with the match score at application time |
| `POST /students/me/applications/{id}/withdraw` | student | Withdraw (while applied or shortlisted) |
| `GET /students` | placement cell, admin | All students |
| `GET`, `PUT /recruiter/company` | recruiter | The recruiter's company profile |
| `GET /recruiter/overview`, `/recruiter/jobs` | recruiter | Headline numbers; the company's jobs with applicant counts |
| `GET /recruiter/jobs/{id}/applicants?skill=Python&skill=SQL&q=asha` | recruiter | Applicants ranked by match score, with rank, percentile and eligibility; optional skills filter and name search |
| `GET /recruiter/applications/{id}` | recruiter | One applicant with the reasons behind the score |
| `GET /recruiter/jobs/{id}/compare?ids=1&ids=2` | recruiter | 2 or 3 applicants side by side, each with readiness and "why this candidate matches" |
| `GET /recruiter/jobs/{id}/funnel` | recruiter | Hiring funnel: applicants per stage and the conversion between stages |
| `PUT /recruiter/applications/{id}/status` | recruiter | Shortlist, reject, select (the student is notified) |
| `GET /recruiter/rounds`, `POST /recruiter/jobs/{id}/rounds` | recruiter | Interview rounds; add a round |
| `PUT /recruiter/rounds/{id}/candidates` | recruiter | Add a shortlisted applicant to a round, or record their result |
| `GET /recruiter/offers`, `POST /recruiter/applications/{id}/offer`, `PUT /recruiter/offers/{id}` | recruiter | Offers: list, record, update status |
| `GET /placement/overview` | placement cell | Everything the placement cell dashboard shows |
| `GET`, `PUT /placement/students/{id}`; `GET /placement/students` | placement cell | Student records (filters: `q`, `department_id`, `graduation_year`, `placed`, `verified`), correct and verify |
| `GET`, `POST /placement/companies`; `POST /placement/companies/{id}/recruiters` | placement cell | Companies and recruiter logins |
| `GET`, `POST /placement/drives`; `PUT`, `DELETE /placement/drives/{id}`; `PUT /placement/drives/{id}/jobs` | placement cell | Drives, their eligibility rules and jobs |
| `GET /placement/applications`, `/placement/offers` | placement cell | Every application and offer (filters: `status`, `company_id`, `drive_id`, `department_id`) |
| `GET /placement/reports/departments`, `.csv`; `/placement/reports/offers.csv` | placement cell | Department-wise report; CSV downloads |
| `GET /placement/analytics`; `/placement/reports/analytics.csv`, `.pdf` | placement cell | Analytics for a department and/or batch (`department_id`, `graduation_year`, `academic_year` for drive funnels), as JSON, CSV or PDF |
| `POST /placement/analytics/nudge` | placement cell | Send chosen students an in-app reminder (optional custom `message`) |
| `GET`, `POST /admin/users`; `PUT /admin/users/{id}` | admin | List, create, disable or re-enable accounts |
| `GET`, `POST /admin/departments`; `PUT`, `DELETE /admin/departments/{id}` | admin | Departments |
| `GET /notifications` | any role | Own notifications, newest first (`unread_only`, `limit`, `offset`), with the unread count |
| `GET /notifications/unread-count` | any role | The number on the bell |
| `POST /notifications/{id}/read`, `/unread`; `POST /notifications/read-all`; `DELETE /notifications/{id}` | any role | Mark read or unread, mark all as read, delete (own notifications only) |

## Resume module

The resume module follows DFD process 3.0 (Resume Processing) and 4.0 (evaluation) from the
project guide. The code is in `backend/app/resume/`, one file per step:

| Step | File | What it does |
| --- | --- | --- |
| 3.1 Validate | `extract.py` | PDF or Word (.docx) files (old .doc files get a clear message), up to `MAX_RESUME_SIZE_MB` (5) and `MAX_RESUME_PAGES` (4), not password-protected, and with real text (scanned images are rejected with a clear message) |
| 3.2 Store | `app/services/storage.py` | Saves the PDF as a new version, either on disk (`local`) or in MinIO/S3 (`minio`, falling back to disk if MinIO is down). The database keeps only the file key |
| 3.3 Extract | `extract.py` | PyMuPDF reads every line of a PDF with its font, size, boldness and position; python-docx reads Word paragraphs, list bullets, tables and page headers. Fonts, images and pages are counted, and two-column layouts are read one column at a time |
| 3.4 Sections | `sections.py` | Finds headings such as Education, Skills, Projects, Experience: about 300 common wordings ("Projects Undertaken", "Internships / Trainings", "Positions of Responsibility"), spaced-out letters ("E D U C A T I O N"), headings on the same line as their content ("Skills: Python, Java") and unlisted headings with a give-away word ("Technical Toolkit") |
| 3.5 Entities | `entities.py` | Regular expressions for e-mail, phone, links, dates ("Aug. 2024 -- Dec. 2024", "May–July 2025", "05/23") and CGPA (a GPA out of 4 is converted to the 10-point scale); education tables (Class X / XII / B.Tech rows); company names without the city; spaCy's named-entity recogniser for names, colleges and companies |
| 3.6 Skills | `skills.py` | A dictionary of about 300 skills across software, data, electronics, mechanical, civil and business maps spellings to one name ("reactjs" to "React"); spaCy's PhraseMatcher finds skills mentioned in projects too |
| 3.7 Structure | `parser.py` | One JSON result with a confidence value (0 to 1) per field, stored in `resumes.parsed_data` |
| 3.8, 3.9 Review | `/student/resume` page, `app/services/resumes.py` | The student corrects the fields; the newest verified resume **replaces** what earlier resumes put in the profile (items added by hand on the profile page are never removed); CGPA and graduation year only fill empty fields |
| 4.0 Score | `scoring.py`, `bullets.py`, `scoring_weights.json` | Rule-based checks with weights, giving the two scores and suggestions, plus line-by-line feedback on every bullet point (action verb, numbers, result, length, vague words, passive voice, "I") and formatting checks (font size, consistent dates, dates on every job) |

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

**Measuring accuracy.** `backend/tests/eval_resumes/` holds realistic made-up resumes in many
layouts (LaTeX, Word, two-column, Indian table-style CVs, mechanical, civil, commerce), each with
the right answers in `truth.json`, plus two holdout sets that were not used to tune the parser.
Run `python -m scripts.eval_parser -v` from `backend/` for accuracy per field and every miss
(`--dir` points it at another folder with its own `truth.json`). Recreate the files with
`python -m scripts.make_eval_resumes`. `tests/test_resume_accuracy.py` fails if accuracy drops.

**Known limits.** Scanned resumes need OCR (future scope). Unusual layouts, tables and heading
names that are not in the list can put text in the wrong section; that is why the student
reviews every field before anything is saved or scored.

## Domain readiness module

Module 5 (report section 4.8) scores how much **documented evidence** a student's profile and
verified resume hold for each of nine career domains: Software Engineering, Data Science,
Artificial Intelligence and Machine Learning, Cybersecurity, Cloud Computing, DevOps, Web
Development, Business Analytics and Embedded Systems. The code is in `backend/app/domains/`:

| File | What it does |
| --- | --- |
| `frameworks.json` | The nine frameworks: each domain's competency categories, their weights (adding up to 1), and the skills and keywords that count as evidence |
| `engine.py` | The scoring rules. No database code, so it is easy to test |
| `evidence.py` | Collects evidence from the profile (skills, projects, experience, certifications, achievements) and internship descriptions from the newest verified resume |
| `service.py` | Copies the config into the `domains` and `domain_competencies` tables and saves results in `domain_assessments` |

**How a score is worked out.** For each competency, every piece of evidence that mentions one
of its skills or keywords earns points: a listed skill 1 (once per competency), each project 2,
each internship or experience entry 3, each certification 2, each achievement 1. The points are
capped at a saturation value (6), giving an evidence score `e = min(1, points / 6)`. The domain
score is `100 x sum(weight x e)`. Competencies with `e` of at least 0.67 are shown as strengths,
those below 0.34 as gaps, and the next steps come from the competencies where more evidence
would raise the score most. The worked example in the report (52.5 for Software Engineering)
is a test in `backend/tests/test_domain_engine.py`.

**About the scores.** Readiness scores are indicative platform indicators based only on the
evidence documented in the profile and resume. They are **not** a measure of a student's
actual competence: a student may be highly skilled in something they have not written down.
The API returns this disclaimer with every result and the readiness page shows it at the top.

**When results are saved.** Looking at the page computes readiness live. A snapshot (one row
per domain in `domain_assessments`, with the framework version) is saved when a resume is
verified and when the student presses **Save snapshot**, so the history shows progress.

**Changing the frameworks.** Edit `backend/app/domains/frameworks.json`, or copy it and point
`DOMAIN_FRAMEWORKS_PATH` at your copy. Change `version` whenever you change a weight or a list,
so saved results show which framework produced them. Weights of a domain must add up to 1;
the backend refuses to start scoring with a clear error otherwise. `sources` limits where a
competency's evidence may come from (for example "Cloud certifications" only counts
certifications). Restart the backend, then run `python -m scripts.seed` to update the
`domains` tables (it is safe to run again; existing demo data is left alone).

## Job matching module

Job matching follows DFD process 6.0 from the project guide. The code is in
`backend/app/matching/` (pure logic) and `backend/app/services/matching.py` (database side).

| Step | Where | What it does |
| --- | --- | --- |
| 6.1 Job description | `/recruiter/jobs`, `app/services/jobs.py` | Required and preferred skills are normalised through the skill taxonomy ("ReactJS" becomes "React"); "Suggest skills" finds known skills in the description |
| 6.2 Eligibility gate | `app/services/eligibility.py` | Minimum CGPA, maximum active backlogs, eligible departments and graduation year, from the verified profile. A student who fails is stored with the reasons and is **never scored** |
| 6.3 Skill match | `matching/taxonomy.py`, `skill_families.json` | Each job skill is *matched* (same canonical skill, exact or alias, credit 1), *partly matched* (a related skill: same family such as Flask for Django, or one that implies it such as React for JavaScript; credit 0.5) or *missing* (0). Preferred skills count half as much as required ones |
| 6.4 Semantic similarity | `matching/semantic.py` | Projects, experience and certifications are compared with the job text by meaning: Sentence Transformers **all-MiniLM-L6-v2** turns each text into a 384-number embedding, compared with cosine similarity, `cos(A, B) = A·B / (|A| × |B|)` |
| 6.5 Weighted score | `matching/engine.py`, `match_weights.json` | Six parts, each 0 to 100, combined as a weighted average |
| 6.6 Explanation | stored in `job_match_results` | Matched, partly matched and missing skills, relevant projects, every part's score and contribution, and suggestions |

**Weights.** Defaults in `backend/app/matching/match_weights.json` (illustrative, to be tuned during
testing): skills 30, projects 20, experience 15, education 15, certifications 10, resume quality 10.
Match = Σ(weight × part) / Σ(weights), so it stays on a 0 to 100 scale. If a job lists no skills,
that part is left out and the others share its weight. To change them, edit the file (or copy it and
set `MATCH_WEIGHTS_PATH`), change its `version`, and restart the backend. Every stored result records
the weights version used. Related-skill groups are in `skill_families.json`.

**The model.** all-MiniLM-L6-v2 has about 22 million parameters, runs on a normal CPU and is about
**90 MB** to download. It needs the optional packages in `backend/requirements-ml.txt`
(sentence-transformers and a CPU-only PyTorch, about 200 MB to download, ~800 MB installed). The
Docker image installs them by default (`--build-arg INSTALL_ML=false` skips them). The model is loaded
**lazily**: nothing happens at start-up; the first match downloads it once (kept in the `modelcache`
volume) and keeps it in memory, and embeddings are cached. To download it ahead of time:
`docker compose exec backend python -m scripts.download_model`.

**Fallback.** If the packages are missing, the model cannot be downloaded (no internet), or
`SEMANTIC_BACKEND=lexical`, matching uses a built-in word-overlap method (skill spellings normalised,
common words removed, same cosine formula). It never fails but only sees shared words, not meaning.
The tests and CI use it, so they need no download. Each explanation says which method was used.

**Stored results.** Each time a student opens the job list or a job, their results are recomputed from
the current profile and saved in `job_match_results`. When they apply, that row is frozen as the
application's snapshot (`applications.match_id`), so what the recruiter sees stays auditable.

## Recruiter and placement cell

**Ranking** (`app/services/ranking.py`). The recruiter's applicant list follows the project guide:
the eligibility gate comes first, then eligible applicants are ranked by their Job Match Score
from `job_match_results`. *Rank* is the position by score (equal scores share a rank); *percentile*
is the share of the other eligible applicants the student scored above. Ineligible applicants are
listed with their reasons and are never ranked. The score shown is the application's frozen match
snapshot (`applications.match_id`, see [Job matching module](#job-matching-module)), or the newest
result if there is none; an applicant without a result is shown as "not scored yet". The panel also
shows the partly matched skills and each part of the score from the stored explanation.

**Comparing candidates** (`app/services/recruiter_insights.py`). Tick 2 or 3 applicants and press
Compare. The table puts the match score and each of its parts, the ATS-style score, readiness, CGPA,
backlogs, matched, partly matched and missing skills, relevant projects and experience side by side,
and marks the best value in each row. Above it, each candidate gets a *why this candidate matches*
summary with strengths and concerns. Every sentence comes from a number already stored (the match
explanation, the required skills covered, the relevant projects the engine found, the CGPA margin over
the job's minimum), so nothing is re-scored. *Readiness* is the candidate's current Domain Readiness
score for the job's domain; jobs do not name a domain, so it is the domain whose competency skills
overlap most with the job's skills.

**Skills filter.** The chips above the applicant list show every skill the applicants list, most
common first. Choosing several shows only applicants who have all of them (names go through the
skill taxonomy, so `reactjs` finds React). The name search narrows the list too. Filtering never
changes a rank: ranks always come from the whole eligible pool.

**Hiring funnel.** For each job: Applied, Eligible, Shortlisted, Interviewed, Selected and Offer
accepted. Each stage counts everyone who reached at least that far, so a candidate rejected after an
interview round still counts as interviewed. Withdrawn applications are left out and counted
separately.

**Eligibility.** A job's own rules (minimum CGPA, backlogs, departments, batch) are checked by
`app/services/eligibility.py`. If the job belongs to a placement drive, the drive's rules
(set by the placement cell, including eligible departments) are checked as well
(`app/services/placement.py`). A recruiter cannot shortlist or make an offer to an ineligible applicant.

**Placed.** A student counts as placed when they hold at least one offer they have not declined.
CTC figures in reports use each placed student's best offer.

**Privacy.** A recruiter only ever sees their own company's jobs, applicants, rounds and offers;
anything else answers "not found". Students are notified when they are shortlisted, added to a
round, get a result, are selected or rejected, and when an offer is recorded.

## Notifications

In-app notifications tell each user what changed without them having to look. The bell at the
top of the sidebar shows the unread count (refreshed every 30 seconds, when the window gets focus,
and at once after a change on the Notifications page). Clicking a notification marks it read and
opens the page it is about.

| Event | Who is notified |
| --- | --- |
| A student applies | The student (confirmation) and the company's recruiters |
| A student withdraws | The company's recruiters |
| Shortlisted, moved to interviews, selected or rejected | The student |
| Added to an interview round, or the round is rescheduled | The student, with the date and time |
| A round result is recorded (cleared or not) | The student |
| An offer is made | The student, and the placement cell |
| A job is opened (posted as open, or a draft is opened) | Eligible students who have at least one of its key skills (or every eligible student if it lists no skills), and the placement cell |
| A placement drive is opened (created as active, or a draft is made active) | Every student who meets the drive's rules |
| The placement cell nudges a student from the analytics page | That student, pointing to open jobs or to their readiness page |

How it works: every event calls one function in `backend/app/services/notifications.py`, which
adds rows to the `notifications` table in the same transaction as the change itself (so nothing is
sent for a change that failed). Each row has a type, a short title, the message, a link inside the
web app and a read flag. The "matching job" check is deliberately quick (eligibility gate plus
skill overlap) rather than the full match score, because it runs for every student when a job
is posted.

**Access.** Every user only ever sees and changes their own notifications: the user comes from the
login token, and another user's notification answers "not found".

**Demo data.** `python -m scripts.seed` creates demo notifications from the demo applications and
offers (only while the table is empty). Log in as `recruiter@gradfolio.dev`, `tpo@gradfolio.dev`
or a demo student such as `priya@gradfolio.dev` to see them.

**Future scope.** Email and push notifications (for example through an SMTP service and Web Push)
would reuse the same events: each `notify_...` call would also hand the message to those channels,
with a per-user setting for which ones they want. Real-time delivery over WebSockets or
server-sent events could replace the 30-second polling.

## Security notes

- Change `JWT_SECRET_KEY` to a long random value anywhere outside your own laptop.
- The frontend hides pages a role cannot use, but the real protection is the backend:
  every route checks the token and the role (`backend/app/api/deps.py`).
- Uploaded resumes are checked before anything is stored (PDF signature, size, page count), file
  keys are generated by the server, and students can only read their own resumes.
- Change the MinIO user and password in `docker-compose.yml` anywhere outside local development.
