# Implementation Plan

## Status and scope

This repository currently contains only a project-name `README.md`. No backend, frontend, database schema, migrations, endpoints, tests, or integrations are implemented here. Everything described below is **planned**, not a claim that it already works.

The current target is a production-ready first release in about three months, built by two people. That is an ambitious schedule. Keep the first release narrow: one course or a small set of courses, reliable judging, protected hidden tests, Google sign-in, saved progress, and a safe hint flow. Agree on who owns each task and reserve time for integration and deployment.

### Current decisions

- Planned stack: Next.js with Monaco Editor, FastAPI, PostgreSQL, Judge0, Google OAuth, and Gemini plus a possible fine-tuned code model.
- Required first-release capabilities: core lab flow, sign-in and saved progress, and AI hints.
- Target schedule: about three months.
- No backend exists in this repository yet.

### Open decisions

- Which managed Judge0 provider and plan, or whether hosting constraints require self-hosting. Recommendation: begin with a managed service, keep it behind a small backend adapter, and confirm its privacy, retention, quotas, language versions, and service guarantees before production. Self-host only if the team can operate and secure the required worker infrastructure.
- Gemini model/version, API access, budget, and whether it will be available for release.
- Whether Gemma or Qwen Coder will be selected, fine-tuned, hosted, and callable by release. Do not make fine-tuning a critical-path dependency until data, compute, evaluation, and hosting are confirmed.
- Hosting provider, production domain, secrets management, and deployment arrangement.
- Course authoring method, supported languages and versions, and the first course/problem set.
- Whether student data or submissions have retention/deletion requirements imposed by the university.

## Responsibilities and main flows

### Frontend (planned)

Next.js owns the student interface: course and problem browsing, Monaco code editing, visible test display, submission status/results, sign-in screens, progress views, and the tutor conversation. It calls the backend over HTTPS. It must never receive hidden test input, expected output, Judge0 credentials, or model-provider API keys.

### Backend (planned)

FastAPI owns authentication verification and application sessions, authorization, input validation, problem and test access, submission records, calls to Judge0, result aggregation, progress persistence, rate limits, and the tutor prompt/context boundary. It is the only component that should call Judge0 or model providers with secret credentials.

### Suggested student flows

1. **Sign-in:** The frontend starts Google sign-in. The backend verifies the Google identity token, checks the account, then creates an application session in a secure, HTTP-only cookie. Endpoints that change data require authentication and authorization checks. Plan CSRF protection for cookie-authenticated requests.
2. **Choose and open a lab:** The frontend fetches published courses and problems. The problem response contains statement, constraints, starter code, language options, and visible examples only. Hidden tests stay server-side.
3. **Submit and judge:** The student submits source code, problem ID, and language. The backend checks access, size, supported language, and rate limits; stores a submission; builds execution input from server-held tests; sends jobs to Judge0 using server-side credentials; polls or receives a callback; validates the result; and saves the final status and per-visible-test results. The frontend polls the backend submission status endpoint. Never send hidden inputs or expected answers to the browser.
4. **Request a hint:** The frontend sends the problem ID, current code, and optionally the student's question. The backend checks authorization, size, and rate limits; loads only the allowed problem guidance and attempt context; calls Gemini or the selected model through a provider interface; and stores the hint if policy requires. Ask the model for one incremental hint, a concept or debugging question, and no complete solution or hidden-test details. Treat model output as untrusted; validate/filter it and provide a fallback when the provider fails. Do not include hidden tests, expected outputs, secrets, or another student's data in model context.
5. **Review saved progress:** The frontend requests the student's own attempts and completion status. The backend scopes every query by the authenticated user and returns only authorized records.

## Proposed backend structure

This is a suggested layout, not existing files. Adjust it after the repository is bootstrapped and conventions are established.

```text
backend/
  app/
    main.py                 # FastAPI app and router registration
    api/                    # HTTP routes and request/response schemas
    core/                   # configuration, sessions, auth, logging
    db/                     # database connection and shared base
    models/                 # database entities
    repositories/            # database queries
    services/               # submission, progress, and hint workflows
    integrations/
      judge0.py              # Judge0 adapter; credentials stay server-side
      tutor.py               # model provider adapter and hint policy
  migrations/                # versioned database schema changes
  tests/                     # automated checks, when added
```

