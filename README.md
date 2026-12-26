# lab-tutor-be

For the free single-instance staging service, follow [Render and Neon setup](docs/031-render-neon-staging.md). The optional EMBEDDED_WORKER mode is off for local development.

Backend for the current Data Structures and Algorithms tutoring-lab MVP. The product is a tutoring platform, not a school administration or class-management system. Students should be able to choose subjects and learn through paths, lessons, practice activities, and projects, with an AI tutor that guides understanding and feedback without giving away answers immediately.

The long-term direction includes multiple subjects, shared learning and progress capabilities, skill levels, milestone badges, and explainable recommendations. Activities and evaluation must fit the subject: DSA code can be checked against visible and hidden tests; a Flutter app challenge may need UI or behavior checks and possibly screen comparisons; other subjects may use projects, quizzes, or rubrics. These are product goals, not claims about implemented support. The current MVP and evaluator remain focused on DSA and C/C++; cross-subject activity support, Flutter evaluation, skill mastery levels, and badges are future work.

Correctness should be decided by suitable tests or rubrics for the activity, not by an AI model alone. Keep submitted source and hidden tests private, route untrusted code only through an isolated judging service, and keep credentials and model secrets server-side.

## Version 2

V1.0.0 is the released demo. The [February V2 agreement](docs/043-february-v2-agreement.md) and [delivery plan](PLAN.md#v2-plan) define a Thai Range Sum practice path in C and C++, plus a separate C++ study. Prepared hints are available in both languages. C++ code help requires the release go decision. Gemini concept chat, guided practice, product delayed review and test-out are outside required February scope. The setup and runtime details below describe V1 and the optional practice activity backend.

## Product scope and implementation status

- **Long-term vision:** a multi-subject tutoring platform with subject catalogs and learning paths, lessons, activities and projects, subject-appropriate evaluators, tutor conversations and progressive hints, progress, skill levels, milestone badges, and explainable next-practice recommendations.
- **Current MVP:** DSA programming labs with C/C++ submissions, visible-example runs, full-suite evaluation through Judge0, student-triggered progressive hints, and basic progress and recommendations. The selected production judging service and model strategy still require review.
- **Implemented and verified in this backend:** see [Implementation status](#implementation-status) and the API sections below for source-backed catalog, authentication, judging, hint, progress, and recommendation behavior. Some live checks use synthetic development content and do not establish production readiness.
- **Planned or undecided:** generic multi-subject activity support, Flutter evaluation, mastery-based skill levels, badges, reviewed release content, production provider choices and reviews, tutor model selection/serving, training-data review, hosting, and student-data retention.

## What exists now

`app/main.py` defines the FastAPI application and its `GET /health` endpoint. The root `requirements.txt` lists the runtime dependencies.

The backend contains PostgreSQL-backed course and problem browsing, Google sign-in, and a C/C++ judging queue and worker. The phase checklist is in [PLAN.md](PLAN.md).

## Task tracking for contributors

Every project task starts with a review of [PLAN.md](PLAN.md) and Linear. Reuse the matching issue or create one after checking for duplicates, then set it to **In Progress** and record the status in the plan before implementation. The [Definition of Done](AGENTS.md#definition-of-done) requires relevant tests, code review, and synchronized results in both records. Keep the task open until all acceptance criteria are verified.

Review each completed task against its acceptance criteria before moving on. Use the [engineering principles](AGENTS.md#engineering-principles) to simplify the change, rerun relevant checks after refactoring, and record the results in the plan and Linear.

See [prepared hint authoring](docs/prepared-hints.md) for the three levels and no-answer rules.

The URMF team can plan an offline development workload with `python -m scripts.plan_urmf_rehearsal <manifest.json>`. See the [rehearsal manifest](docs/urmf-rehearsal.md).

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

The [platform catalog database migration](docs/017-platform-schema-v2-migration.md) creates the new PostgreSQL tables and snapshots the existing DSA data. The [public catalog endpoints](docs/019-platform-v2-public-catalog.md) read v2 paths, skills, units, and public revisions with the existing API response format. Judging, level hints, and progress still use the legacy DSA tables. During this transition, the catalog only serves published, migrated first revisions that the current Judge0 worker can grade.

For Docker Compose, copy `.env.example` to `.env` if needed and set `LAB_TUTOR_POSTGRES_PASSWORD` to a local password. Set `DATABASE_URL` to `postgresql+psycopg://lab_tutor:PASSWORD@127.0.0.1:5433/lab_tutor` using that same password. URL-encode special characters in the URL only. Run `docker compose up -d --wait db` from the repository root. The Compose service binds to loopback on port `5433` and keeps its data in a named volume. The image uses the password to initialize a new volume.

If you already have a PostgreSQL database and role, set `DATABASE_URL` to `postgresql+psycopg://USER:PASSWORD@localhost:5432/DBNAME` with your local values and use that instance.

Apply migrations from the repository root with `python -m alembic upgrade head` using the virtual environment. If the environment is inactive, use `./.venv/Scripts/python.exe -m alembic upgrade head` in PowerShell or `.venv/bin/python -m alembic upgrade head` on macOS or Linux.

| Public endpoint | Response |
| --- | --- |
| `GET /api/v1/courses` | Published courses |
| `GET /api/v1/courses/{course_id}/problems` | Published problems in a published course, with topic and difficulty |
| `GET /api/v1/problems/{problem_id}` | Published problem statement, constraints, C and C++ starter code, and visible examples |

Both list routes accept `limit` (default 25, maximum 100) and `offset` (default 0, maximum 10,000). Draft courses and problems are private. The initial migration creates an empty catalog for reviewed course content. The starter-code language keys are `c` and `cpp`.

To load the [first five Thai-language Arrays problems](docs/006-first-five-array-problems.md), activate the virtual environment and run `python -m app.seed_first_lab` after applying migrations. The command uses a direct local database connection. It publishes the Data Structures and Algorithms course and all five problems in the agreed order. Each problem includes C and C++ starters, two visible examples, four development cases including the large case, and three authored hints. Rerun the command on an existing local database to add missing problems and preserve the original IDs and content. The starter format is a full program that reads standard input and writes the required answers to standard output. Review the wording, cases, and starter code before using this content for release. The public catalog reads the platform v2 tables, which the seed command fills. If you add problems to the legacy tables by hand, run `SELECT platform_import_missing_dsa_catalog();` afterward or they will not appear in the public catalog. See [the first-release decisions](docs/023-first-release-decisions.md).

## Private Range Sum import

Apply migration 0015 and seed the existing Arrays lab. With an approved private Judge0 configured, run `python -m app.practice_content <directory>`. Keep the directory outside both repositories. The loader reads `range-sum.json` (the Pack schema in app/practice_content.py) and C and C++ programs named `reference`, `right_end_excluded-1`, `right_end_excluded-2`, `left_end_excluded-1` and `left_end_excluded-2`, each with .c and .cpp extensions. The labels are ordered right then left. The loader reuses the seeded three authored hints. It checks the reference against the full suite and verifies every wrong program against the marked cases before committing. Repeating an identical pack preserves activity IDs. A changed pack requires separate review. The private study tasks await approval.

## Optional practice activities

Set `PRACTICE_LOOP=true` after applying the migrations and loading reviewed practice content. The flag defaults to false and is exposed as `practice` in tutor capabilities. A published lab can be discovered through `GET /api/v1/courses/{course_id}/skills`. Signed-in students can read checks and lessons and submit answers through the [V2 activity contract](docs/v2-api.md#skill-check). The API stores the first check answer per item and safely replays an identical request. While enabled, hints require a language and level and use only authored text. Full submissions classify marked cases and expose only safe detected labels and lesson availability. Runs never execute marked cases.

Migration 0014 adds request receipts for replay and per-activity rate limiting. It loads no content. The regular practice activities use the existing public lab publication rule.

## Synthetic study rehearsal

Apply through 0017 for request receipts. Existing grant and withdrawal keys are imported. Older duplicate keys that were never recorded cannot be recovered.

Apply migration 0016. On an isolated development database, enable `PRACTICE_LOOP=true` and configure `STUDY_REHEARSAL='{"terms":"demo","privacy":"demo","research":"demo","minutes":15}'` for synthetic fixtures only. The duration and notice versions are examples. Leave the setting unset by default. Run `python -m pytest tests/test_study.py` for a self-contained rehearsal using test assignments and test settings.

The [study API](docs/v2-api.md#pilot-consent) supports versioned consent, withdrawal and session timing. Private task delivery, grading and provider dispatch are pending. Real participant access remains closed.

## Database schema and record timestamps

The baseline includes [0013 practice storage](docs/041-practice-storage.md). It requires PostgreSQL 15 or newer for NULLS NOT DISTINCT. The migration creates empty tables without enabling V2 routes or importing student activity. Disabling practice must preserve these records. Downgrading to 0012 drops the practice tables and their data.

The [proposed database schema and DBML](docs/001-database-schema.md) describe the target design. Alembic revision `0005_record_timestamps` gives current application tables a timezone-aware `created_at` and adds `updated_at` to courses, topics, problems, visible examples, hidden tests, users, and judging attempts. PostgreSQL refreshes `updated_at` when those rows are updated and preserves their original `created_at`. Existing rows without a recorded creation time use the migration time. The revision also enforces allowed judging statuses and the bounds on hidden-test totals and passes.

Tutoring messages and hint requests retain their creation times as activity records. A tutoring session's latest activity can be read from its messages. The timestamps identify when a row was created or last changed. An edit history with previous values or the person who made a change would require an audit log.

## Local Google sign-in

1. Configure a Google OAuth **Web application** client with `http://localhost:3000` as an authorized JavaScript origin. Use that client ID in the frontend and set `GOOGLE_CLIENT_ID` to the same value in the backend `.env`. Apply the latest Alembic migration. [Google Identity Services setup](https://developers.google.com/identity/gsi/web/guides/get-google-api-clientid)
2. Set `FRONTEND_ORIGIN=http://localhost:3000` and `SESSION_COOKIE_SECURE=false` in the backend `.env` for local HTTP. Use `http://localhost:8000` as the browser's API base URL so both hosts are `localhost`. For deployment, use HTTPS, keep secure cookies enabled, and configure the exact frontend origin. The session cookie uses `SameSite=Lax`, so deploy the browser app and API on the same site.
3. In the Google Identity Services JavaScript callback, send the returned `credential` to the backend as JSON. Set `credentials: "include"` on sign-in, profile, and logout requests. The browser manages the HTTP-only session cookie. [Google JavaScript callback reference](https://developers.google.com/identity/gsi/web/reference/js-reference#CredentialResponse)

| Endpoint | Request and result |
| --- | --- |
| `POST /api/v1/auth/google` | Send `{"credential":"<Google ID token>"}`. Returns `id`, `email`, `display_name`, `username`, and `google_linked` (boolean), and creates a 12-hour session. |
| `GET /api/v1/me` | Returns the signed-in profile or `401` when the session is missing, expired, or revoked. |
| `POST /api/v1/auth/logout` | Revokes the current session, clears the cookie, and returns `204`. |

Auth POSTs require the configured browser origin. Sign-in, registration, and account setup share a limit of 15 requests per client address and 120 total per fixed 60-second window across API processes using the same database. Rejected requests receive `429` with `Retry-After`. Configure trusted proxy addresses when deploying behind an ingress so the API can identify the client address correctly. Behind the frontend's same-origin route, set `PROXY_SECRET` to the same random value in both services; the API then counts each student separately ([why](docs/034-proxy-client-address.md)). An expired session can't authenticate. Signing in again clears that account's expired session records.

## Username and password sign-in

Apply migration `0007_password_accounts`. For recovery email delivery, configure `SMTP_HOST` and `SMTP_FROM` in the backend environment. The defaults are implicit TLS on port `465`. For a provider that requires STARTTLS, set `SMTP_SECURITY=starttls` and the provider's port. Set `SMTP_USERNAME` and `SMTP_PASSWORD` if the provider requires authentication. Keep SMTP credentials on the backend. Existing Google sign-in and password login work without SMTP. Registration and Google password setup need SMTP to deliver the recovery code.

Usernames are case-insensitive and accept 3–32 ASCII letters, digits, or underscores. Passwords accept 15–128 characters and preserve spaces and case. The backend stores Argon2id password hashes and hashes of recovery codes. A code expires after 15 minutes and can be used once. Allow 90 seconds before requesting another code for the same address. [OWASP authentication guidance](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) · [OWASP password storage guidance](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)

| Route | Request and result |
| --- | --- |
| `POST /api/v1/auth/register/email` | Send `email` to receive a registration code. Returns `202`. |
| `POST /api/v1/auth/register` | Send `username`, `password`, and the emailed code as `email_token`. Returns `201` with the profile and starts a browser session. |
| `POST /api/v1/auth/login` | Takes `username` and `password`, verifies the credentials, and starts a browser session. Invalid credentials get a generic `401` response. |
| `POST /api/v1/auth/password/setup/email` | While signed into a Google account, send `email` to receive a code tied to that Lab Tutor user. Returns `202`. |
| `POST /api/v1/auth/password/setup` | While signed in, send `username`, `password`, the emailed code as `email_token`, and a new Google ID token as `credential`. The Google subject must match the signed-in account and the token must be issued within the previous five minutes. Returns the updated profile and rotates the current session. |

### Link Google

`POST /api/v1/auth/google/link` takes a Google ID token as `credential` while signed in to a password account that has no Google account yet. The token must be issued within the previous five minutes. It returns the profile and keeps the user's ID, session, submissions, and progress. Later Google sign-ins reach the same account. It returns `409` if the account already has a Google account or that Google account belongs to another user, and `401` for an invalid or stale token.

### Forgot password

| Route | Request and result |
| --- | --- |
| `POST /api/v1/auth/password/forgot` | Send `username`. Always returns `202` with the same empty response, whether or not the account exists or has a verified recovery email. Needs the same SMTP settings. |
| `POST /api/v1/auth/password/reset` | Send `token` from the emailed link and a new `password`. Returns `204`, or `422` for an unknown, used, expired, or no-longer-valid link. |

The email links to `FRONTEND_ORIGIN/reset-password?token=<token>`, so the frontend needs a page at that path that posts the token. Links expire after 15 minutes, work once, and are sent at most once per 90 seconds per account. The backend stores only a hash of the token and sends the email after responding. A reset fails if the account's verified email changed after the link was issued. A successful reset consumes all of the account's outstanding links and revokes all of its browser sessions; it does not sign the user in.

Use `credentials: "include"` and JSON on these requests. Registration, login, and Google setup share the existing HTTP-only cookie, profile endpoint, and logout route. The profile schema allows nullable `email` and `username`. Adding password sign-in preserves the Google user's ID, submissions, and progress. Future Google sign-ins preserve the verified recovery address. The Google subject identifies the account independently of the email address. An unavailable username or an account with password sign-in already enabled returns `409`. An invalid or expired recovery code returns `422`.

## Local C and C++ judging

1. Set `JUDGE0_BASE_URL` to the approved Judge0 HTTPS endpoint and configure `JUDGE0_C_LANGUAGE_ID` and `JUDGE0_CPP_LANGUAGE_ID` using that instance's active language list. Set `JUDGE0_API_KEY` if the endpoint requires a key. Use `JUDGE0_AUTH_MODE=judge0` for `X-Auth-Token` or `JUDGE0_AUTH_MODE=rapidapi` for the RapidAPI key and host headers. [Judge0 API documentation](https://ce.judge0.com/)
2. Apply the latest Alembic migration. Load reviewed cases into `visible_examples` and `hidden_tests` using a trusted PostgreSQL connection. Use at least one visible example per runnable problem and at least one hidden case per submittable problem. Each attempt evaluates up to 20 cases total. Input and expected output are each limited to 64 KiB per case.
3. Keep the API running and start a separate worker from the repository root. In PowerShell run `./.venv/Scripts/python.exe -m app.worker`. On macOS or Linux run `.venv/bin/python -m app.worker`.

The [Render staging demo](docs/033-judge0-staging.md) restricts judging to synthetic test accounts and [listed team accounts](docs/035-team-judge-access.md). With `JUDGE0_DEMO_ONLY=true`, other accounts receive HTTP 403 for both Run and Submit. The embedded worker also enforces this restriction on public CE even if the flag is unset.

For a development smoke check with synthetic code and fixtures, the public Judge0 CE endpoint at `https://ce.judge0.com` accepted `JUDGE0_AUTH_MODE=judge0`, `JUDGE0_C_LANGUAGE_ID=103`, and `JUDGE0_CPP_LANGUAGE_ID=105` without a key. Set those values and `JUDGE0_BASE_URL` for both the API and the worker in the dedicated test environment. Verify the active language list before reusing these IDs. Use the approved provider for student code. [Judge0 CE active languages](https://ce.judge0.com/languages)

| Endpoint | Request and result |
| --- | --- |
| `POST /api/v1/runs` | Queue a visible-example run. |
| `POST /api/v1/submissions` | Queue a full submission against visible and hidden cases. |
| `GET /api/v1/submissions/{attempt_id}` | Read the result of either operation. Only the owner can read it. |

Both POSTs accept JSON with `problem_id`, `language` (`c` or `cpp`), and `source_code` (up to 32 KiB in UTF-8). Use `credentials: "include"` for all three endpoints. A successful POST returns `202`, the attempt `id`, and a `Location` header for polling. Poll every couple of seconds while `status` is `queued` or `running`. Render visible `stdout` as text. Example results expose up to 4 KiB of stdout per case. Full submissions also return `hidden_summary` with passed and total counts after judging completes. The worker sends source and test input to Judge0 and compares output with expected answers in the backend. It normalizes CRLF line endings and ignores trailing whitespace at the end of output.

The queue accepts up to six attempts per user and 30 overall in the previous minute, with at most three active attempts per user and 40 overall. Queued work expires after ten minutes. The worker clears source from the queue when it claims an attempt or cleans up an expired entry. It runs provider work sequentially and expires interrupted attempts to `judging_error` without automatically repeating provider requests. Before release, review provider isolation, quotas, and source and test-data retention, including backups.

Chrome exercised the real frontend, FastAPI, PostgreSQL, worker, and public Judge0 with a disposable test course. The frontend displayed queued, running, accepted, compile error, wrong answer, and expired results. See the [browser judging verification](docs/015-judge0-browser-lifecycle-verified.md) for the observed payloads and expiry procedure.

## On-demand tutor hints

Apply the latest Alembic migration. After a student chooses a level, send `POST /api/v1/problems/{problem_id}/hints` with `credentials: "include"`. Levels 1–3 each return one hint and must be requested in order; skipping a level returns `409`. `GET /api/v1/problems/{problem_id}/hints` returns the signed-in student's saved hint for each level, for use after a reload or on another device ([decision](docs/027-hint-order-history-fallback.md)). Keep the hint request behind a student action, including after a failed submission.

Use a trusted database connection to load reviewed hints into `problem_hints`, keyed by problem and level. The standard flow accepts `{"level":1}` or `{"level":1,"language":"c"}` and returns `problem_id`, `level`, `hint`, and `source` (`authored` or `fallback`). Successful hints are limited to 8 per student and 120 overall per minute across API processes.

### Local Qwen C++ pilot

Run the [Qwen service](docs/011-qwen-tutor-evaluation-service.md) on `127.0.0.1:8001`, apply `0008_qwen_hint_pilot`, and start FastAPI with `QWEN_CPP_PILOT=true` and a local HTTP frontend origin. The pilot defaults to off. The frontend checks `GET /api/v1/tutor/capabilities` for `qwen_cpp_pilot`. An enabled backend requires the editor language on every hint request.

For C++, send `{"level":1,"language":"cpp","source_code":"<current editor code>","attempt_id":"<optional matching UUID>"}`. The pilot accepts up to 3,800 code characters. If the same signed-in user has a completed attempt for the same problem and exact code, the backend supplies visible verdicts and bounded wrong-answer stdout excerpts. The worker clears matching digests after 30 minutes. Compiler feedback sent to the model is the `compile_error` verdict only. Students also see a cleaned `compile_output` message on the attempt ([decision](docs/026-compiler-messages.md)). The model request contains the published problem statement, editor code, selected level, and that visible feedback.

Successful pilot responses return `source: "qwen"` and `quota_remaining`. The 10 code hints per student per problem are shared across the three levels. Send an optional client-generated UUID as `request_id` on pilot code hints. The backend saves every AI reply with its quota slot (making a key when none is sent), so a retry with the same `request_id` (for example after a lost response) returns the saved reply and `quota_remaining` without calling the model or using another slot. Reusing a key for a different problem or level returns `409`, and keys are scoped to the signed-in user. Generate a new key for each new hint. Saved replies are model output only (at most 600 characters), never source code; they are kept under the [retention agreement](docs/018-first-release-agreements.md). See [the decision record](docs/020-idempotent-hint-replies.md). To check hint quality, start the Qwen service and run `python -m scripts.eval_qwen_hints`; see the [evaluation notes](docs/022-qwen-hint-evaluation-harness.md). Automated checks do not replace human review. A model outage or a reply that fails validation returns the authored or fallback hint instead and consumes no quota; a retry with the same `request_id` returns that same hint. C requests continue to use authored hints and the generic fallback. [Pilot agreement](docs/013-local-qwen-cpp-pilot.md)

## Student progress and recommendations

Send `credentials: "include"` on these requests. Each route uses the signed-in student's session.

| Endpoint | Response |
| --- | --- |
| `GET /api/v1/me/submissions` | Paginated run and submission summaries, newest first. Accepts `limit` and `offset` with the same bounds as catalog lists. |
| `GET /api/v1/me/progress` | Published problem count, full submission count, solved problem IDs, hint count, and the same counts by topic. |
| `GET /api/v1/me/recommendations` | Up to three unsolved published problems with a short reason for each suggestion. |

Progress and recommendations accept an optional `course_id` filter. An accepted full submission solves a problem. A visible run appears in history and does not count toward solving. Recommendations prioritize related practice after an unsuccessful full submission, build on solved topics, and use easier unsolved problems when there is little history.

## Tutor chat

Set TUTOR_CHAT=true, GEMINI_API_KEY and optionally GEMINI_MODEL (default gemini-3.5-flash-lite) on the API. Keep QWEN_CPP_PILOT=false for authored hints. Chat defaults off. Complete the [evaluation and consent checks](docs/029-tutor-chat-evaluation.md) before enabling student traffic. Known issue: redaction also replaces long numbers in problem examples and code, and can match a short display name inside words; see [PLAN.md](PLAN.md).

GET /api/v1/tutor/capabilities reports chat availability. Both methods on /api/v1/problems/{id}/chat require a session. GET returns messages (role, content, created_at and request_id) for the current published revision plus quota_remaining. POST requires the configured Origin and JSON with message (1–1000 characters), language (c or cpp), request_id (fresh UUID), optional source_code (up to 6000 characters) and optional attempt_id (UUID). It returns reply and quota_remaining. Render as plain text.

Every saved AI reply, including conceptual guidance and pilot hints, counts toward ten per student and problem. Authored hints are free. Retry a 503 with the same message and UUID. A failed question remains in history without consuming a slot. Replaying a completed request returns its saved reply. Changing the message under that key gives 409. Calls including failures are limited to eight per student and 120 globally per minute. Rate and quota limits give 429.

Gemini receives public problem data, up to five answered pairs, the new question, optional editor code and matching visible feedback. Chat stores messages and request IDs in the platform tables. Never put personal data in questions or code. The adapter requests store=false. Treat submitted text as potentially subject to provider review.

## Planned submission history and audit events

Any signed-in student can attempt a published problem. Full submissions will retain the exact source sent for judging so their owner can reopen it from history. Visible-only runs will keep source only as needed for judging. This is not built: the worker clears the source when it claims an attempt, so history cannot reopen code. The retention period for saved submissions and tutor conversations is open.

Record user actions and automated domain changes such as judge status transitions in `audit_events`. Each event stores the actor type, actor when available, target, action, affected field names, and time. Keep credentials, secrets, student source code, and private test values out of audit events.

Linking a Google account to a password account is implemented; see [Link Google](#link-google). Forgot password is implemented; see [Forgot password](#forgot-password).

## Planned configuration

The following illustrates planned settings for future integrations:

```dotenv
APP_ENV=development
TUTOR_MODEL=
```

Use local-only secrets in `.env`. Store production secrets in the hosting provider's secret manager. Keep server secrets out of Next.js public environment variables and browser responses.

- **PostgreSQL:** configure a dedicated database and apply versioned migrations. Keep database credentials private and use encrypted connections in production.
- **Gemini** requires a server-side key and project quota review before rollout.
- **Fine-tuned model:** Qwen3-4B has a local V1 C++ pilot. February AI code help is C++ only, uses the model selected by the study, and requires a go decision. See [decision 043](docs/043-february-v2-agreement.md) and the [evaluation plan](docs/evaluation-plan.md). Model-host verification and approval remain pending.
- **Hints and recommendations:** students explicitly request a hint level; a failed attempt may offer help but must not display a hint automatically. The MVP recommendation approach is simple topic/difficulty rules with a short explanation; smarter personalization is later work.

## Offline C++ training metadata review

Run `python -m scripts.check_training_manifest <private-registry.json>` outside the training pipeline. Keep the registry outside the repository. The JSON object contains three fields.

- `splits` uses the [rehearsal manifest](docs/urmf-rehearsal.md). Include all reserved problem IDs for a final review. An omitted held-out set leaves that overlap unchecked.
- `pilot_problem_ids` lists the two distinct private task IDs.
- `records` contains metadata only. Each item needs a unique `id`, a training `problem_id`, `language` set to `cpp`, `origin` set to `project` or `licensed`, `source_ref`, `rights_ref`, `privacy_review` and `quality_review` set to `approved`, `student_data` set to false and a unique lowercase SHA-256 hex `content_digest`.

The checker compares declarations and exact digests. Reviewers still need to verify permissions, privacy, execution quality and near duplicates.

## Tests and checks

The [defense rehearsal](docs/defense-rehearsal.md) lists the demo steps and a local backup that needs no judge or model.

A small pytest suite covers the publication rule and the code-hint contract. It needs PostgreSQL: it starts a throwaway `postgres:18` container through Docker, or uses `TEST_DATABASE_URL` if set (point it at a disposable database; the suite truncates its tables).

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

The suite also covers judging verdict logic (with a fake Judge0) and the recommendation rules. API tests exercise judging routes (authentication and origin checks, attempt ownership, queue limits, visible-only Run versus hidden-case Submit, and hidden data never appearing in responses), Google and password sign-in, sessions, recovery codes, password setup, password reset and sign-in rate limits (with Google and SMTP faked), and the history, progress and recommendation routes. Catalog tests cover the public v2 catalog routes and hidden-data privacy, and tutor tests cover hint quotas and reply reuse. The default run fakes Judge0 and Qwen. To check the real judge, run `LIVE_JUDGE0=1 python -m pytest tests/test_live_judge0.py`. It sends only synthetic code to `https://ce.judge0.com` (language IDs 103 and 105) by default; override with `LIVE_JUDGE0_URL`, `LIVE_JUDGE0_C_ID`, and `LIVE_JUDGE0_CPP_ID`. It covers accepted C and C++, wrong answer, compile error, runtime errors, a time limit, an unreachable provider, and a full submission through the queue and worker. Never point it at student data.

GitHub Actions runs the same suite on pull requests and on `develop` (`.github/workflows/tests.yml`, with a PostgreSQL service). No linter is configured. Do not report test results until the commands have actually been run.

## Common problems to plan for

Likely integration issues to check as the planned services are added include:

- OAuth origin/redirect mismatch or invalid client ID configuration.
- Browser cookie, CORS, or CSRF settings that differ between local and deployed origins.
- PostgreSQL connection settings, missing migrations, or insufficient database permissions.
- Judge0 language ID/version mismatch, quota exhaustion, slow jobs, or provider downtime.
- Model key, quota, timeout, or malformed response errors.
- Never solve these by printing secrets, returning hidden-test inputs, or running submitted code inside the API server.

## Implementation status

- **Implemented in source:** FastAPI starter, catalog and auth, judging migrations, Judge0 adapter and queue worker, and owner-scoped run and submission results.
- **Pending integration:** reviewed course content and verification with Google sign-in and the Judge0 instance selected for student traffic.
- **Implemented in source for Phase 3:** attempt history, solved status, hint counts, topic progress, rule-based recommendations, and explicit hint levels with authored guidance and a general fallback. Gemini tutor chat is implemented and off by default.
- **Pending for Phase 3:** reviewed problem hints, live verification, fine-tuned model selection and integration, and training data review.
- **Open decisions:** final provider/configuration for Judge0, C and C++ compiler versions, first course content, tutor model selection and serving, training data and evaluation, deployment/hosting, and production student-data retention requirements (V2 pilot data: R47 in [the requirements](docs/v2-requirements.md#privacy-and-retention)).
