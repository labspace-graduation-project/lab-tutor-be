# Implementation Plan

## Status and scope

This repository currently contains project documentation only (`README.md`, `PLAN.md`, and `AGENTS.md`). No backend, frontend, database schema, migrations, endpoints, tests, or integrations are implemented here. Everything described below is **planned**, not a claim that it already works.

The current target is a production-ready first release in about three months, built by two people. That is an ambitious schedule. The product scope is a Data Structures and Algorithms practice site. Prioritize a small course/problem library, code editing, separate visible-example runs and full-suite submissions, useful result feedback, on-demand progressive hints, and basic progress. Include explainable adaptive recommendations using simple topic/difficulty rules first. Agree on owners and reserve time for integration and deployment.

### Current decisions

- Planned stack: Next.js with Monaco Editor, FastAPI, PostgreSQL, Judge0, Google OAuth, Gemini, and one or more fine-tuned models (model choices remain open).
- Required first-release capabilities: course/problem pages, code editing, visible-example runs, full-suite submissions and safe results, Google sign-in, on-demand hint levels, basic progress, and simple explainable recommendations.
- Planned tutor training data: a project-created dataset combined with approved data gathered from external sources. Dataset contents, rights, privacy, and preparation are open decisions.
- Target schedule: about three months.
- No backend exists in this repository yet.

### Open decisions

- Which managed Judge0 provider and plan, or whether hosting constraints require self-hosting. Recommendation: begin with a managed service, keep it behind a small backend adapter, and confirm its privacy, retention, quotas, language versions, and service guarantees before production. Self-host only if the team can operate and secure the required worker infrastructure.
- Gemini model/version, API access, budget, and whether it will be available for release.
- Which fine-tuned model(s) to use (Gemma or Qwen Coder are candidates), how they will be trained and evaluated, and where they will be hosted and called.
- Which external training-data sources may be used, their licenses/permissions, privacy constraints, quality, and how training/evaluation splits will avoid leakage.
- Hosting provider, production domain, secrets management, and deployment arrangement.
- Course authoring method, supported languages and versions, and the first course/problem set.
- Whether student data or submissions have retention/deletion requirements imposed by the university.

## Responsibilities and main flows

### Frontend (planned)

Next.js owns the student interface: course and problem browsing (including topics, difficulty, and completion status), Monaco code editing, visible examples, separate run and submit controls, result views, sign-in screens, progress and recommendations, and the tutor conversation with explicit hint-level requests. After a failed submission, the interface may offer help but must wait for the student to ask before showing a hint. It calls the backend over HTTPS. It must never receive hidden test input, expected output, Judge0 credentials, or model-provider API keys.

### Backend (planned)

FastAPI owns authentication verification and application sessions, authorization, input validation, problem and test access, example-run and full-submission records, calls to Judge0, result aggregation, progress and recommendation data, rate limits, and the tutor prompt/context boundary. It routes tutor requests to Gemini and the selected fine-tuned model(s) behind provider adapters. It is the only component that should call Judge0 or model providers with secret credentials.

### Suggested student flows

1. **Sign-in:** The frontend starts Google sign-in. The backend verifies the Google identity token, checks the account, then creates an application session in a secure, HTTP-only cookie. Endpoints that change data require authentication and authorization checks. Plan CSRF protection for cookie-authenticated requests.
2. **Choose and open a lab:** The frontend fetches published courses and problems. The problem response contains statement, constraints, starter code, language options, and visible examples only. Hidden tests stay server-side.
3. **Run visible examples:** The student chooses Run. The backend sends code only against the problem's visible examples, through the same isolated Judge0 path, and returns example output/status. It does not run or reveal hidden tests in this flow.
4. **Submit to the full suite:** The student chooses Submit. The backend checks access, size, supported language, and rate limits; stores a submission; builds execution input from server-held visible and hidden tests; sends jobs to Judge0 using server-side credentials; polls or receives a callback; validates the result; and saves the final status and permitted per-test results. The frontend polls the backend submission status endpoint. Never send hidden inputs or expected answers to the browser.
5. **Request a hint:** After a failed attempt, the UI may offer help without opening a hint automatically. The student explicitly asks for a selected hint level. The frontend sends the problem ID, level, current code, and optionally the student's question. The backend checks authorization, level, size, and rate limits; loads allowed problem guidance and safe attempt feedback; then calls Gemini and/or a selected fine-tuned model through provider interfaces. Return one incremental hint at the requested level, never a full solution by default. Treat model output as untrusted; validate/filter it and provide a fallback when providers fail. Do not include hidden tests, expected outputs, secrets, or another student's data in model context. Avoid sending proprietary full solutions to external services unless data policy explicitly allows it.
6. **Review progress and recommendations:** The student sees their attempts, solved problems, hint-request counts, and progress by topic. The backend scopes records to the signed-in user. Recommend a review topic, similar practice problem, or harder problem using simple topic/difficulty rules for the first version; include a short explanation based on the student's activity. Recommendations are guidance, not grades.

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
- **Topic**: course topic or skill category. A problem can be associated with one or more topics; the exact relation can be simplified for the first release.
- **Problem**: belongs to one course; title, statement, constraints, starter code, supported language/version, topic, difficulty, visibility/status, and hint guidance. A problem has visible and hidden test cases.
- **TestCase**: belongs to one problem; input, expected output or checker configuration, visibility flag, and ordering. Hidden test contents must only be read by trusted backend judging code.
- **Submission**: belongs to one user and one problem; distinguishes a visible-example run from a full-suite submission; stores language, source code (if retention is approved), status, timestamps, and aggregate outcome. A full submission has per-test results. Attempts and solved status can be derived for the MVP. Decide and document code-retention and deletion policy.
- **TestResult**: belongs to one submission and test case; pass/fail/runtime/error details. Do not return hidden test input, expected output, or hidden case identity to students.
- **HintRequest**: belongs to one user and problem, optionally an attempt; requested hint level, bounded prompt/context metadata and safe response, provider/model, and timestamps. Define retention and access controls; avoid logging full source code unnecessarily. Hint counts can be derived from these records.
- **Progress** (optional derived table): unique user/problem completion state and updated timestamp; topic progress can be aggregated from solved problems/submissions. It can instead be computed for a small MVP.
- **Recommendation** (optional derived result): generate from recent activity and topic/difficulty rules for the MVP; persist only if history or dismissal tracking is needed. Include a short human-readable reason.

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
| `POST /api/v1/runs` | Run code against visible examples only | Signed in, rate-limited |
| `GET /api/v1/submissions/{submission_id}` | Read status and permitted results | Owner (or authorized staff) only |
| `GET /api/v1/me/submissions` | List own recent attempts | Signed in |
| `GET /api/v1/me/progress` | Read own attempts, solved problems, hint counts, and topic progress | Signed in |
| `GET /api/v1/me/recommendations` | Get rule-based next-step suggestions with short explanations | Signed in |
| `POST /api/v1/problems/{problem_id}/hints` | Request one progressive hint at an explicit level | Signed in, rate-limited |