Do not create or rely on this layout until it is agreed and implemented. Keep HTTP routes thin; put multi-step workflows in services and external provider calls behind adapters.

## Proposed data model

Use PostgreSQL. Suggested entities and relationships (the names are proposals):

- **User**: one Google subject identifier (unique), email, display name, timestamps, and account status. Avoid storing tokens that are not needed.
- **Course**: title, description, publication status, and ordering. A course has many problems.
- **Problem**: belongs to one course; title, statement, constraints, starter code, supported language/version, visibility/status, and hint guidance. A problem has visible and hidden test cases.
- **TestCase**: belongs to one problem; input, expected output or checker configuration, visibility flag, and ordering. Hidden test contents must only be read by trusted backend judging code.
- **Submission**: belongs to one user and one problem; language, source code (if retention is approved), status, timestamps, and aggregate outcome. A submission has per-test results. Decide and document code-retention and deletion policy.
- **TestResult**: belongs to one submission and test case; pass/fail/runtime/error details. Do not return hidden test input, expected output, or hidden case identity to students.
- **HintRequest**: belongs to one user and problem, optionally an attempt; bounded prompt/context metadata and safe response, provider/model, and timestamps. Define retention and access controls; avoid logging full source code unnecessarily.
- **Progress** (optional derived table): unique user/problem completion state and updated timestamp. It can instead be computed from submissions for a small MVP.

Use foreign keys, unique constraints where appropriate, indexes for user/problem/time lookups, and migrations for schema changes. Define cascade/deletion behavior deliberately, especially for student records.

## Proposed API surface

All paths are proposals, not implemented endpoints. Version the API (for example `/api/v1`) and document request/response schemas before frontend integration.

| Method and path | Purpose | Access |
| --- | --- | --- |
| `POST /api/v1/auth/google` | Verify Google identity and start application session | Public, rate-limited |
| `POST /api/v1/auth/logout` | End current session | Signed in |
| `GET /api/v1/me` | Current user profile | Signed in |
| `GET /api/v1/courses` | List published courses | Public or signed in, decide policy |
| `GET /api/v1/courses/{course_id}/problems` | List published problems without hidden data | Public or signed in, decide policy |
| `GET /api/v1/problems/{problem_id}` | Problem statement, starter code, visible examples | Public or signed in, decide policy |
| `POST /api/v1/submissions` | Create submission and queue judging | Signed in, rate-limited |
| `GET /api/v1/submissions/{submission_id}` | Read status and permitted results | Owner (or authorized staff) only |
| `GET /api/v1/me/submissions` | List own recent attempts | Signed in |
| `GET /api/v1/me/progress` | Read own completion/progress | Signed in |
| `POST /api/v1/problems/{problem_id}/hints` | Request one progressive hint | Signed in, rate-limited |

Add course/problem authoring and staff administration only if required for the first release; otherwise load reviewed content through a controlled seed/import process. Return consistent error codes and messages without leaking secrets or hidden test data.

## Judge0 execution design

1. Accept only an allowlisted language ID that maps to a known Judge0 language/version. Do not let a client select arbitrary Judge0 options, compiler flags, callbacks, or network access.
2. Enforce authentication, source size, request size, per-user and global rate limits, and an overall job/time budget before queuing work.
3. Save a submission with a queued status. A background worker (a separate process that performs jobs outside the request) should execute tests so slow judging does not hold an HTTP request open. For a small deployment, choose a simple worker/queue approach supported by the hosting plan and document its failure recovery.
4. The backend obtains visible and hidden tests from PostgreSQL. Send each test as a separate Judge0 job, or use a carefully reviewed harness if that is necessary. Keep expected outputs and test inputs out of browser responses and ordinary application logs.
5. Store a provider token/reference and submission state, then poll Judge0 or accept a signed/verified callback. Bound polling and retry time; handle duplicate callbacks idempotently (processing the same result twice must not corrupt state).
6. Normalize Judge0 statuses to a small internal set such as queued, running, accepted, wrong answer, compile error, runtime error, time limit, memory limit, and judging error. Save per-test results. Return details for visible tests; for hidden tests return only an aggregate count/status and safe error category.
7. Test execution is untrusted code. Rely on Judge0's isolation and quotas; do not execute student code in the API process. Confirm sandbox, network, filesystem, CPU/memory/time limits, data retention, and abuse handling for the chosen service before production.

