# lab-tutor-be

Backend for a planned Data Structures and Algorithms programming-lab website. Students will browse course topics and problems, run visible examples, submit code to the full test suite, track progress, request hint levels, and receive explainable practice recommendations.

## What exists now

`app/main.py` defines the FastAPI application and its `GET /health` endpoint. The root `requirements.txt` lists the runtime dependencies.

The intended backend will use FastAPI and PostgreSQL. It will verify Google sign-in, serve course/problem data, send visible-example runs or full submissions to Judge0, return safe results, store learning progress, provide simple explainable recommendations, and request progressive hints from Gemini and one or more fine-tuned models. The planned frontend is Next.js with Monaco Editor. See [PLAN.md](PLAN.md) for the proposed design and phases.

## Local setup

Use Python 3.12 or newer. From the repository root in PowerShell, run:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

From macOS or Linux, run:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/health` for `{"status":"ok"}` or `http://127.0.0.1:8000/docs` for the interactive API docs.

## PostgreSQL and public catalog

Create a local PostgreSQL database and role. Copy `.env.example` to `.env` and set `DATABASE_URL` to `postgresql+psycopg://USER:PASSWORD@localhost:5432/DBNAME` with your local values. URL-encode special characters in the username or password. Apply migrations from the repository root with `python -m alembic upgrade head` using the virtual environment. In PowerShell, use `./.venv/Scripts/python.exe -m alembic upgrade head` if the environment is inactive. In macOS or Linux, use `.venv/bin/python -m alembic upgrade head`.

| Public endpoint | Response |
| --- | --- |
| `GET /api/v1/courses` | Published courses |
| `GET /api/v1/courses/{course_id}/problems` | Published problems in a published course, with topic and difficulty |
| `GET /api/v1/problems/{problem_id}` | Published problem statement, constraints, C and C++ starter code, and visible examples |

Both list routes accept `limit` (default 25, maximum 100) and `offset` (default 0, maximum 10,000). Draft courses and problems are private. The initial migration creates an empty catalog for reviewed course content. The starter-code language keys are `c` and `cpp`.

## Planned configuration

The following illustrates planned settings for future integrations:

```dotenv
APP_ENV=development
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
SESSION_SECRET=
JUDGE0_BASE_URL=
JUDGE0_API_KEY=
GEMINI_API_KEY=
TUTOR_MODEL=
FRONTEND_ORIGIN=http://localhost:3000
```

Use local-only secrets in `.env`. Store production secrets in the hosting provider's secret manager. Keep server secrets out of Next.js public environment variables and browser responses.

- **PostgreSQL:** configure a dedicated database and apply versioned migrations. Keep database credentials private and use encrypted connections in production.
- **Google OAuth:** configure an OAuth client for the actual development and production origins. The backend must verify identity tokens and issue its own secure session; do not trust a client-provided email.
- **Judge0:** choose a managed service or self-hosted deployment before integration. A managed service is the recommended starting point for a small beginner team, behind a backend adapter; confirm limits, privacy/retention, available languages, and production support before launch. Never expose Judge0 credentials to the browser.
- **Gemini:** choose the model/version, obtain API access, set spending/rate limits, and keep the key server-side. Its exact configuration is an open decision.
- **Fine-tuned model:** the target tutor combines Gemini with one or more fine-tuned models. Gemma or Qwen Coder are candidates; selection, training, evaluation, hosting, and callable endpoint are not confirmed. The planned dataset combines project-created material and approved external sources. Do not configure a fake endpoint or claim a model/data pipeline is integrated. Confirm rights, privacy, quality, evaluation, and deadline feasibility before using external data or relying on a fine-tuned model for release.
- **Hints and recommendations:** students explicitly request a hint level; a failed attempt may offer help but must not display a hint automatically. The MVP recommendation approach is simple topic/difficulty rules with a short explanation; smarter personalization is later work.

## Tests and checks

No tests or check commands currently exist in this repository. Once they are added, document the exact commands here and run the existing checks before release. Do not report test results until commands have actually been run.

## Common problems to plan for

Likely integration issues to check as the planned services are added include:

- OAuth origin/redirect mismatch or invalid client ID configuration.
- Browser cookie, CORS, or CSRF settings that differ between local and deployed origins.
- PostgreSQL connection settings, missing migrations, or insufficient database permissions.
- Judge0 language ID/version mismatch, quota exhaustion, slow jobs, or provider downtime.
- Model key, quota, timeout, or malformed response errors.
- Never solve these by printing secrets, returning hidden-test inputs, or running submitted code inside the API server.

## Implementation status

- **Implemented in source:** FastAPI starter, process health endpoint, PostgreSQL catalog schema and migration, and public course/problem APIs for C and C++.
- **Planned:** Google sign-in/session handling, Next.js/Monaco user flow, visible-example runs, full Judge0 submissions with hidden-test protection, saved attempts/solved status/hint counts/topic progress, explicit on-demand hint levels, and explainable rule-based recommendations.
- **Open decisions:** final provider/configuration for Judge0, C and C++ compiler versions, first course content, tutor model selection and serving, training data and evaluation, deployment/hosting, and student-data retention requirements.