Add course/problem authoring and staff administration only if required for the first release; otherwise load reviewed content through a controlled seed/import process. Return consistent error codes and messages without leaking secrets or hidden test data.

## Judge0 execution design

1. Accept only an allowlisted language ID that maps to a known Judge0 language/version. Do not let a client select arbitrary Judge0 options, compiler flags, callbacks, or network access.
2. Enforce authentication, source size, request size, per-user and global rate limits, and an overall job/time budget before queuing work.
3. Save a submission with a queued status. A background worker (a separate process that performs jobs outside the request) should execute tests so slow judging does not hold an HTTP request open. For a small deployment, choose a simple worker/queue approach supported by the hosting plan and document its failure recovery.
4. For a visible-example run, obtain and execute only visible examples. For a full submission, obtain visible and hidden tests from PostgreSQL. Send each test as a separate Judge0 job, or use a carefully reviewed harness if that is necessary. Keep hidden inputs and expected outputs out of browser responses and ordinary application logs.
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
| 3. Progress and tutor | Weeks 7–8 | User-scoped attempts, solved state, hint counts, and topic progress; explicit hint levels and user-triggered help; Gemini adapter; curate/approve mixed project-created and external training data; evaluate a selected fine-tuned model and integrate it if it is ready; simple explainable topic/difficulty recommendations | Model/data access, licensing/privacy, compute/hosting, evaluation quality, and prompt quality; fine-tuning or production hosting may exceed the schedule |
| 4. Integration and hardening | Weeks 9–10 | End-to-end checks across sign-in, visible runs, full submissions, results, explicit hint levels, progress, and recommendations; rate limits, authorization, logging, backups, error handling, accessibility and usability fixes | Requires a stable staging deployment; protect time for bugs and realistic student-code abuse cases |
| 5. Release readiness | Weeks 11–12 | Production configuration, secrets, HTTPS, migrations/backup restore, monitoring, support/runbook, final course content review and demo rehearsal | University privacy/security review and external provider reliability; do not call it production-ready until release checks pass |

### MVP versus later work

**Required first release (MVP):** a small agreed set of Data Structures and Algorithms courses/problems with topic and difficulty metadata; supported language(s); Google sign-in; Monaco editing; Run against visible examples; Submit against visible and hidden tests through isolated Judge0; safe result display; saved attempts, solved state, hint counts, and topic progress; on-demand explicit hint levels (offer help after failure but never auto-show a hint); and explainable rule-based recommendations. The target tutor design uses Gemini and one or more fine-tuned models, but model selection and fine-tuning readiness are open; the release must not claim an unready model is integrated. Confirm which model components can safely be delivered before the release gate. Include production configuration, privacy controls, monitoring, and recovery basics.

**Stretch goals:** a second fine-tuned model or advanced model routing; sophisticated personalized recommendations beyond simple topic/difficulty rules; broad course catalog and instructor authoring UI; real-time Judge0 callbacks if polling is sufficient initially; advanced analytics, leaderboards, plagiarism detection, collaborative editing, and additional language/toolchain support. Training and deploying the first fine-tuned model is part of the planned tutor target, but becomes a stretch item if data rights, quality evaluation, compute, or serving capacity are not confirmed early enough for a safe release.

**Release gate:** a feature is not production-ready solely because its happy path works. Verify access control, hidden-test secrecy, execution isolation and limits, provider outages/timeouts, backup restoration, secret handling, and actual deployment configuration before inviting students.