## Authentication, security, and privacy

- Verify Google ID tokens server-side: signature, issuer, audience/client ID, expiry, and required claims. A frontend-supplied email alone is not proof of identity.
- Use secure, HTTP-only, appropriately SameSite cookies for sessions; rotate/expire sessions and provide logout. Use CSRF defenses where cookie authentication requires them. Keep OAuth client secrets and provider keys in deployment secrets, never source control or frontend bundles.
- Validate every ID, language, source field, prompt, and pagination value with explicit schemas and length limits. Use parameterized database queries/ORM protections.
- Apply authorization on every private record lookup. A user must not read or alter another user's submissions, hints, or progress.
- Keep hidden tests and grading configuration server-side. Strip hidden inputs, expected outputs, source code, credentials, and personal data from logs unless explicitly needed and protected.
- Set conservative per-user and global limits for submissions and hint requests, plus provider spend budgets, timeouts, concurrency limits, and abuse monitoring.
- Store only data needed for learning and operations. Define source-code, hint, and account retention/deletion rules with the university before release; encrypt traffic and use managed encrypted storage where available.
- Handle invalid input, unauthorized access, database outages, worker failures, Judge0 timeouts/quotas, malformed provider responses, and model outages with safe, consistent errors. Do not return stack traces, provider secrets, or hidden-test details.
- Add operational basics before production: HTTPS, secret rotation, backups and restore checks, migration discipline, health checks, structured logs without sensitive payloads, error monitoring, and a deployment rollback plan.

## Phases and milestones

The schedule below is a planning estimate for two people, not a guarantee. Start deployment and integration early. If a milestone slips, simplify breadth (number of courses/languages and admin tools) before weakening isolation, hidden-test protection, or data access controls.

| Phase | Target | Work and completion evidence | Dependencies and risks |
| --- | --- | --- | --- |
| 0. Confirm scope and bootstrap | Week 1 | Agree first course/language, hosting, data policy, endpoint contracts, and owners; create backend/frontend project skeletons and local environment instructions | Needed before implementation; broad or changing scope is the main schedule risk |
| 1. Core data and auth | Weeks 2–3 | PostgreSQL schema/migrations; course/problem read APIs; Google token verification and session flow; frontend sign-in and lab browsing | OAuth app and deployment origins; incorrect session/CORS/cookie setup can delay integration |
| 2. Judge submissions | Weeks 4–6 | Judge0 adapter; background job path; visible/hidden test storage; submission status/results; UI editor and submission feedback | Provider account/quotas and supported versions; async work/retries and hidden-test leakage are key risks |
| 3. Progress and tutor | Weeks 7–8 | User-scoped attempts/progress; Gemini hint adapter with progressive-hint policy, limits, and provider failure behavior; UI hint flow | Model access/cost and prompt quality; selected fine-tuned model is not assumed available |
| 4. Integration and hardening | Weeks 9–10 | End-to-end checks across sign-in, submission, results, hints, and progress; rate limits, authorization, logging, backups, error handling, accessibility and usability fixes | Requires a stable staging deployment; protect time for bugs and realistic student-code abuse cases |
| 5. Release readiness | Weeks 11–12 | Production configuration, secrets, HTTPS, migrations/backup restore, monitoring, support/runbook, final course content review and demo rehearsal | University privacy/security review and external provider reliability; do not call it production-ready until release checks pass |

### MVP versus later work

**Required first release (MVP):** a small agreed set of courses/problems; supported language(s); Google sign-in; code submission; visible and hidden judging through isolated Judge0; safe result display; saved user attempts/progress; one-step-at-a-time AI hints using a confirmed callable provider; production configuration, privacy controls, monitoring, and recovery basics.

**Stretch goals:** fine-tuned Gemma or Qwen Coder; multiple model routing; broad course catalog and instructor authoring UI; real-time Judge0 callbacks if polling is sufficient initially; advanced analytics, leaderboards, plagiarism detection, collaborative editing, and additional language/toolchain support. Promote any stretch item to MVP only after access, time, evaluation, and hosting are confirmed.

**Release gate:** a feature is not production-ready solely because its happy path works. Verify access control, hidden-test secrecy, execution isolation and limits, provider outages/timeouts, backup restoration, secret handling, and actual deployment configuration before inviting students.
