# Lab Tutor architecture, data and main screens

February delivery follows [decision 043](043-february-v2-agreement.md). The regular Range Sum lab reuses V1 components. The C++ study needs separate private task admission and session state over the same judge. The broader product flow below is historical design for deferred work. See the [study protocol](evaluation-plan.md).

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
| Model server | Qwen3-4B fine-tune, local only, behind `QWEN_CPP_PILOT` | Built as a local pilot for C++ hints. Requires a loopback frontend origin. Hosting on Modal is planned for V2 code help ([042](042-tutor-roles-and-evaluation.md)). |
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

Level order, the prepared-hint fallback and saved history are built. Hints are never shown unless the student asks. Planned V2 hints are the prepared hints only, with no model call ([decision 042](042-tutor-roles-and-evaluation.md)). The Qwen pilot path stays V1-only.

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

## V2 practice loop

The regular-practice backend serves published skill discovery, optional checks and ordered lessons behind the default-off practice flag. Study admission, private content deployment and misconception integration are still separate work.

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
  D -- accepted --> R[Review due after configurable 72h on unseen problem without help]
  R -- pass --> I[Solved without in-app hints]
  I -. provisional: one follow-up .-> R
  R -- fail --> P[Practising: new review in 2 days, or guided practice]
  P --> R
  R -- unresolved infrastructure failure --> V[Void: preserve due date]
  V -- unseen available --> R
  V -- exhausted --> W[Pending replacement]
  W -- eligible content published --> R
```

| Part | V2 change | Reuses |
| --- | --- | --- |
| API | New practice routes; a second admission rule for unpublished assessment and guided problems; new fields on attempts, capabilities and chat | V1 auth, origin and owner checks |
| Judging worker | Compares marked hidden tests with misconception patterns while judging, and settles assessments | V1 queue, Judge0 adapter and limits |
| Hints | Three prepared levels on lab and guided problems; no model call and no AI quota (decision 042) | V1 `problem_hints`, ordered levels |
| Chat | `discuss` mode to Gemini without code; `code` mode to the fine-tuned main model (Qwen, Gemma or Llama, chosen by evaluation) on Modal after a go decision; one shared 10-reply quota | V1 chat, Qwen service |
| Database | New `practice_*` tables linked to V1 tables, including backend consent history and replacement links | V1 tables. The platform catalog tables are not extended. |
| Content | Private content outside the repository, validated and loaded by a command | Seed format |
| Code runner | Managed Judge0 CE after research and approval | Judge0 adapter |

### Decision 040, as revised by 042

**Diagnose → Learn → Guided Practice → Independent Assessment → Delayed Review → Adapt.** A valid first lab pass or test-out qualifies the student. Only an unseen, unassisted review verifies independence. Guided practice is dedicated and private. The practice switch preserves existing progress. The remaining full-cycle changes are planned. The flag defaults off for existing deployments.

Each skippable lesson targets 3–5 minutes and 2,500 Thai characters excluding code (soft guidance only). One objective, ≥1 worked example and one retrieval exercise. Split complex topics into ordered lessons. No timer or assessment solutions.

First valid lab acceptance or passed test-out starts configurable 72h default. Keep overdue available. Fixed 48h retry and one 72h provisional follow-up. Use unseen same-skill problems only. Keep original due date for invalid reviews, immediately available if due. Preserve void reasons, attempts and unique links. Wait when exhausted. Invalid qualifying evidence requires a valid replacement pass and fresh interval.

Hints are three prepared levels with no model call. Code help uses the fine-tuned main model after a recorded go decision; discussion uses Gemini. Chat shares 10 delivered AI replies per student and problem, returns 429 for an exhausted quota or 503 for unavailable or unreliable output, and charges nothing on error ([042](042-tutor-roles-and-evaluation.md)).

Evaluation follows the advisor-approved plan in [042](042-tutor-roles-and-evaluation.md): fine-tune Qwen, Gemma and Llama, choose on validation, then compare base model, Lab Tutor and Lab Tutor without fine-tuning with simulated students on 50 buggy programs. The main metric is the percentage fixed without the AI giving the answer.

Store student, type, version, accepted and withdrawn timestamps on backend. Current terms, privacy acknowledgement and research consent required for adults in pilot. Withdrawal of any required item stops pilot activity. AI training independent and optional, no training authorized by this change.

Use a provider-independent managed Judge0 CE adapter. Selection awaits owner approval after estimates, live checks and privacy review. Demo time shifts require explicit authorization in demo or test only. Adaptive timing is future work.

See [API contracts](v2-api.md), [schema](practice-schema.dbml) and [supplier comparison](judge0-trial.md).
