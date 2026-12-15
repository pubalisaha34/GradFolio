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
│   │   ├── schemas/    request / response shapes (Pydantic)
│   │   └── services/   business rules (profile completeness, eligibility gate, skills)
│   ├── alembic/        database migrations
│   ├── scripts/seed.py demo data
│   └── tests/          pytest tests
├── frontend/           Next.js + Tailwind CSS + shadcn/ui (the web app)
│   └── src/
│       ├── app/        pages: /login, /register, /student, /student/profile, /recruiter, /placement-cell, /admin
│       ├── components/ shared UI (sidebar shell, score ring) and shadcn/ui components in components/ui
│       └── lib/        API client, login state (useAuth), data loading hook
└── docker-compose.yml  runs PostgreSQL, the backend and the frontend together
```

## What works in this version

This is the **foundation**: the placement-portal base that the intelligence layer will sit on.

| Area | Status |
| --- | --- |
| Database | All 22 tables from the ER design (Part A and Part B), with an Alembic migration |
| Login | Email + password, bcrypt hashing, JWT tokens that expire |
| Roles | Student, recruiter, placement cell, admin. Every API route checks the role; students only ever see their own data |
| Student profile | Academic details, skills, projects, internships, certifications (`/api/students/me...`) |
| Student dashboard | Matches mockup 1: profile completeness, open jobs with the eligibility check, application status |
| Placement cell | List of registered students |
| Admin | List of users; create accounts of any role through the API |
| Not built yet | Resume upload and parsing, quality/ATS scores, domain readiness, job matching and ranking, recruiter job posting, drives, interviews, offers, reports. The dashboard shows empty states for these |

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

Stop with `Ctrl+C`, or `docker compose down`. Add `-v` to also delete the database.

### In GitHub Codespaces

The same commands work in a codespace. Run them in the codespace terminal, then open the
**Ports** tab and click the globe icon next to port **3000**. The web app forwards every
`/api/...` request to the backend for you, so you only ever need port 3000.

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
| `GET /students` | placement cell, admin | All students |
| `GET`, `POST /admin/users` | admin | List or create user accounts |

## Security notes

- Change `JWT_SECRET_KEY` to a long random value anywhere outside your own laptop.
- The frontend hides pages a role cannot use, but the real protection is the backend:
  every route checks the token and the role (`backend/app/api/deps.py`).
