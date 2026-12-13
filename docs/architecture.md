# Lab Tutor architecture, data and main screens

Status on 2026-12-13. "Built" is on `develop`. "In review" is in an open pull request. "Planned" does not exist yet. Scope: the first release (DSA labs in C and C++). A copy is in [Linear](https://linear.app/graduate-project-ai-tutor/document/lab-tutor-architecture-data-and-main-screens-3d7f40627938). Table details are in [001](001-database-schema.md) and [platform-schema-v2.dbml](platform-schema-v2.dbml).

## System

```mermaid
flowchart LR
  B[Browser: Next.js + Monaco] -->|HTTPS, session cookie| A[FastAPI /api/v1]
  A --> P[(PostgreSQL)]
  W[Judging worker] --> P
  W -->|code and test input| J[Judge0 code runner]
  A -->|C++ pilot hints| Q[Qwen model service :8001]
  A --> S[SMTP email]
  A --> G[Google sign-in check]
```

| Part | Job | Status |
| --- | --- | --- |
| Website (`lab-tutor-fe`) | Screens and code editor. Talks only to FastAPI. | Built |
| API (`lab-tutor-be`) | Sign-in, catalog, submissions, hints, progress | Built |
| Judging worker | Takes queued attempts and runs them on Judge0 | Built |
| Code runner | Judge0 runs student code with CPU 2 s, wall 5 s, 128 MB, 16 processes, no network | Built against public Judge0 CE for testing. A managed provider for students is planned. |
| Model server | Qwen3-4B fine-tune, local only, behind `QWEN_CPP_PILOT` | Built as a local pilot. Hosting is planned. Gemini as a fallback is planned. |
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

Level order, the prepared-hint fallback and saved history are in review. Hints are never shown unless the student asks.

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
| Forgot and reset password | Request a link, set a new password | In review |
| Courses and problem list | Topic, difficulty, solved status; filters | Built; filters in review |
| Problem page | See sketch | Built; compiler messages in review |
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
