# Lab Tutor architecture, data and main screens

Status on 2026-12-14. "Built" is on `develop`. "Planned" does not exist yet. Scope: V1.0.0 (DSA labs in C and C++), released as a demo on 2026-12-13, and the planned V2 practice loop at the end of this page. A copy is in [Linear](https://linear.app/graduate-project-ai-tutor/document/lab-tutor-architecture-data-and-main-screens-3d7f40627938). Table details are in [001](001-database-schema.md) and [platform-schema-v2.dbml](platform-schema-v2.dbml).

## System

```mermaid
flowchart LR
  B[Browser: Next.js + Monaco] -->|HTTPS, session cookie| A[FastAPI /api/v1]
  A --> P[(PostgreSQL)]
  W[Judging worker] --> P
  W -->|code and test input| J[Judge0 code runner]
  A -->|C++ pilot hints| Q[Qwen model service :8001]
  A -->|chat, off on staging| GM[Gemini API]
  A --> S[SMTP email]
  A --> G[Google sign-in check]
```

| Part | Job | Status |
| --- | --- | --- |
| Website (`lab-tutor-fe`) | Screens and code editor. Talks only to FastAPI. | Built |
| API (`lab-tutor-be`) | Sign-in, catalog, submissions, hints, progress | Built |
| Judging worker | Takes queued attempts and runs them on Judge0 | Built |
| Code runner | Judge0 runs student code with CPU 2 s, wall 5 s, 128 MB, 16 processes, no network | Built against public Judge0 CE for team and synthetic accounts. A managed provider for students is planned ([037](037-v2-practice-loop.md)). |
| Model server | Qwen3-4B fine-tune, local only, behind `QWEN_CPP_PILOT` | Built as a local pilot for C++ hints. Requires a loopback frontend origin. Hosting on Modal is planned ([038](038-v2-review-outcomes.md)). |
| Tutor chat | Gemini, behind `TUTOR_CHAT` ([028](028-tutor-chat-design.md)) | Built. Off on staging. |
| Database | PostgreSQL 18 | Built. Production hosting is planned. |

## Submission flow

```mermaid
sequenceDiagram
  Student->>API: POST /runs or /submissions
  API->>Database: queue attempt
  API-->>Student: 202 with attempt id
  Worker->>Database: claim attempt
  Worker->>Judge0: each test case
  Worker->>Database: verdict, visible output, hidden pass count
  Student->>API: GET /submissions/{id} every 2 s
```

Run uses visible examples only. Submit also uses hidden tests. The worker sends each hidden input to Judge0, an outside service (currently the public Judge0 CE). Expected outputs stay in the backend, and the browser receives neither.

## Hint flow

```mermaid
flowchart TD
  R[Student asks for a level] --> O{Next level or lower?}
  O -- no --> X[409]
  O -- yes --> C{C++ pilot on?}
  C -- no --> H[Prepared hint]
  C -- yes --> Q[Qwen reply, checked for leaks]
  Q -- fails --> H
  Q -- passes --> U[Uses 1 of 10 AI hints per problem]
  H --> V[Saved and shown]
  U --> V
  V -.->|history| S[AI replies are reread as saved. Prepared hints are looked up again]
```

Level order, the prepared-hint fallback and saved history are built. Hints are never shown unless the student asks. In V2 (planned), Qwen generates C++ hints once it passes evaluation, prepared hints are the free fallback and cover C, and the chat gains a code help mode ([038](038-v2-review-outcomes.md)).

## Data

```mermaid
erDiagram
  users ||--o{ browser_sessions : has
  users ||--o{ email_auth_tokens : has
  users ||--o{ judging_attempts : makes
  users ||--o{ hint_requests : asks
  courses ||--o{ topics : has
  topics ||--o{ problems : groups
  problems ||--o{ visible_examples : shows
  problems ||--o{ hidden_tests : checks
  problems ||--o{ problem_hints : offers
  problems ||--o{ judging_attempts : receives
  problems ||--o{ hint_requests : receives
```

The public catalog reads the newer platform v2 tables (subjects, learning paths, units). Judging, hints and progress still use the tables above ([023](023-first-release-decisions.md)).

## Main screens

| Screen | Content | Status |
| --- | --- | --- |
| Sign-in | Google, username and password, sign-up with email code, demo | Built |
| Forgot and reset password | Request a link, set a new password | Built. Email delivery is off on staging. |
| Courses and problem list | Topic, difficulty, solved status; filters | Built |
| Problem page | See sketch, plus the Thai chat when enabled | Built |
| Progress | Totals, topics, history, recommendations | Built |

Problem page:

```text
+---------------------------+------------------------------+
| Title, topic, difficulty  | Language: C / C++            |
| Statement, constraints    | Code editor                  |
| Visible examples          |                              |
|                           | [Run examples] [Submit all]  |
| Hints                     | Results: verdict, output,    |
|  Level 1, 2, 3 on request | compiler message, hidden n/m |
+---------------------------+------------------------------+
```

On a phone the two columns stack.

## V2 practice loop (planned)

Nothing in this section is built. Rules: [v2-requirements.md](v2-requirements.md). API: [v2-api.md](v2-api.md). Tables: [practice-schema.dbml](practice-schema.dbml).

```mermaid
flowchart LR
  T[Today's Practice] --> C[Optional skill check]
  C --> L[Lab: V1 problem page]
  C -. wrong answer: recommended .-> M[Micro-lesson] --> L
  T -. not started .-> O[Test-out: unseen problems, no help]
  O -- all pass --> R
  O -- any fails --> L
  L -- full submit --> D[Judging with marked hidden tests]
  D -- detected --> H[Hint with misconception, or lesson] --> L
  D -- accepted --> R[Review due in 3 days: unseen problem, no help]
  R -- pass --> I[Solved without in-app hints]
  I -. provisional: one follow-up .-> R
  R -- fail --> P[Practising: new review in 2 days, or guided practice]
  P --> R
  R -- judge failure --> V[Void: replacement or recovery] --> R
```

| Part | V2 change | Reuses |
| --- | --- | --- |
| API | New practice routes; a second admission rule for unpublished assessment and guided problems; new fields on attempts, capabilities and chat | V1 auth, origin and owner checks |
| Judging worker | Compares marked hidden tests with misconception patterns while judging, and settles assessments | V1 queue, Judge0 adapter and limits |
| Hints | Qwen for C++ once it passes; free prepared fallback with misconception versions | `problem_hints`, level order, quota |
| Chat | `discuss` mode to Gemini without code; `code` mode to the model that passed; one shared 10-reply quota | V1 chat, Qwen service |
| Database | New `practice_*` tables linked to V1 tables, and one relaxed V1 check on `hint_requests` | V1 tables. The platform catalog tables are not extended. |
| Content | Private content outside the repository, validated and loaded by a command | Seed format |
| Code runner | Managed Judge0 before real students | Judge0 adapter |
