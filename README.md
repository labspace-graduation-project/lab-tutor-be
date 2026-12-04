# lab-tutor-be

Backend for a planned Data Structures and Algorithms programming-lab website. Students will browse course topics and problems, run visible examples, submit code to the full test suite, track progress, request hint levels, and receive explainable practice recommendations.

## What exists now

This repository currently contains only documentation (`README.md`, `PLAN.md`, and `AGENTS.md`). There is no backend application, frontend, database schema, migration, test suite, or working Google, Judge0, or AI integration here. The stack and steps below describe the **planned** system; they are not runnable setup instructions yet.

The intended backend will use FastAPI and PostgreSQL. It will verify Google sign-in, serve course/problem data, send visible-example runs or full submissions to Judge0, return safe results, store learning progress, provide simple explainable recommendations, and request progressive hints from Gemini and one or more fine-tuned models. The planned frontend is Next.js with Monaco Editor. See [PLAN.md](PLAN.md) for the proposed design and phases.

## Planned prerequisites

Once implementation begins, expect to install:

- Python (version to be selected when the backend is bootstrapped)
- PostgreSQL (local or a hosted database)
- Node.js for the separate Next.js frontend
- Google OAuth client credentials
- A Judge0 service account or self-hosted Judge0 deployment
- Gemini API access for the tutor
- A selected, evaluated, hosted, callable fine-tuned model (candidate families include Gemma and Qwen Coder; selection is open)
- Approved project-created and external training data if a model is fine-tuned; check data rights, privacy, quality, and evaluation split before use

Exact versions and commands must be added after the project files and tooling exist. Do not run setup commands from this plan as though they already exist.

## Planned local setup

The commands below are placeholders showing the expected sequence. There is no dependency manifest or application entry point yet, so these commands will not work until those files are created.

1. Clone the repository and create/activate a Python virtual environment.
2. Install dependencies from the dependency file that will be added (for example, `requirements.txt` or `pyproject.toml`).
3. Copy `.env.example` to `.env` and fill in local values. **No `.env.example` exists yet.** Never commit `.env` or real credentials.
4. Start PostgreSQL and create a local database/user with only the permissions the app needs.
5. Apply database migrations using the migration tool selected during implementation (planned; no migrations exist yet).
6. Start the FastAPI development server with the command documented when the app entry point is added (planned; no server command exists yet).
7. Start the separate Next.js frontend and configure its backend URL when that application is available.

## Planned configuration

The eventual `.env.example` should use blank placeholders only, for example:

```dotenv
APP_ENV=development
DATABASE_URL=
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
SESSION_SECRET=
JUDGE0_BASE_URL=
JUDGE0_API_KEY=
GEMINI_API_KEY=
TUTOR_MODEL=
FRONTEND_ORIGIN=http://localhost:3000
```

This is an illustrative list, not a file that exists or a final configuration contract. Use local-only secrets in `.env`; production secrets belong in the hosting provider's secret manager. Do not put server secrets in Next.js public environment variables or send them to browsers.

- **PostgreSQL:** configure a dedicated database and apply versioned migrations. Keep database credentials private and use encrypted connections in production.
- **Google OAuth:** configure an OAuth client for the actual development and production origins. The backend must verify identity tokens and issue its own secure session; do not trust a client-provided email.
- **Judge0:** choose a managed service or self-hosted deployment before integration. A managed service is the recommended starting point for a small beginner team, behind a backend adapter; confirm limits, privacy/retention, available languages, and production support before launch. Never expose Judge0 credentials to the browser.
- **Gemini:** choose the model/version, obtain API access, set spending/rate limits, and keep the key server-side. Its exact configuration is an open decision.
- **Fine-tuned model:** the target tutor combines Gemini with one or more fine-tuned models. Gemma or Qwen Coder are candidates; selection, training, evaluation, hosting, and callable endpoint are not confirmed. The planned dataset combines project-created material and approved external sources. Do not configure a fake endpoint or claim a model/data pipeline is integrated. Confirm rights, privacy, quality, evaluation, and deadline feasibility before using external data or relying on a fine-tuned model for release.
- **Hints and recommendations:** students explicitly request a hint level; a failed attempt may offer help but must not display a hint automatically. The MVP recommendation approach is simple topic/difficulty rules with a short explanation; smarter personalization is later work.

## Tests and checks

No tests or check commands currently exist in this repository. Once they are added, document the exact commands here and run the existing checks before release. Do not report test results until commands have actually been run.

## Common problems to plan for

There is no implementation yet to diagnose. When setup is added, document observed fixes here. Likely integration issues to check include:

- OAuth origin/redirect mismatch or invalid client ID configuration.
- Browser cookie, CORS, or CSRF settings that differ between local and deployed origins.
- PostgreSQL connection settings, missing migrations, or insufficient database permissions.
- Judge0 language ID/version mismatch, quota exhaustion, slow jobs, or provider downtime.
- Model key, quota, timeout, or malformed response errors.
- Never solve these by printing secrets, returning hidden-test inputs, or running submitted code inside the API server.

## Implementation status

- **Implemented:** project documentation only; no application features yet.
- **Planned:** FastAPI backend, PostgreSQL data and migrations, Google sign-in/session handling, Next.js/Monaco user flow, visible-example runs, full Judge0 submissions with hidden-test protection, saved attempts/solved status/hint counts/topic progress, explicit on-demand hint levels, and explainable rule-based recommendations.
- **Open decisions:** final provider/configuration for Judge0; Gemini version/access; fine-tuned model choice and serving; external training-data sources and permission; training/evaluation approach; deployment/hosting; supported courses/languages; student-data retention requirements.

