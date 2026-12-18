# Implementation checklist

## Task tracking

Use the [mandatory workflow and Definition of Done](AGENTS.md#mandatory-task-tracking) for every project task. Track the issue link, status, implementation details, verification results, decisions, blockers, remaining work, and next steps here. Update the same record and its Linear issue together whenever those details change. Record pending Linear updates here if synchronization fails, and reconcile them before marking the task Done.

### [GRA-8](https://linear.app/graduate-project-ai-tutor/issue/GRA-8) — Hint levels and no-answer rules

In Progress. Authored and reviewed [prepared hint guidance](docs/prepared-hints.md) covering all three levels, permitted and prohibited examples, and private-content boundaries. Documentation-only coverage complete. Pending PR review.

### [GRA-32](https://linear.app/graduate-project-ai-tutor/issue/GRA-32) — Document the approved V2 direction

- In Progress · High · docs/v2-learning-cycle. Original documentation merged in backend #37 and frontend #30. Decisions 040 and 021 update the requirements, API, DBML, UI and Linear acceptance criteria. Documentation only. Checked local links, API JSON, Linear priority and dependency readback and PostgreSQL rendering of the DBML. Corrected the replacement and judging foreign keys. 30 isolated backend tests passed. Frontend lint, typecheck and clean build passed. Full database suite excluded because it runs migrations. Keep open for PR review and external diagram synchronization. No migration or runtime acceptance claimed.
- 2026-12-17 · decision 042, branch `docs/v2-requirements-sync`. The project summary changes V2: three prepared hint levels with no model call; Gemini for discussion and the fine-tuned main model (Qwen, Gemma or Llama) for code help; the advisor-approved A/B/C evaluation replaces the 040 gates; owners are provisional; sorting replaces Array Maximum as the second skill. Updated requirements, API, practice DBML note, architecture, README, AGENTS.md and the tasks above. GRA-42 moves to V2-E and GRA-12 now depends on GRA-10. No application code, no migration. Prepared hints reuse V1 `problem_hints`.

### [GRA-24](https://linear.app/graduate-project-ai-tutor/issue/GRA-24/deploy-the-website-api-and-database) — V1 staging

In Progress. [Runbook](docs/030-v1-staging.md). Reviewed deployment, privacy and rollback steps. PostgreSQL 18 migrated to 0012 locally and repeat seeding imported five then zero Arrays labs. Public CE 103/105 passed C17/C++17 probes. After correcting the disposable database URL, pytest passed 119 including nine live checks. No lint command configured. Local CE offline. Render Free and Neon Free selected. Added a single-service Blueprint, startup migrations, opt-in seed and wake-on-enqueue worker. Reviewed TLS, queue wakeup and idle behavior. 112 tests passed, nine live tests skipped. Local startup rehearsal returned five labs. No lint command configured. Configured the supplied Vercel origin. Deployed 0592433 to https://lab-tutor-staging.onrender.com with Neon PostgreSQL 18 in Singapore. Verified health, API docs, five Thai labs with two examples each and credentialed CORS preflight. Vercel SSO prevents anonymous end-to-end verification. Deployed 45604e6 with public Judge0 CE (103/105) restricted to synthetic accounts. Reviewed API and worker eligibility. 122 local tests passed including nine live CE checks. GitHub CI passed. No lint configured. First hosted Run returned 503 until the Blueprint variables were approved. Normal password login, C Run (two visible results only), C++ Submit (two visible and 3/3 hidden counts), C compile diagnostics and logout then passed on Render. Confirmed temporary account and attempt cleanup in Neon. Student-provider review, OAuth and HTTPS email remain open. Release awaits staging smoke and owner sign-off.

**Team judge access** (2026-12-13, branch `feature/team-judge-access`). The owner asked for team testing on the public judge. `JUDGE0_TEAM_EMAILS` lists the verified emails allowed; everyone else still gets 403 ([decision 035](docs/035-team-judge-access.md)). `python -m pytest`: 132 passed, 9 live skipped. No lint command configured. Merged into `develop` ([PR #31](https://github.com/labspace-graduation-project/lab-tutor-be/pull/31)). Not on staging yet: `chore/v1-staging-checks` is behind `develop`. Next: move the staging branch, set the variable on Render, deploy and test with a team account.

**Sign-in limit behind the frontend route** (2026-12-13, branch `fix/proxy-client-ip`). The API counts by the student's address when the route sends the matching `PROXY_SECRET` ([decision 034](docs/034-proxy-client-address.md)). `python -m pytest`: 132 passed, 9 live skipped. Reviewed and merged into `develop` with the frontend route change at the owner's request. Next: set the secret on Render and Vercel, deploy both and check on staging.

2026-12-13 staging update: Render runs backend 1f43a49 (chore/v1-staging-checks fast-forwarded to develop). PROXY_SECRET is set on Render. Vercel staging serves frontend 9d78deb; courses 200, guest /me 401, logout 204, chat=false. Later the same day PROXY_SECRET was set on Vercel (Preview) and Render, and both were redeployed. That the two values match, and that sign-in limits are now separate, is not verified. Pending: GEMINI_API_KEY plus TUTOR_CHAT=true on Render.

**GRA-4 full-size hidden cases** (2026-12-13, branch `fix/large-hidden-cases`, [Linear](https://linear.app/graduate-project-ai-tutor/issue/GRA-4)). Each Arrays lab gets one hidden case with n = 1000; reseeding adds it to existing labs without changing other cases. `python -m pytest`: 133 passed, 9 live skipped. Done on 2026-12-13: merged, staging reseeded, `STAGING_SEED_ARRAYS` back to false, Submit showed 4 of 4 hidden tests. The catalog revision snapshot of hidden tests is not updated; no app code reads it today.

**Open before real students** (2026-12-13): a reviewed judge provider or private Judge0; an HTTPS email service, which needs backend code because Render Free blocks SMTP; public hosting without the Vercel sign-in; a full signed-in journey on staging. A self-hosted Judge0 1.13.1 would likely compile C++14 by default, so it may need a `-std=c++17` compiler option (not tested). An unexpected error can stop the embedded judging worker while `/health` still passes (found in review, no trigger known).

**v1.0.0 released** (2026-12-13): [frontend](https://github.com/labspace-graduation-project/lab-tutor-fe/releases/tag/v1.0.0) and [backend](https://github.com/labspace-graduation-project/lab-tutor-be/releases/tag/v1.0.0). Demo release; real-student items stay open.

### GRA-23 — Hint API review

- **Status** — In Progress. The project owner requested merge into `develop`. Merged as `a8e3a10`. Findings fixed on `fix/review-findings`: a fallback is saved under `request_id`, and history selects the latest row per level. Lower levels were already accepted, so gaps are a frontend fix (fe PR #15). `python -m pytest`: 110 passed, 7 live skipped. [Backend PR #18](https://github.com/labspace-graduation-project/lab-tutor-be/pull/18) · [Linear issue](https://linear.app/graduate-project-ai-tutor/issue/GRA-23/build-the-hint-api).
- **Review** — Persist a successful prepared fallback under the same client `request_id` without charging AI quota. Currently a lost response followed by a retry after recovery can replace the fallback with a new AI hint and consume quota. Handle legacy histories with gaps before enforcing progression: a stored level 3 lets levels 1–2 stay missing and leaves the companion UI with no next action. Select only the latest row per level in SQL so the history endpoint does not load all retained events.
- **Verification** — GitHub pytest passed. Reviewed retry and next-level behavior in frontend PR #15 and compared the backend behavior with the existing hint schema.

### GRA-7 — Compiler messages review

- **Status** — In Progress. The project owner requested merge into `develop`. Merged as `760263d`. Findings fixed on `fix/review-findings`: paths with spaces are removed and echoed source lines are left as written. Recheck with the chosen provider. [Backend PR #20](https://github.com/labspace-graduation-project/lab-tutor-be/pull/20) · [Linear issue](https://linear.app/graduate-project-ai-tutor/issue/GRA-7/detect-and-locate-errors-in-student-code).
- **Review** — Extend compiler-path cleanup to handle absolute paths with spaces before returning diagnostics to students. The current regex leaves these paths intact. Add coverage for the missed path format and recheck against the chosen provider.
- **Verification** — GitHub pytest passed. A focused check against the reviewed sanitizer reproduced the cleanup gap using a synthetic absolute path.

### GRA-3 — Architecture review

- **Status** — In Progress. The project owner requested merge into `develop`. Merged as `1e769dd`. Findings fixed on `fix/review-findings`. [Backend PR #21](https://github.com/labspace-graduation-project/lab-tutor-be/pull/21) · [Linear issue](https://linear.app/graduate-project-ai-tutor/issue/GRA-3/design-system-architecture-database-and-main-screens).
- **Review** — Clarify the provider data boundary: a full submission sends hidden stdin to Judge0, and expected outputs stay in the backend. The current server-side wording leaves the external transfer unclear. The hint-flow diagram should also distinguish saved AI reply text from prepared hints reconstructed from current content.
- **Verification** — GitHub pytest passed. Verified the architecture links and cross-checked the diagrams with the judging and hint request paths. GitHub Mermaid rendering was not checked.

The branch recording these reviews only changes this plan. Its configured `python -m pytest` run passed 104 tests and skipped seven opt-in live Judge0 tests. No linter is configured.

### GRA-30 — AI tutor chat

In Progress. Scoped V1 redaction to student text, code and visible feedback. Preserve identifiers and numeric literals in code while redacting email addresses and standalone display names. Review covered the provider payload, stored history, and quota compatibility. Targeted chat and hint suite: 25 passed. V2 code-help host, mode isolation, provider privacy and release verification remain open.

- **Status** — In Progress. Implemented opt-in Gemini chat, per-revision history, shared ten-reply quota, retries, rate limits and Thai reply checks. Reviewed ownership, visible feedback isolation and atomic charging. Fixed a test fixture for matching C diagnostics. Pytest passed 128 with seven live Judge0 tests skipped. Single and multi-turn synthetic Gemini probes passed. No lint command configured. The frontend panel and consent step are merged ([frontend PR #19](https://github.com/labspace-graduation-project/lab-tutor-fe/pull/19)). Chat was off on staging at the last check. Pending cross-device smoke, privacy and quota review and human evaluation of 20 prompts. Code checks cannot rule out prose solutions or all personal data. [Design](docs/028-tutor-chat-design.md) · [Linear issue](https://linear.app/graduate-project-ai-tutor/issue/GRA-30/build-the-ai-tutor-chat).
- **Fix before enabling** — Redaction runs over the whole model context. It replaces 9–13 digit numbers in problem examples and student code, and a short display name also matches inside words ("In" damages `int`). Reproduced with the redaction function on sample text.
- **Open** — Version 1: university students, free Gemini API. Check the free limits before real use; a version for everyone needs another provider for under-18s.

### GRA-28 — Require PLAN.md and Linear synchronization for every task

- [Linear issue](https://linear.app/graduate-project-ai-tutor/issue/GRA-28/require-planmd-and-linear-synchronization-for-every-task)
- **Status** — Done.
- **Implementation** — Added the mandatory workflow and Definition of Done to [AGENTS.md](AGENTS.md), imported those instructions from [CLAUDE.md](CLAUDE.md), and linked the workflow from [README.md](README.md). Recorded the decision in [025](docs/025-linear-task-tracking.md).
- **Verification** — Reviewed the documentation against the issue's acceptance criteria and checked the local links and Git diff. `python -m pytest` passed 104 tests. Seven opt-in live Judge0 tests were skipped. No linter is configured.
- **Remaining work and next steps** — See [PR #19](https://github.com/labspace-graduation-project/lab-tutor-be/pull/19) for the review and merge into `develop`. The workflow applies to each subsequent task.

### [GRA-33](https://linear.app/graduate-project-ai-tutor/issue/GRA-33) — Practice storage

In Progress. Revision 0013_practice adds 17 empty practice tables, including ordered lessons, diagnostic evidence, consent history and replacement links. V1 tables stay unchanged. On disposable PostgreSQL 18 the upgrade from seeded 0012, downgrade and re-upgrade preserved five labs with no practice backfill. Fresh database suite passed 136 tests, 9 live tests skipped. No backend lint command configured. Review pending. Next steps are the private loader and admission checks. See [041](docs/041-practice-storage.md).

Reverified on disposable PostgreSQL 18 on 2026-12-18. A fresh database ran the full suite with 136 passing and nine live Judge0 tests skipped. A separate database upgraded from 0012 with five seeded labs to 0013, preserved all five, and started with zero practice skills. Target-environment rollout and dedicated study storage design remain open.

## V2 plan

[Learning cycle decision](docs/040-learning-cycle.md), revised by [decision 042](docs/042-tutor-roles-and-evaluation.md) on hints, tutor roles, evaluation, ownership and the second skill, supersedes prior gates. Priorities and blockers below use Linear values. Dependencies gate completion. Start content drafting, judge research, consent design and model evaluation preparation in parallel with the migration. Use synthetic fixtures for shared loader and diagnostic rules.

Hints are prepared and need no model. Code help stays off for a language until the owner records a go decision from the evaluation (R45). The evaluation follows the advisor-approved plan of 2026-12-16 (R44). Allow time for overdue reviews. No adaptive intervals in V2.

Approved on 2026-12-14 ([037](docs/037-v2-practice-loop.md), revised by [038](docs/038-v2-review-outcomes.md) and [039](docs/039-v2-final-review.md)). Rules: [docs/v2-requirements.md](docs/v2-requirements.md). Implementation remains open. Dates are proposed; the deadline is the end of February 2027. The team has not split the work yet (decision 042): the owners below are provisional and match the current Linear assignees.

The phase checklists after this section record V1. V1 items still open that V2 needs are listed under "From V1" below.

| Milestone | Target | Exit criterion |
| --- | --- | --- |
| V2-A. Foundations | 2026-12-27 | Practice tables migrated, Range Sum private content validated, assessment problems private, managed CE estimates and comparison submitted for approval, evaluation sets written |
| V2-B. Range Sum flow | 2027-01-10 | One student can go check → lesson → lab → detection → eligible hint or safe error → review after 72 hours by default, with evidence on the progress page. Main model chosen on the validation set |
| V2-C. Test-out | 2027-01-17 | A strong student skips Range Sum by passing at least two unseen problems |
| V2-D. Second skill | 2027-01-31 | The sorting skill works end to end. Feature freeze. Third and fourth skills only if this is met early |
| V2-E. Testing, trial and report | 2027-02-28 | Security and end-to-end checks, A/B/C evaluation, student pilot with 3-day retest, report and defense |

### Tasks

| Task | Area | Owner (provisional) | Milestone | Depends on | Priority and status | Acceptance |
| --- | --- | --- | --- | --- | --- | --- |
| [GRA-33](https://linear.app/graduate-project-ai-tutor/issue/GRA-33) Practice tables | Backend | Yoshi | V2-A | — | Urgent · In Progress | Migration 0013 is merged and locally reverified. Confirm target rollout and design dedicated study storage. Original scope: design migration from docs/practice-schema.dbml. Add ordered lessons, evidence, eligibility links, void reasons, unique replacements, pending state and versioned consent history. Remove planned prepared hints and recovery. Preserve V1 tables and progress. Test empty and upgraded databases without V1 backfill. Store student, type, version, accepted and withdrawn timestamps on backend. Current terms, privacy acknowledgement and research consent required for adults in pilot. Withdrawal of any required item stops pilot activity. AI training independent and optional, no training authorized by this change. |
| [GRA-47](https://linear.app/graduate-project-ai-tutor/issue/GRA-47) Content validator and loader | Backend | Yoshi | V2-A | GRA-33 | Urgent · Backlog | Validate and idempotently load private packs. Enforce R2–3 and R34–36 coverage, fresh patterns, ≤20 cases, isolated reference and wrong C/C++ runs. Share synthetic classification fixtures with GRA-37. Require three prepared hint levels on lab and guided problems and none on assessments; load them into `problem_hints`. Each skippable lesson targets 3–5 minutes and 2,500 Thai characters excluding code (soft guidance only). One objective, ≥1 worked example and one retrieval exercise. Split complex topics into ordered lessons. No timer or assessment solutions. |
| [GRA-34](https://linear.app/graduate-project-ai-tutor/issue/GRA-34) Range Sum private content | Content | Pem | V2-A | GRA-47 | Urgent · Backlog | Create private Range Sum pack with dedicated guided, ≥3 review and ≥2 test-out problems including medium, priority and coverage for both endpoint errors, fresh private patterns, 2–3 checks and Thai lessons. Three prepared hint levels for the lab and guided problem. Pass loader and content review. Each skippable lesson targets 3–5 minutes and 2,500 Thai characters excluding code (soft guidance only). One objective, ≥1 worked example and one retrieval exercise. Split complex topics into ordered lessons. No timer or assessment solutions. |
| [GRA-35](https://linear.app/graduate-project-ai-tutor/issue/GRA-35) Keep assessment problems private and admit them | Backend | Yoshi | V2-A | GRA-33 | Urgent · Backlog | Default practice off. Deny private guided, review and test-out access through search, direct URLs, catalog, API and history leaks. Enforce owner, assignment, expiry, consent and skill-wide help restrictions. Preserve progress and honor admitted submissions through expiry. Never reuse assessments for guidance. |
| [GRA-5](https://linear.app/graduate-project-ai-tutor/issue/GRA-5) Managed Judge0 | Backend, infrastructure | Yoshi | V2-A | Owner approval before selection | Urgent · Backlog | Compare managed Judge0 CE plans via docs/judge0-trial.md. Size 10–20 adult trial executions and billed requests, compare peak quotas, prices, C17/C++17, latency, concurrency, sandbox and retention. Obtain owner approval before selection. Configure provider-independent backend adapter and verify live suite, no public student fallback. |
| [GRA-11](https://linear.app/graduate-project-ai-tutor/issue/GRA-11) Evaluation sets and simulated students | AI | Yoshi | V2-A | — | Urgent · In Progress | Added the offline rehearsal planner and split validation, using development case IDs only for scheduling. Four tests passed and the CLI planned 36 sessions and at most 180 submissions for one synthetic case. Advisor approval gates scored runs. Earlier plan: Build a validation set for choosing the main model, disjoint from the 50 reported buggy programs and from training data. Write four simulated-student types (never the tutor model), the no-answer prompt for tutor A, the answer-giving rule and the LLM answer checker, plus a random human recheck with an agreement rate. Judge each fix through Judge0, at most 5 submissions. Prepare the A/B/C and no-tutor runs, 3 runs per program, confidence intervals and the success threshold fixed in advance. Prepare the blind rating sheet for two human raters. |
| [GRA-30](https://linear.app/graduate-project-ai-tutor/issue/GRA-30) Fix chat redaction | Backend | Yoshi | V2-B | — | Urgent · In Progress | Repair redaction before model scoring. Preserve code identifiers and numbers, strip personal data, prevent discussion inheriting code from shared history. Verify cross-device history, safety and shared quota. V1 chat checkbox cannot authorize pilot use. |
| [GRA-12](https://linear.app/graduate-project-ai-tutor/issue/GRA-12) Host the main model with authentication | AI, infrastructure | Yoshi | V2-B | GRA-10 | Urgent · Backlog | Host the chosen main model, pinned, on Modal behind backend authentication, with capability flags per language. Reject unauthenticated requests. Measure warm and cold latency and estimate trial cost within the $30 monthly credit. |
| [GRA-9](https://linear.app/graduate-project-ai-tutor/issue/GRA-9) Training data | AI | Yoshi | V2-B | — | High · Backlog | Finish SFT v7 (localization, build_sft, benchmark T1–T6, validate). Review C and C++ data rights, privacy and quality before training. Keep the validation set and the 50 reported programs out of training. No student submissions. |
| [GRA-10](https://linear.app/graduate-project-ai-tutor/issue/GRA-10) Fine-tune Qwen, Gemma and Llama | AI | Yoshi | V2-B | GRA-9, GRA-11 | High · Backlog | Fine-tune Qwen, Gemma and Llama on the same training data on Colab (Google AI Pro compute units). Record reproducible settings. Choose the best teacher on the validation set as the main model. The 8B size is an experiment only. |
| [GRA-36](https://linear.app/graduate-project-ai-tutor/issue/GRA-36) Range Sum check and micro-lesson API | Backend | Yoshi | V2-B | GRA-33 | Urgent · In Progress | Implemented published skill discovery, signed-in optional checks and ordered lessons behind PRACTICE_LOOP. Grade the first check answer, hide answer keys, and store response receipts in migration 0014 for retries and rate limits. Practice and publication suite: 12 passed on disposable PostgreSQL. Pending reviewed Range Sum content and frontend integration. Full skill status and evidence are deferred. Each skippable lesson targets 3–5 minutes and 2,500 Thai characters excluding code (soft guidance only). One objective, ≥1 worked example and one retrieval exercise. Split complex topics into ordered lessons. No timer or assessment solutions. |
| [GRA-37](https://linear.app/graduate-project-ai-tutor/issue/GRA-37) Misconception diagnostics | Backend | Yoshi | V2-B | GRA-33, GRA-34 | Urgent · Backlog | Use normal Submit only for marked tests, four independent results with authored priority. Share classification fixtures with loader. Hide private data and open-skill diagnoses. Test C/C++ positive, negative and error cases. |
| [GRA-41](https://linear.app/graduate-project-ai-tutor/issue/GRA-41) Misconception hints and profile API | Backend | Yoshi | V2-B | GRA-36, GRA-37 | Urgent · Backlog | Serve prepared hints on eligible lab and guided problems in order, with no model call and no AI quota. Use latest judged detection in authored priority order for chat context. Return all four misconception states, hidden during assessments. Test quota and no automatic hints. |
| [GRA-38](https://linear.app/graduate-project-ai-tutor/issue/GRA-38) Reviews, guided practice, Today's Practice | Backend | Yoshi | V2-B | GRA-35, GRA-36, GRA-37 | Urgent · Backlog | Implement Today ordering and Thai reasons, dedicated guided practice, two-hour assessments, valid evidence, pending replacement and audited demo/test-only clock. Preserve in-time submissions and carried passes. Confirm R37 clearing, R38 selection, R40 voids and R48 follow-up with concurrency tests. First valid lab acceptance or passed test-out starts configurable 72h default. Keep overdue available. Fixed 48h retry and one 72h provisional follow-up. Use unseen same-skill problems only. Keep original due date for invalid reviews, immediately available if due. Preserve void reasons, attempts and unique links. Wait when exhausted. Invalid qualifying evidence requires a valid replacement pass and fresh interval. |
| [GRA-42](https://linear.app/graduate-project-ai-tutor/issue/GRA-42) Run the evaluation and decide on code help | AI, backend | Yoshi | V2-E | GRA-11, GRA-12, GRA-30, GRA-39 | Urgent · Backlog | Check that the main model works inside Lab Tutor. Run R44: A (base model with no-answer prompt), B (Lab Tutor) and C (Lab Tutor without fine-tuning), plus no tutor, on 50 programs, 3 runs each. Report the percentage fixed without giving the answer, with confidence intervals and the checker's agreement rate. Collect the two blind human ratings. Record the owner's go or no-go for code help per language (R45). Unqualified modes stay off; prepared hints and practice continue. |
| [GRA-39](https://linear.app/graduate-project-ai-tutor/issue/GRA-39) Skill and misconception in AI context | AI | Yoshi | V2-B | GRA-30, GRA-37 | Urgent · Backlog | Include skill and latest prioritized misconception in permitted AI context. Exclude identities, private answers, patterns and assessment content. No code in discussion even across modes. Human-review 20 Thai discussion questions with zero leakage. |
| [GRA-40](https://linear.app/graduate-project-ai-tutor/issue/GRA-40) Today's Practice, check and lesson screens | Frontend | Pem | V2-B | GRA-36, GRA-38 | High · In Progress | Frontend fixture work started. Live integration depends on GRA-36 and GRA-38. Gate signed-in Today on practice capability. Show ≤3 reasoned actions, optional checks, skippable ordered lessons, safe Markdown and retrieval feedback. Warn before starting skill. Verify Thai, keyboard, 320 px and retry states. Each skippable lesson targets 3–5 minutes and 2,500 Thai characters excluding code (soft guidance only). One objective, ≥1 worked example and one retrieval exercise. Split complex topics into ordered lessons. No timer or assessment solutions. |
| [GRA-43](https://linear.app/graduate-project-ai-tutor/issue/GRA-43) Diagnostics, chat modes, review screens | Frontend | Pem | V2-B | GRA-37, GRA-38, GRA-39, GRA-41 | Urgent · Backlog | Show prepared hints in order. Gate code help by code_help_languages. Show chat 429 or 503 without charging or substituting text. Separate discussion and code modes, hide help during assessments. Render diagnostics, guided workspace, timers, overdue, pending and replacement states. Verify phone, keyboard and private history. |
| [GRA-44](https://linear.app/graduate-project-ai-tutor/issue/GRA-44) Progress with evidence, mistake profile | Frontend | Pem | V2-B | GRA-36, GRA-38, GRA-41 | High · Backlog | Show six skill states, source-free evidence, provisional and pending replacement notes, overdue access and all four misconception states. Suppress open-skill diagnostics. Keep V1 progress intact. |
| [GRA-45](https://linear.app/graduate-project-ai-tutor/issue/GRA-45) Test-out rules | Backend | Yoshi | V2-C | GRA-35, GRA-38 | High · Backlog | One non-void test-out per unstarted skill, ≥2 unseen problems covering all core mistakes including medium. All pass schedules review, genuine failure returns to normal learning. Void preserves passed items and replaces unresolved items only with unseen problems. First valid lab acceptance or passed test-out starts configurable 72h default. Keep overdue available. Fixed 48h retry and one 72h provisional follow-up. Use unseen same-skill problems only. Keep original due date for invalid reviews, immediately available if due. Preserve void reasons, attempts and unique links. Wait when exhausted. Invalid qualifying evidence requires a valid replacement pass and fresh interval. |
| [GRA-49](https://linear.app/graduate-project-ai-tutor/issue/GRA-49) Test-out screens | Frontend | Pem | V2-C | GRA-43, GRA-45 | High · Backlog | Show eligible Progress action and consequences. Use shared timer, no assistance, retain passed items, pending replacements and distinct void/failure outcomes. Test phone and keyboard. |
| [GRA-46](https://linear.app/graduate-project-ai-tutor/issue/GRA-46) Sorting skill, then stretch skills | Content | Pem | V2-D | GRA-34, GRA-45 | High · Backlog | Define the sorting problem and its core misconceptions, write a new public lab (V1 has no sorting lab) and validate the private sorting pack, with prepared hints, to the same standard as Range Sum. Complete both skills by Jan 31. First Occurrence then Check Non-decreasing only if early. Each skippable lesson targets 3–5 minutes and 2,500 Thai characters excluding code (soft guidance only). One objective, ≥1 worked example and one retrieval exercise. Split complex topics into ordered lessons. No timer or assessment solutions. |
| [GRA-24](https://linear.app/graduate-project-ai-tutor/issue/GRA-24) Public staging, email, backups | Infrastructure | Yoshi | V2-E | — | High · In Progress | Verify public staging access, email registration/reset, backup restore, worker recovery, private content loading, switch rollback preserving records and demo clock disabled on pilot. |
| [GRA-48](https://linear.app/graduate-project-ai-tutor/issue/GRA-48) Provider reviews and data deletion | Infrastructure | Yoshi | V2-E | GRA-5, GRA-12, GRA-30, GRA-33 | Urgent · Backlog | Review managed CE, Gemini and Modal separately. Record use/reject, minimize provider data, verify logs and test deletion/anonymization. Implement consent API and gate pilot requests and provider dispatch. Start schema/API work before provider approval, finalize after reviews. Store student, type, version, accepted and withdrawn timestamps on backend. Current terms, privacy acknowledgement and research consent required for adults in pilot. Withdrawal of any required item stops pilot activity. AI training independent and optional, no training authorized by this change. |
| [GRA-50](https://linear.app/graduate-project-ai-tutor/issue/GRA-50) Consent history and withdrawal | Frontend | Pem | V2-E | GRA-48 | Urgent · Backlog | Use backend consent API before pilot activity and first provider dispatch. Show affected providers in Thai, separate choices, current versions, history and withdrawal. Test 320 px, keyboard, cross-device persistence, stale versions and refusal. Store student, type, version, accepted and withdrawn timestamps on backend. Current terms, privacy acknowledgement and research consent required for adults in pilot. Withdrawal of any required item stops pilot activity. AI training independent and optional, no training authorized by this change. |
| [GRA-13](https://linear.app/graduate-project-ai-tutor/issue/GRA-13) End-to-end and security checks | Infrastructure | Yoshi | V2-E | GRA-24, GRA-40, GRA-43, GRA-44, GRA-46, GRA-49, GRA-50 | Urgent · In Progress | Verify both skills, test-out, retries and withdrawal on staging. Test direct URLs, search, API, switch off/on progress, overdue and void cases, parallel starts, no assessment disclosure, no hints after errors, desktop, phone, 320 px, keyboard and 200% text. Record defects. |
| [GRA-14](https://linear.app/graduate-project-ai-tutor/issue/GRA-14) Student trial | Infrastructure | Yoshi | V2-E | GRA-5, GRA-13, GRA-48 | Urgent · Backlog | Run a consented pilot with 5–15 adult students after sign-off, then a retest without AI after 3 days (R44). Schedule 72-hour reviews and follow-up, retain overdue access. Record valid passes and recurrent misconceptions as observations, exclude voids. Verify withdrawal stops participation. Only code help with a recorded go decision may run. First valid lab acceptance or passed test-out starts configurable 72h default. Keep overdue available. Fixed 48h retry and one 72h provisional follow-up. Use unseen same-skill problems only. Keep original due date for invalid reviews, immediately available if due. Preserve void reasons, attempts and unique links. Wait when exhausted. Invalid qualifying evidence requires a valid replacement pass and fresh interval. |
| [GRA-15](https://linear.app/graduate-project-ai-tutor/issue/GRA-15) Report and defense | Content | Yoshi | V2-E | GRA-14 | High · Backlog | Submit the A/B/C evaluation results, pilot observations, limitations, report, slides, demo script and backup by February 28. |

Acceptance criteria are on each Linear issue; the requirements win if they differ. Who reviews content is decided with the split of work.

### From V1, still needed

- An email service for registration and password reset on hosted staging.
- Public hosting without the Vercel sign-in.
- Backups. Retention for the pilot is set by R47.

### Blockers and decisions

- Managed Judge0 provider, key and review (blocks the trial). See [trial research](docs/judge0-trial.md). Selection requires explicit approval.
- Privacy and retention reviews for Judge0, Gemini and Modal, GRA-48 (block the trial).
- 2027-01-10 is the tightest date: redaction fix, Qwen hosting, evaluation sets and the Range Sum flow.
- Procurement and pilot readiness: see [docs/v2-requirements.md](docs/v2-requirements.md#open-decisions).

## Broader product direction (future scope)

The long-term goal is a tutoring platform for multiple subjects, not a school/class-management system. Students choose subjects and learn through paths, lessons, practice activities, and projects, with an AI tutor that helps them reason through challenges and feedback without immediately supplying answers. Shared capabilities may eventually include subject and path catalogs, activity/project definitions, student submissions and practice history, tutor conversations and progressive hints, progress, skill levels, milestone badges, and explainable next-practice recommendations.

Different subjects may need different activity types and evaluators. DSA code may be checked against visible and hidden tests through Judge0; a Flutter app challenge may need UI tests, behavior checks, or screen comparisons; other work may need quizzes or rubrics. Keep evaluators suitable to the activity and do not rely on AI alone for correctness decisions. Protect student submissions, hidden tests, credentials, and model secrets. The current MVP and implemented API remain focused on DSA and C/C++; do not claim generic activity support, Flutter checking, skill mastery levels, or badge awards exist. Add abstractions for a second activity type when its scope is concrete, while preserving the working DSA flow.

A checked item is implemented in this backend repository or confirmed by the project owner. Live verification and work in the separate frontend repository have their own checklist items. See [README.md](README.md) for setup and the current API contract.

## Platform schema migration

- [x] Add the [v2 DBML, PostgreSQL migration, and DSA history backfill](docs/017-platform-schema-v2-migration.md).
- [x] Move the [public catalog reads to v2](docs/019-platform-v2-public-catalog.md) and import catalog entries added after the snapshot.
- [ ] Reconcile judging and tutoring writes after the snapshot, then switch judging, tutoring, and progress to the v2 tables while preserving the frontend API.

## Phase 0 · Scope and bootstrap (week 1)

- [x] Start with a small Data Structures and Algorithms course, public browsing, and C and C++ support.
- [x] Bootstrap FastAPI at the repository root with dependencies, environment examples, local startup instructions, and a process health endpoint.
- [x] Publish the starter to `main` and use `develop` for feature work.
- [x] Set the local frontend origin to `http://localhost:3000`.
- [x] Agree on the [first five Arrays problems](docs/006-first-five-array-problems.md) for the Data Structures and Algorithms course.
- [x] Confirm the [first five Arrays problems as the launch set](docs/018-first-release-agreements.md).
- [ ] Agree on the release authoring and import process and assign content review.
- [x] Choose [separate Docker services and self-hosted Judge0](docs/018-first-release-agreements.md).
- [ ] Confirm production hosting, domains, secrets management, and who owns frontend integration and deployment.
- [x] Record the [owner's student record access, retention, and deletion requirements](docs/018-first-release-agreements.md).
- [ ] Agree with the university on student data access, retention, and deletion, including submissions, hint records, and provider copies.

## Phase 1 · Core data and authentication (weeks 2–3)

- [x] Add Alembic migrations for courses, topics, problems, visible examples, users, and browser sessions.
- [x] Serve published courses and problems through the public catalog API, including difficulty, topic, starter code for both languages, and visible examples.
- [x] Verify Google ID tokens on the backend and identify users by their Google subject.
- [x] Issue expiring HTTP-only sessions, store session token hashes, restrict authentication writes to the configured browser origin, and add profile and logout routes.
- [x] Implement [username registration, password sign-in, and Google account password setup](README.md#username-and-password-sign-in). Reuse browser sessions and preserve Google user IDs.
- [ ] Configure recovery-email delivery, connect the frontend password forms, and verify both sign-in methods and account setup in the browser.
- [x] Configure the local Google OAuth web client and set `GOOGLE_CLIENT_ID` in the backend, as confirmed by the project owner.
- [x] Connect the frontend sign-in, profile, and logout flows.
- [x] Connect frontend course and problem browsing to the backend and load all five Arrays problems in local PostgreSQL.
- [ ] Approve and load reviewed course content for release.
- [x] Apply migrations to the local Docker PostgreSQL instance and verify that `GET /api/v1/courses` returns HTTP 200 for an empty catalog.
- [x] Verify public course list, problem list, and problem detail through the API and the local browser.
- [x] Verify API profile lookup, logout, and expired-session rejection against PostgreSQL using synthetic accounts.
- [ ] Verify Google sign-in, cookie handling, and logout in the browser with an authorized test account.

## Phase 2 · Judging (weeks 4–6)

- [x] Add separate private hidden-test storage and a PostgreSQL queue that distinguishes visible runs from full submissions.
- [x] Add authenticated `POST /api/v1/runs` for visible examples and `POST /api/v1/submissions` for visible and hidden cases.
- [x] Validate the problem, language, and source size, restrict writes to the frontend origin, and enforce per-user and global queue limits.
- [x] Add a server-side Judge0 adapter with explicit C and C++ language IDs, bounded polling, network disabled, and fixed CPU, wall time, memory, and file limits.
- [x] Add a separate worker process that claims queued work, drops source from the queue upon claim, compares output against server-side answers, and expires interrupted attempts without automatic replay.
- [x] Add owner-only `GET /api/v1/submissions/{attempt_id}` for both operation types. Return bounded visible stdout and aggregate hidden counts.
- [ ] Provision the self-hosted Judge0 instance and confirm the C and C++ compiler versions, active language IDs, execution limits, quotas, isolation, and retention.
- [x] Load visible examples and private cases for the five development problems through a transactional import.
- [ ] Review visible examples and hidden tests for release before loading them into the release database.
- [x] Connect Monaco and the frontend Run, Submit, polling, and result views. Render stdout as plain text.
- [x] Verify a C Run, a C++ full Submit, and a compile error through FastAPI, PostgreSQL, the standalone worker, and live Judge0 using synthetic development data.
- [x] Verify that Run sends only visible examples using a sample program that would fail on every private fixture.
- [ ] Verify runtime errors, timeouts, provider failures, and worker restarts on the selected instance. Done on public Judge0 CE with synthetic code (`tests/test_live_judge0.py`) and on the database queue (expired and interrupted attempts); repeat on the instance chosen for students.
- [x] Verify that a second account cannot retrieve another account's attempt and that the API exposes aggregate hidden results for the owner.
- [x] Verify [the browser judging lifecycle](docs/015-judge0-browser-lifecycle-verified.md) against real Judge0 with synthetic data. Observe queued, running, accepted, compile error, wrong answer, and expired attempts. Inspect browser payloads and routine logs for hidden case details, source, and credentials.

## Phase 3 · Progress, recommendations, and tutor (weeks 7–8)

- [x] Add `GET /api/v1/me/submissions` for own recent attempts and `GET /api/v1/me/progress` for solved problems, hint counts, and topic progress.
- [x] Add `GET /api/v1/me/recommendations` with simple topic and difficulty rules and a short explanation for each suggestion.
- [x] Connect frontend attempt history, course progress, and recommendations. Verify their API endpoints with local synthetic activity.
- [ ] Verify the frontend history, progress, and recommendations against live judging and hint activity.
- [x] Add `POST /api/v1/problems/{problem_id}/hints` and record only the user, problem, requested level, and time.
- [x] Wire the frontend to offer help after a failed attempt and wait for the student to request the next hint level.
- [x] Validate explicitly selected levels, cap request sizes and frequency, and return a reviewed hint or a level-specific fallback.
- [x] Load all three development hint levels for the five problems. Verify hint responses and the request limit on the first lab.
- [ ] Review authored hints for release and verify level selection from the signed-in frontend.
- [x] Validate local Qwen pilot replies and return a retry message without charging quota when generation fails.
- [ ] Build tutor context from approved problem guidance, current code, an optional student question, and safe feedback. Keep hidden cases, answers, proprietary solutions, secrets, and other students’ data out of model context.
- [x] Implement the Gemini adapter and verify a synthetic reply. Quota review is pending under GRA-30.
- [ ] Verify external training-data provenance, usage rights, privacy, quality, and evaluation splits. Obtain approval before any training on student submissions.
- [x] Prepare the [Qwen tutor evaluation service](docs/011-qwen-tutor-evaluation-service.md) using the pinned notebook tokenizer and exported system prompt.
- [x] Load Colab checkpoint 70 on a CUDA runtime and [verify a live Thai hint](docs/012-qwen-checkpoint-70-live-inference.md) using the notebook prompt and chat template.
- [ ] Evaluate hint quality across all levels and representative student scenarios. A repeatable harness and a first six-scenario run exist ([022](docs/022-qwen-hint-evaluation-harness.md)); human review and a larger reviewed scenario set are still needed.
- [x] Agree on [three Qwen hint levels for the local C++ pilot](docs/013-local-qwen-cpp-pilot.md) and integrate them with FastAPI.
- [ ] Review pilot hint quality and production hosting, privacy, and student integration readiness before release.

## Phase 4 · Integration and hardening (weeks 9–10)

- [ ] Verify the browser flow end to end across sign-in, course browsing, editing, visible runs, full submissions, hints, progress, and recommendations.
- [ ] Verify authentication, ownership, CSRF protections, input limits, hidden-test privacy, and judge isolation with realistic student workloads.
- [x] Set shared PostgreSQL-backed Google sign-in rate limits and verify the per-client limit across two API processes.
- [ ] Confirm provider budgets and concurrency limits, and configure safe monitoring for abuse and outages.
- [ ] Verify migrations, encrypted storage and transport, backups and restores, error handling, and logs that omit credentials, code, hidden data, and unnecessary personal information.
- [ ] Review accessibility and usability. Reserve time for integration fixes, especially OAuth configuration, judging quotas, and tutor readiness.

## Phase 5 · Release readiness (weeks 11–12)

- [ ] Set up production HTTPS, secret rotation, health monitoring, alerts, and deployment rollback.
- [ ] Confirm the university’s privacy and security review, data retention policy, and provider commitments.
- [ ] Review final course content, document support and incident procedures, and rehearse the release demo.
- [ ] Review which tutor models are ready for launch and keep any unverified model out of the release.
- [ ] Complete the release checks before inviting students.

## Later work

- [ ] Revisit broader course and language coverage, instructor authoring, and administrative tools after the first release.
- [ ] Consider Judge0 callbacks, provider token recovery, per-hidden-case internal diagnostics, and richer timing or memory feedback if the team needs them.
- [ ] Consider advanced recommendations, additional model routing, analytics, leaderboards, plagiarism detection, and collaborative editing after the MVP.

## What is needed to continue

- Password registration and setup need SMTP settings for delivery of recovery email codes. Live Google authentication requires an authorized test account and the matching frontend web client ID.
- The Judge0 smoke check used a public endpoint with synthetic data. Student judging requires an approved endpoint, configured language IDs and credentials where needed, and a running worker. Review the Arrays unit and its cases and hints before using them for release.
- Generated tutoring requires a selected model and budget, an approved policy for sending student code, and reviewed training sources and evaluation criteria.
- Release checks need approved hosting and domains, production database and provider arrangements, and the university's privacy and retention decisions.

The schedule assumes two people and roughly three months. If it slips, reduce course breadth or defer optional features while preserving isolation, hidden-test privacy, and authorization.
