# lab-tutor-be

Backend for a planned Data Structures and Algorithms programming-lab website. Students will browse course topics and problems, run visible examples, submit code to the full test suite, track progress, request hint levels, and receive explainable practice recommendations.

## What exists now

`app/main.py` defines the FastAPI application and its `GET /health` endpoint. The root `requirements.txt` lists the runtime dependencies.

The backend contains PostgreSQL-backed course and problem browsing and a Google sign-in API. The remaining product features are described in [PLAN.md](PLAN.md).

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

## Local Google sign-in

1. Configure a Google OAuth **Web application** client with `http://localhost:5173` as an authorized JavaScript origin. Use that client ID in the frontend and set `GOOGLE_CLIENT_ID` to the same value in the backend `.env`. Apply the latest Alembic migration. [Google Identity Services setup](https://developers.google.com/identity/gsi/web/guides/get-google-api-clientid)
2. Set `FRONTEND_ORIGIN=http://localhost:5173` and `SESSION_COOKIE_SECURE=false` in the backend `.env` for local HTTP. Use `http://localhost:8000` as the browser's API base URL so both hosts are `localhost`. For deployment, use HTTPS, keep secure cookies enabled, and configure the exact frontend origin. The session cookie uses `SameSite=Lax`, so deploy the browser app and API on the same site.
3. In the Google Identity Services JavaScript callback, send the returned `credential` to the backend as JSON. Set `credentials: "include"` on sign-in, profile, and logout requests. The browser manages the HTTP-only session cookie. [Google JavaScript callback reference](https://developers.google.com/identity/gsi/web/reference/js-reference#CredentialResponse)

| Endpoint | Request and result |
| --- | --- |
| `POST /api/v1/auth/google` | Send `{"credential":"<Google ID token>"}`. Returns `id`, `email`, and `display_name`, and creates a 12-hour session. |
| `GET /api/v1/me` | Returns the signed-in profile or `401` when the session is missing, expired, or revoked. |
| `POST /api/v1/auth/logout` | Revokes the current session, clears the cookie, and returns `204`. |

Both auth POSTs require the configured browser origin. Sign-in limits requests to 15 attempts per client and 120 total each minute per backend process. Before a multi-process deployment, apply a shared rate limit at the ingress. An expired session can't authenticate. Signing in again clears that account's expired session records.

## Planned configuration

The following illustrates planned settings for future integrations:

```dotenv
APP_ENV=development
JUDGE0_BASE_URL=
JUDGE0_API_KEY=
GEMINI_API_KEY=
TUTOR_MODEL=
```

Use local-only secrets in `.env`. Store production secrets in the hosting provider's secret manager. Keep server secrets out of Next.js public environment variables and browser responses.

- **PostgreSQL:** configure a dedicated database and apply versioned migrations. Keep database credentials private and use encrypted connections in production.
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

- **Implemented in source:** FastAPI starter, process health endpoint, PostgreSQL catalog and auth migrations, public course/problem APIs for C and C++, and Google ID token verification with browser sessions.
- **Pending integration:** Google sign-in from the frontend and live verification with Google and PostgreSQL.
- **Planned:** Monaco user flow, visible-example runs, full Judge0 submissions with hidden-test protection, saved attempts/solved status/hint counts/topic progress, explicit on-demand hint levels, and explainable rule-based recommendations.
- **Open decisions:** final provider/configuration for Judge0, C and C++ compiler versions, first course content, tutor model selection and serving, training data and evaluation, deployment/hosting, and student-data retention requirements.

