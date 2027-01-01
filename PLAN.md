# Implementation checklist

2026-12-28 · **Where the project is.** Everything built so far is merged into `develop`. "Merged" below means the code is in `develop` with passing checks. It does not mean the Linear issue is closed: Linear has had no connection since 2026-12-26, so every issue changed after that still needs its update.

**Works, tested with made-up content on the team laptop:** the Range Sum lab in C and C++, both study rounds with the three AI steps, our own Judge0, backup and restore, withdrawal, and the start file. The study is off by default and no real participant data exists.

**Still open**

| Who | What |
| --- | --- |
| Advisor | Consent texts, age rule, retention and backup rules ([GRA-48](https://linear.app/graduate-project-ai-tutor/issue/GRA-48)); protocol, pass marks and review rules ([GRA-42](https://linear.app/graduate-project-ai-tutor/issue/GRA-42)); the two study tasks and their order, and what follows an interrupted round ([GRA-14](https://linear.app/graduate-project-ai-tutor/issue/GRA-14)); final model and go decision ([GRA-30](https://linear.app/graduate-project-ai-tutor/issue/GRA-30)) |
| Team | Review the private Range Sum pack and load it with our own judge ([GRA-34](https://linear.app/graduate-project-ai-tutor/issue/GRA-34), [GRA-47](https://linear.app/graduate-project-ai-tutor/issue/GRA-47)); review the five Arrays labs and hints; check hint quality |
| Owner | Reconnect Linear; a USB drive and a separate Windows account for study days |
| Staging | Migrations 0013 to 0020, the practice switch and a full signed-in check ([GRA-24](https://linear.app/graduate-project-ai-tutor/issue/GRA-24), [GRA-33](https://linear.app/graduate-project-ai-tutor/issue/GRA-33)); a judge and email service for the public site ([GRA-5](https://linear.app/graduate-project-ai-tutor/issue/GRA-5)) |
| Later | Compare three-step hints from Qwen, Llama and Gemma after the advisor approves scoring ([GRA-9](https://linear.app/graduate-project-ai-tutor/issue/GRA-9)); sorting is stretch ([GRA-46](https://linear.app/graduate-project-ai-tutor/issue/GRA-46)) |

## Task tracking

Use the [mandatory workflow and Definition of Done](AGENTS.md#mandatory-task-tracking) for every project task. Track the issue link, status, implementation details, verification results, decisions, blockers, remaining work, and next steps here. Update the same record and its Linear issue together whenever those details change. Record pending Linear updates here if synchronization fails, and reconcile them before marking the task Done.

### [GRA-52](https://linear.app/graduate-project-ai-tutor/issue/GRA-52) — Codex command output guidance

Done. Added the RTK guide referenced by `AGENTS.md` and ignored local `.codex` configuration. Verified the tracked guide, its reference, the Git ignore rule and GitHub pytest on the tooling change. See [backend PR #49](https://github.com/labspace-graduation-project/lab-tutor-be/pull/49).

### [GRA-8](https://linear.app/graduate-project-ai-tutor/issue/GRA-8) — Hint levels and no-answer rules

Merged. [PR #44](https://github.com/labspace-graduation-project/lab-tutor-be/pull/44) merged the [prepared hint guidance](docs/prepared-hints.md). Added Thai examples and reasons for rejecting over-specific hints on `docs/thai-hint-examples`. Reviewed all three levels together against R11. The fictional exercise works for C and C++ and leaves the repair to the student. Table checks and `git diff --check` passed. PostgreSQL pytest ran with 153 passed and 9 opt-in live Judge0 tests skipped. No linter configured. Awaiting owner review.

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

2026-12-20 · Staging verification awaits owner-provided test access. Use the existing runbook for sign-in, judging, worker recovery and rollback. Check the database against the release being deployed if it includes V2 migrations.

**v1.0.0 released** (2026-12-13): [frontend](https://github.com/labspace-graduation-project/lab-tutor-fe/releases/tag/v1.0.0) and [backend](https://github.com/labspace-graduation-project/lab-tutor-be/releases/tag/v1.0.0). Demo release; real-student items stay open.

### GRA-23 — Hint API review

- **Status** — Merged. The project owner requested merge into `develop`. Merged as `a8e3a10`. Findings fixed on `fix/review-findings`: a fallback is saved under `request_id`, and history selects the latest row per level. Lower levels were already accepted, so gaps are a frontend fix (fe PR #15). `python -m pytest`: 110 passed, 7 live skipped. [Backend PR #18](https://github.com/labspace-graduation-project/lab-tutor-be/pull/18) · [Linear issue](https://linear.app/graduate-project-ai-tutor/issue/GRA-23/build-the-hint-api).
- **Review** — Persist a successful prepared fallback under the same client `request_id` without charging AI quota. Currently a lost response followed by a retry after recovery can replace the fallback with a new AI hint and consume quota. Handle legacy histories with gaps before enforcing progression: a stored level 3 lets levels 1–2 stay missing and leaves the companion UI with no next action. Select only the latest row per level in SQL so the history endpoint does not load all retained events.
- **Verification** — GitHub pytest passed. Reviewed retry and next-level behavior in frontend PR #15 and compared the backend behavior with the existing hint schema.

### GRA-7 — Compiler messages review

- **Status** — Merged. The project owner requested merge into `develop`. Merged as `760263d`. Findings fixed on `fix/review-findings`: paths with spaces are removed and echoed source lines are left as written. Recheck with the chosen provider. [Backend PR #20](https://github.com/labspace-graduation-project/lab-tutor-be/pull/20) · [Linear issue](https://linear.app/graduate-project-ai-tutor/issue/GRA-7/detect-and-locate-errors-in-student-code).
- **Review** — Extend compiler-path cleanup to handle absolute paths with spaces before returning diagnostics to students. The current regex leaves these paths intact. Add coverage for the missed path format and recheck against the chosen provider.
- **Verification** — GitHub pytest passed. A focused check against the reviewed sanitizer reproduced the cleanup gap using a synthetic absolute path.

### GRA-3 — Architecture review

- **Status** — Merged. The project owner requested merge into `develop`. Merged as `1e769dd`. Findings fixed on `fix/review-findings`. [Backend PR #21](https://github.com/labspace-graduation-project/lab-tutor-be/pull/21) · [Linear issue](https://linear.app/graduate-project-ai-tutor/issue/GRA-3/design-system-architecture-database-and-main-screens).
- **Review** — Clarify the provider data boundary: a full submission sends hidden stdin to Judge0, and expected outputs stay in the backend. The current server-side wording leaves the external transfer unclear. The hint-flow diagram should also distinguish saved AI reply text from prepared hints reconstructed from current content.
- **Verification** — GitHub pytest passed. Verified the architecture links and cross-checked the diagrams with the judging and hint request paths. GitHub Mermaid rendering was not checked.

The branch recording these reviews only changes this plan. Its configured `python -m pytest` run passed 104 tests and skipped seven opt-in live Judge0 tests. No linter is configured.

### GRA-30 — AI tutor chat

- 2026-12-26 · Merged on feature/progressive-code-help. Backend Job 1 uses a line-only provider and three separately requested Thai hint levels. Successful level 1 charges one slot for the whole set. Keep live model integration and student access gated.
  - Added `app/integrations/hint_steps.py` (which programs are supported, and the checked texts) and the line-only contract in `model_service/modal_tutor.py`. The provider read timeout was 5 s, shorter than one model answer; it now uses the full 30 s limit.
  - Replaced the two free-text endpoint tests, whose flow no longer exists, with tests for steps, charging, retries, 16 bad provider answers, unsupported programs, ownership and data sent to the provider. Test results are in the commit message. The model service has not been loaded or deployed.
  - An independent review found no double charge or cross-student access. Fixed: comments or dead code reaching the model through raw strings, digit separators, joined lines or preprocessor lines; hints about loops for names such as `formula`; loops without braces; paid steps expiring after 30 minutes; a provider 413 reported as retryable.
  - A second review (ChatGPT) led to three fixes: a display name split over several strings, `%:` directives, and `std::` removed inside strings. Not changed:
    - The catalog shows only revision 1 of a problem. If later revisions are enabled, look up paid hints by owner and problem, not by session.
    - Gemini discussion sent editor code and attempt feedback, against `docs/v2-api.md`. With practice enabled it now sends only the public problem, language and current question. A student can still paste code into the question.
    - The provider reader accepts duplicate JSON keys, but the line is still range-checked. `code-1` history never reached `develop`.
  - Measure before release: a cold model start can exceed the 30 s limit, so the first request may fail.
  - Open: Live use with real students. The study runner (PR #62) and accuracy on longer programs (PR #75) were done later. See `lab-ai/docs/backend-integration-plan.md`.
  - **Linear not synchronized:** its tools were unavailable in this session. Pending for GRA-30: the three points above, status Merged.

Merged. Scoped V1 redaction to student text, editor context and visible feedback. Preserve larger code literals and identifiers while redacting emails and standalone display names. The chat and hint regression suite passed 25 tests. The V2 model host, mode isolation, privacy review and release checks remain open.

- **Status** — Merged. Implemented opt-in Gemini chat, per-revision history, shared ten-reply quota, retries, rate limits and Thai reply checks. Reviewed ownership, visible feedback isolation and atomic charging. Fixed a test fixture for matching C diagnostics. Pytest passed 128 with seven live Judge0 tests skipped. Single and multi-turn synthetic Gemini probes passed. No lint command configured. The frontend panel and consent step are merged ([frontend PR #19](https://github.com/labspace-graduation-project/lab-tutor-fe/pull/19)). Chat was off on staging at the last check. Pending cross-device smoke, privacy and quota review and human evaluation of 20 prompts. Code checks cannot rule out prose solutions or all personal data. [Design](docs/028-tutor-chat-design.md) · [Linear issue](https://linear.app/graduate-project-ai-tutor/issue/GRA-30/build-the-ai-tutor-chat).
- **Fix before enabling** — Redaction runs over the whole model context. It replaces 9–13 digit numbers in problem examples and student code, and a short display name also matches inside words ("In" damages `int`). Reproduced with the redaction function on sample text.
- **Open** — Version 1: university students, free Gemini API. Check the free limits before real use; a version for everyone needs another provider for under-18s.

### Notes from 2026-12-20 on AI work

Kept as history. The model comparison, the model service and the three-step help came later.

2026-12-20 · Local verification for the AI work below and [GRA-11](https://linear.app/graduate-project-ai-tutor/issue/GRA-11). Four training workflow tests passed in lab-ai. The 22-row draft requires rights, execution and split review. FastAPI now gates C++ code help and uses matched Submit feedback. A Modal service and synthetic session runner are staged. 27 focused tests passed with disposable PostgreSQL and simulated providers. A validator missed a direct swap instruction in an initial test, now covered by regression. Live provider retention, selected adapter, adversarial testing, approved scoring and [GRA-42](https://linear.app/graduate-project-ai-tutor/issue/GRA-42) remain open. Student access and dependent pilot are no-go. See [verification notes](docs/code-help-verification.md).

[GRA-9](https://linear.app/graduate-project-ai-tutor/issue/GRA-9), [GRA-10](https://linear.app/graduate-project-ai-tutor/issue/GRA-10), [GRA-12](https://linear.app/graduate-project-ai-tutor/issue/GRA-12), [GRA-30](https://linear.app/graduate-project-ai-tutor/issue/GRA-30), [GRA-39](https://linear.app/graduate-project-ai-tutor/issue/GRA-39). GRA-9 added offline C++ metadata checks for provenance, duplicates, approval declarations and split boundaries on feature/training-registry-check. Reviewed strict student exclusion and duplicate fields. Local regression passed 307 tests with 10 skips before the strict boolean follow-up, then all 12 focused tests passed. Actual data approval and review remain open. GRA-12 reviewed token separation, pinned adapter files, line-only responses and failure handling with synthetic CPU tests on test/model-service-contract. Disposable PostgreSQL regression passed 326 tests with 10 opt-in skips. No linter configured. Model selection, GPU, retention and live verification remain open. Prepare sequential training and selection, private model serving and gated C++ help. Student access requires a recorded go.

2026-12-20 · GRA-30 development regression passed. Full Submit with the saved Llama rehearsal reply returned a safe 503 without persisting the leak or charging the reply quota. The safe retry passed. Verified 14 focused tests with disposable PostgreSQL and simulated provider HTTP. Live verification stays open. See [code-help verification](docs/code-help-verification.md).

GRA-30 and GRA-10 · The server reply check rejects a Thai arithmetic replacement and code member calls. All 18 code-help tests passed with disposable PostgreSQL and simulated provider HTTP. The matched development rerun is uploaded. Colab denied GPU allocation under its usage limit. GPU results, blinded review, and live serving verification remain open. Student access stays off. The development pass marks are separate from URMF approval.

### GRA-28 — Require PLAN.md and Linear synchronization for every task

- [Linear issue](https://linear.app/graduate-project-ai-tutor/issue/GRA-28/require-planmd-and-linear-synchronization-for-every-task)
- **Status** — Done.
- **Implementation** — Added the mandatory workflow and Definition of Done to [AGENTS.md](AGENTS.md), imported those instructions from [CLAUDE.md](CLAUDE.md), and linked the workflow from [README.md](README.md). Recorded the decision in [025](docs/025-linear-task-tracking.md).
- **Verification** — Reviewed the documentation against the issue's acceptance criteria and checked the local links and Git diff. `python -m pytest` passed 104 tests. Seven opt-in live Judge0 tests were skipped. No linter is configured.
- **Remaining work and next steps** — See [PR #19](https://github.com/labspace-graduation-project/lab-tutor-be/pull/19) for the review and merge into `develop`. The workflow applies to each subsequent task.

### [GRA-33](https://linear.app/graduate-project-ai-tutor/issue/GRA-33) — Practice storage

Merged. Revision 0013_practice adds 17 empty practice tables, including ordered lessons, diagnostic evidence, consent history and replacement links. V1 tables stay unchanged. On disposable PostgreSQL 18 the upgrade from seeded 0012, downgrade and re-upgrade preserved five labs with no practice backfill. Fresh database suite passed 136 tests, 9 live tests skipped. No backend lint command configured. Review pending. Next steps are the private loader and admission checks. See [041](docs/041-practice-storage.md).

Reverified on disposable PostgreSQL 18. Migration 0013 passed on a fresh database and on a separate 0012 database with five labs. The seeded upgrade retained all five labs and had zero practice skills. Target rollout and dedicated study storage remain open.

2026-12-20 · Merged. On disposable PostgreSQL 18, 153 tests passed and nine live Judge0 tests were excluded. A separate upgrade from `0012_hint_replies` to `0015_content_digest` preserved all five seeded problem rows and left zero practice skills. Verify staging during the V1.1 or V2 deployment if that release includes these migrations.

2026-12-26 · Merged · Branch `feature/practice-upgrade-check`. The manual rehearsal is now an [automated check](docs/041-practice-storage.md#repeatable-upgrade-check) of upgrade, downgrade and re-upgrade from seeded `0012_hint_replies`, comparing every V1 row and reading labs and judging history through the API. Passed to 0015 and, with PR #50 merged locally, to 0017. A planted harmful migration made it fail. Staging rollout remains open. Linear update pending: no Linear connection in this session.

### [GRA-35](https://linear.app/graduate-project-ai-tutor/issue/GRA-35) — Private C++ study access

Merged · fix/study-practice-isolation. GRA-35 and GRA-13 restrict regular judging, help, checks and lessons during each timed session. Reviewed participant locking, provider return checks, expiry, withdrawal and other accounts. Six focused tests passed. Full disposable PostgreSQL suite passed 368 with 10 opt-in skips. No configured linter. Hosted protocol verification remains open.

Merged · feature/study-admission · Migration 0016 stores server-assigned private task references and session times. Synthetic start, finish and status routes enforce ownership, adult verification, current consent and the follow-up window. Reviewed retries, expiry and missed windows. Migration rollback and re-upgrade passed. Task delivery, Run, Submit, slots and worker checks followed in PRs #60 and #65. Real participant approval remains pending. See the [study design](docs/private-study-backend.md).

2026-12-26 · Merged · Branch `feature/study-withdrawal-judging`, PR #50 merged, [PR #60](https://github.com/labspace-graduation-project/lab-tutor-be/pull/60) reviewed. Migration 0018 ties judging attempts to study sessions. [Withdrawal or an outdated notice](docs/private-study-backend.md#judging-after-consent-ends) cancels queued study work before the judge receives it and discards results already in flight. Tests with a fake judge cover both orders of the race between withdrawal and saving. Removing any of three safeguards made them fail. After review, consent is rechecked before every judge case, attempts are bound to their original notice versions, regular help ignores study attempts, and rollback of 0018 is refused while study attempts exist. The branch now includes `develop` for the merged code-help reader. Study access stays off by default. Study routes and result access followed in PR #65. Follow-up on fix/stop-deleted-attempts. Missing attempts now block dispatch after either removal policy. Reviewed withdrawal, stale notices, tutor isolation and downgrade. Disposable PostgreSQL passed 296 tests with 10 opt-in skips. No linter configured.

2026-12-27 · Merged · Branch `feature/study-start`. Added [one start file](docs/code-help-verification.md#one-start-file) for practice rounds on the study laptop, with demo notices and made-up participants only. Both rounds ran for their full 30 minutes on 2026-12-28. Linear not synchronized: its tools were unavailable.

2026-12-27 · Merged · Branch `feature/local-judge`. Added a [private judge](docs/code-help-verification.md#private-judge-on-the-same-computer) for the study laptop. All live judge tests passed, including hostile programs, and one [full rehearsal](docs/code-help-verification.md#full-rehearsal) ran with synthetic data, the real judge and the real model. `CODE_HELP_GO` stays false. Linear not synchronized: its tools were unavailable.

2026-12-27 · Merged · Branch `feature/local-tutor` (backend and frontend). The owner chose to run the study on the team laptop, one participant at a time, instead of a paid GPU host. Added a [local model service](docs/code-help-verification.md#running-on-one-computer) reachable only from the same computer, and raised the hint wait from 30 to 60 seconds because one hint took up to 42 seconds there. Tested the service with the real adapter through the backend client, not through the whole site. `CODE_HELP_GO` stays false. The private judge followed in PR #79. Linear not synchronized: its tools were unavailable.

2026-12-27 · Merged · Branch `feature/longer-programs`. AI code help accepts up to 20 lines in `main` instead of nine, after [offline tests](docs/code-help-verification.md#offline-accuracy-of-the-qwen-adapter). `CODE_HELP_GO` stays false. No live model run. Linear not updated.

2026-12-26 · Merged · Branch `feature/study-judging-routes`. Migration 0019 and four [study routes](docs/private-study-backend.md#study-routes) deliver the private task, Run, Submit and results with five judged submissions per session. Synthetic tasks and a fake judge only. The study stays off by default. `python -m app.study_task` imports a private task after checking it on a private judge. Study code help is available in the initial session only and stays behind `CODE_HELP_GO`. `python -m scripts.study_session` assigns participants and records outages, and `python -m scripts.study_report` prints pilot totals. The frontend page is at `/study`. Open: the rule for rescheduling an interrupted session, the approved task pair and session limit. Linear was not connected, so the issue is not updated.

### [GRA-48](https://linear.app/graduate-project-ai-tutor/issue/GRA-48) — Pilot consent

Merged · fix/private-study-judge blocks the public Judge0 CE host during study admission and per-case worker dispatch. Reviewed different API and worker settings, restored submission slots and both import guards. PostgreSQL regression passed 359 tests with 10 skips, plus three new focused tests separately. No linter configured. Provider approval and retention verification remain open.

Merged · PR #50 follow-up · Migration 0017 backfills recorded grant and withdrawal keys and stores duplicate request receipts under the participant lock. Replaying a duplicate grant after withdrawal now preserves history. Changed targets return 409. Keys never recorded by the older build cannot be recovered. Reviewed the original failure and withdrawal retries. Disposable PostgreSQL passed 161 tests with nine live skips. No linter configured. Reopen for review.

Merged · feature/study-admission · Added versioned grants and owner-only withdrawal available with practice disabled. Reviewed refresh and permanent exclusion after withdrawal. Pending dispatch cancellation, in-flight suppression, retention and deletion rehearsal, provider reviews and approvals.

### [GRA-5](https://linear.app/graduate-project-ai-tutor/issue/GRA-5) and [GRA-13](https://linear.app/graduate-project-ai-tutor/issue/GRA-13) — Synthetic judge rehearsal

Merged. Two Luna student personas completed the C and C++ regular practice paths against public Judge0 through the local API and worker. Each completed an optional activity, saw a safe diagnosis on Submit, used an authored hint, and recorded an accepted submission in V1 Progress. The rehearsal sent synthetic code and cases only. See [measured requests and February sizing](docs/judge0-trial.md#february-sizing-and-synthetic-rehearsal). Approved provider capacity, reviewed private content and dedicated study behavior remain pending.

- **GRA-5** · 2026-12-20. The owner is looking for a free provider. The [official Judge0 pricing page](https://judge0.com/#pricing) lists paid shared cloud plans and Judge0 also offers self-hosting. A free managed plan with suitable quotas and data terms remains unverified. Team approval remains open.
- **GRA-14** · 2026-12-28 · Branch `feature/real-study-start`. The start file has a [real-study mode](docs/study-day.md#the-real-study) that stays closed until every approved file is in place. No approved file exists. It reads consent texts from outside this repository and never mixes practice and real data. Order of the two tasks is an open advisor question. **Linear not synchronized:** no connection in this session.
- **GRA-13, GRA-34, GRA-40, GRA-43** · 2026-12-28. The Range Sum lab passed in a real browser in C and C++ against the API, PostgreSQL and our own Judge0, with a **made-up** lesson pack: check, lesson, Run, Submit with both diagnoses, the lesson opened from a diagnosis, three prepared hints, a compile error, acceptance, Progress, recommendations and a reload. No reply held the diagnostic test data. An endless loop showed a time limit after 45 s, and a judge that died showed a system error, not a wrong answer. One worker judges one submission at a time, about 11 s for this lab, so a class would wait in line. The private lessons were not opened. Not tested on staging.
- **GRA-5** · 2026-12-28 · Branch `docs/study-day`. The owner chose a private Judge0 on the study laptop, so no provider is needed for the pilot. [Checked](docs/judge0-trial.md#own-judge-on-the-study-laptop), and fixed the script so it ends when one part dies. Team approval for real participants remains open. **Linear not synchronized:** no connection in this session.
- **GRA-13** · 2026-12-28 · Same branch. Added a [study-day guide](docs/study-day.md) for practice rounds. Eight made-up participants completed both rounds on the laptop, one with a full 30-minute first round. Advisor approval, real tasks and a separate Windows account remain open.
- **GRA-13** · 2026-12-20. The [proposal's verification cases](docs/private-study-backend.md#verification-and-open-inputs) cover the dedicated study lifecycle. The owner indicated the advisor details are approved and will provide them. The implementation exists and passed with synthetic data. The approved protocol is still needed. Hosted verification awaits staging access. 2027-01-01 · In Progress. On `test/study-polling-isolation`, reviewed coverage of the polling guard from [PR #72](https://github.com/labspace-graduation-project/lab-tutor-be/pull/72) on `develop` (`943da5f`). One synthetic submission completes during the initial session. Polling returns HTTP 423 without output during both timed phases, and HTTP 200 with the same output after each Finish. The focused test passed with the guard and failed with HTTP 200 when the guard was disabled in the test process. The full disposable PostgreSQL 18 suite passed 440 tests with 15 opt-in skips. No linter is configured. Review and GitHub Actions results are recorded in [PR #87](https://github.com/labspace-graduation-project/lab-tutor-be/pull/87).

### [GRA-48](https://linear.app/graduate-project-ai-tutor/issue/GRA-48) — Participant data removal rehearsal

Merged on test/study-removal-coverage. Preview and apply now count study links and saved hint rows. Reviewed cascaded removal of request digests and partially revealed steps under both policies, preserving the control account. Disposable PostgreSQL passed 11 focused tests and 385 full-suite tests with 10 opt-in skips. No configured linter. Staging and retention approvals remain open.

2026-12-28 · Merged · Branch `feature/study-backup`. The practice start file now keeps [one backup file](docs/code-help-verification.md#backup-and-restore) and can restore it. Rehearsed with practice data: loss of the database, sign-in after restore, a last backup on Ctrl+C and removal of withdrawn data from the next backup. Added a report test for a round that ran out of time. Open: a USB drive, who keeps it and for how long. **Linear not synchronized:** no connection in this session.

2026-12-26 · Merged · Branch `feature/pilot-data-deletion`. Added an inventory and [draft procedure](docs/pilot-data-removal.md) with a preview-first command. The rehearsal compared every row on disposable PostgreSQL 18. Only the synthetic participant changed and all control rows were untouched. After review, removal always deletes the account ID, so requests in progress cannot restore an email or add data. Reset codes of other accounts sharing the address are kept. Eleven tests passed. Open approvals cover consent retention, the retention period, rejoining after removal, backups and provider copies. The backend does not delete Judge0 submissions or keep their tokens. Staging verification remains. Linear update pending: no Linear connection in this session.

## V2 plan

[GRA-32](https://linear.app/graduate-project-ai-tutor/issue/GRA-32) | **In Progress** | Branch `docs/february-v2-agreement`. This change synchronizes the confirmed scope and protocol. Implementation and advisor approvals remain open.

See [Decision 043](docs/043-february-v2-agreement.md). Release the Thai Range Sum practice path for C and C++, with optional check and micro-lesson, three prepared hints, Submit diagnostics and V1 Progress. Sorting is stretch. Only approved C++ code help may run. Keep the C++ study separate from regular practice and reuse the editor and judge.

| Milestone | Proposed target | Exit criterion |
| --- | --- | --- |
| V2-A. Foundations | 2026-12-27 | Verify practice storage, validate Range Sum materials and private task access, size managed Judge0 and rehearse evaluation infrastructure |
| V2-B. Range Sum practice | 2027-01-10 | Verify the regular C and C++ lab flow with prepared hints, optional check and lesson, and safe Submit diagnostics |
| V2-C. Research preparation | 2027-01-17 | Prepare private study tasks, define admission and session contracts, validate scoring harness on development cases and prepare the advisor protocol |
| V2-D. Integration readiness | 2027-01-31 | Verify the study flow, provider boundaries and research integration against rehearsal cases. Sorting may start only if required work is on track |
| V2-E. Evaluation, pilot and report | 2027-02-28 | Complete A/B/C, record C++ code-help go/no-go, run the approved pilot if go, and report results and limitations |

| Work | Tracking and dependencies |
| --- | --- |
| Storage and private access | [GRA-33](https://linear.app/graduate-project-ai-tutor/issue/GRA-33) has merged migration 0013. Staging rollout is unverified. [GRA-35](https://linear.app/graduate-project-ai-tutor/issue/GRA-35) and [GRA-47](https://linear.app/graduate-project-ai-tutor/issue/GRA-47) cover private study admission and content validation. |
| Range Sum | [GRA-34](https://linear.app/graduate-project-ai-tutor/issue/GRA-34), [GRA-36](https://linear.app/graduate-project-ai-tutor/issue/GRA-36), [GRA-37](https://linear.app/graduate-project-ai-tutor/issue/GRA-37) and [GRA-41](https://linear.app/graduate-project-ai-tutor/issue/GRA-41) supply the content, check, lesson, Submit diagnoses and hints. [GRA-40](https://linear.app/graduate-project-ai-tutor/issue/GRA-40) integrates check and lesson into the lab. [GRA-43](https://linear.app/graduate-project-ai-tutor/issue/GRA-43) integrates diagnoses and the study workspace. Current frontend branch evidence uses fixtures. |
| Research and code help | [GRA-9](https://linear.app/graduate-project-ai-tutor/issue/GRA-9), [GRA-10](https://linear.app/graduate-project-ai-tutor/issue/GRA-10), [GRA-11](https://linear.app/graduate-project-ai-tutor/issue/GRA-11) and [GRA-12](https://linear.app/graduate-project-ai-tutor/issue/GRA-12) supply datasets, model selection, evaluation harness and hosting. [GRA-30](https://linear.app/graduate-project-ai-tutor/issue/GRA-30) and [GRA-39](https://linear.app/graduate-project-ai-tutor/issue/GRA-39) cover safe model context. The advisor approves scoring criteria before [GRA-42](https://linear.app/graduate-project-ai-tutor/issue/GRA-42) opens held-out cases. |
| Study and approvals | [GRA-14](https://linear.app/graduate-project-ai-tutor/issue/GRA-14) covers the two private sessions and recruitment. Its recruitment gate depends on [GRA-5](https://linear.app/graduate-project-ai-tutor/issue/GRA-5), [GRA-13](https://linear.app/graduate-project-ai-tutor/issue/GRA-13), [GRA-42](https://linear.app/graduate-project-ai-tutor/issue/GRA-42), [GRA-48](https://linear.app/graduate-project-ai-tutor/issue/GRA-48) and [GRA-50](https://linear.app/graduate-project-ai-tutor/issue/GRA-50). Prepare the workflow, rehearse timing and seek advisor approval before recruitment. [GRA-15](https://linear.app/graduate-project-ai-tutor/issue/GRA-15) reports study and pilot outcomes or the recorded no-go. GRA-48 remains Merged. Reviewed six C/C++ log checks in `tests/test_judging_logs.py` covering wrong answers, judge timeouts and failed writes. Local API, SQLAlchemy and worker logs excluded synthetic source, hidden data and session tokens. Disabling SQL parameter hiding in isolation triggered the expected failure. PostgreSQL suite passed 159 tests with 9 live skips. No linter configured. [PR #54](https://github.com/labspace-graduation-project/lab-tutor-be/pull/54) review found no blockers in the local regression coverage. Pending deployed log checks, provider reviews, retention and deletion rehearsal, consent and recruitment gates. |
| Stretch and deferred | [GRA-46](https://linear.app/graduate-project-ai-tutor/issue/GRA-46) is sorting stretch. [GRA-38](https://linear.app/graduate-project-ai-tutor/issue/GRA-38), [GRA-44](https://linear.app/graduate-project-ai-tutor/issue/GRA-44), [GRA-45](https://linear.app/graduate-project-ai-tutor/issue/GRA-45), [GRA-49](https://linear.app/graduate-project-ai-tutor/issue/GRA-49) and deferred portions of GRA-36/40/41/43/47 remain future work, outside February release and pilot gates. |

Verification for this documentation change: 149 repository links and anchors passed across both repositories. Frontend lint, typecheck and production build passed. Backend pytest reported 44 passed and 101 skipped, including database and live Judge0 checks. This verifies the documentation change and the available baseline checks. Dedicated study API, migrations, live study behavior and advisor approvals remain outside this change.

Open approvals and design work include the scored protocol and numerical thresholds, provider and retention decisions, the advisor-approved pilot protocol and task pair, and a rehearsed session limit. The dedicated study API and storage are merged. February dates other than the submission deadline are planning targets. Owner assignments remain provisional.

### [GRA-36](https://linear.app/graduate-project-ai-tutor/issue/GRA-36) — Range Sum check and micro-lesson API

Merged · feature/study-admission · Verified synthetic lesson retries across owners, answer privacy and conflicting request IDs across activities. Reviewed first-answer semantics and the per-user receipts from migration 0014. Reviewed content and frontend acceptance remain open.

2026-12-26 · Merged · Branch `feature/range-sum-proxy-check`. An opt-in test drives the [Range Sum API through the real Next.js proxy](docs/range-sum-proxy-check.md) with a synthetic pack and local password accounts. Discovery, first-answer grading, retries, diagnosis and lesson completion passed for C and C++. Guests wrote nothing and no response held an answer key. No backend gap was found. Reviewed content, the browser page and staging remain open. Linear update pending: no Linear connection in this session.

### [GRA-11](https://linear.app/graduate-project-ai-tutor/issue/GRA-11) — Evaluation development rehearsal

Merged on feature/development-session-runner. Verified synthetic A/B/C sessions with the current first-hint contract and blinded review export. Reviewed manifest isolation, one-time bug verification, the five-submission cap and unchecked replies. Four focused tests passed, full PostgreSQL suite passed 330 with 10 skips. No linter configured. Live simulation, approval of hint policy and human scoring remain open.

2026-12-26 · Merged · Branch `feature/blinded-leakage-review`. Added an offline [blinded leakage review export](docs/leakage-review-export.md) covering every flagged or unchecked reply and a reproducible sample of cleared replies. Arm and model labels stay in a separate private key. After review, packet text is unchanged and explicit model or arm names stop the export until a coordinator checks them. Nine tests passed on synthetic development replies. Sample size, seed, stratification, reviewer count and disagreement rules need advisor approval. The held-out set is unopened. Linear update pending: no Linear connection in this session.

2026-12-27 · Merged · Branch `feature/study-notices`. The consent API returns the [full notice texts](docs/private-study-backend.md#notice-texts), and withdrawal now [deletes the study results](docs/private-study-backend.md#judging-after-consent-ends). Demo texts only. The real texts and the deletion rule need advisor approval. The study stays off. Linear not updated.

2026-12-27 · Merged · Branch `feature/leakage-review-agreement`. Added an offline [comparison of two completed leakage reviews](docs/leakage-review-export.md#comparing-two-reviews). It reports the 2x2 counts, percent agreement and Cohen's kappa, and writes disagreements without either answer for a third person. Tested with synthetic data only. No review has been run. The reviewer count and the rule for settling disagreements need advisor approval. Linear not updated.

Merged. Added the [offline planner](docs/urmf-rehearsal.md) and split-overlap validation. Four targeted tests passed. A one-case synthetic CLI run scheduled 36 sessions and at most 180 submissions. No provider call or held-out contents used. Private cases, simulated prompts and advisor-approved scoring remain open.

Full backend regression on disposable PostgreSQL 18: **145 passed, 9 opt-in live Judge0 tests skipped**. No backend linter configured. Review the five-task batch in [backend PR #44](https://github.com/labspace-graduation-project/lab-tutor-be/pull/44) after the February agreement review in [PR #43](https://github.com/labspace-graduation-project/lab-tutor-be/pull/43).

### Range Sum implementation

2026-12-26 · Merged · Branch `fix/content-import-checks`. Kept the useful parts of PRs #51 and #52: bounded program reads before the judge is called, duplicate label checks, safe concurrent installs, a late-result guard on the actual clock, discussion isolation, C and C++ progress tests and the defense guide. Their old code-help adapter, model service and session runner were replaced on `develop` and are not included. GRA-11 now rehearses the first hint offline. Linear was not connected, so the issues are not updated.

Merged · feature/study-admission · Verified [GRA-41](https://linear.app/graduate-project-ai-tutor/issue/GRA-41) empty hint history, owner isolation, ordering and quota preservation. Reviewed [GRA-37](https://linear.app/graduate-project-ai-tutor/issue/GRA-37) C and C++ responses for owner-only labels, flag-off suppression, hidden data exclusion and zero Run detections. Private study tasks were added in PR #65.

Across GRA-35, GRA-48, GRA-36, GRA-41 and GRA-37, 18 focused tests passed on disposable PostgreSQL 18 with synthetic data. Final regression passed 160 tests with nine live Judge0 checks skipped. TestClient reported cookie deprecations. Git whitespace checks passed. No backend linter is configured.

2026-12-26 · [PR #50](https://github.com/labspace-graduation-project/lab-tutor-be/pull/50) initially closed, then merged after the receipt fix. GitHub pytest passed at 33426bd. A PostgreSQL review check reproduced a GRA-48 defect. Retrying a previously deduplicated grant after withdrawal created an active consent record. The pilot remained blocked. Track every successful consent request ID, verify replay and conflict behavior, and reopen for review. The fix is in the merged version.

Merged on feature/range-sum-practice. [GRA-47](https://linear.app/graduate-project-ai-tutor/issue/GRA-47) validates the private pack for [GRA-34](https://linear.app/graduate-project-ai-tutor/issue/GRA-34). [GRA-37](https://linear.app/graduate-project-ai-tutor/issue/GRA-37) adds full-submit diagnoses and [GRA-41](https://linear.app/graduate-project-ai-tutor/issue/GRA-41) enforces authored practice hints. [GRA-40](https://linear.app/graduate-project-ai-tutor/issue/GRA-40) connects the existing frontend activities to the lab. Study admission remains separate. GRA-47 has a transactional importer with isolated program verification and a content digest for safe retries. The synthetic PostgreSQL import test passed, including rejection of incorrect mutations. On 2026-12-28 a made-up pack passed on our own Judge0. The real pack is not loaded yet.

GRA-34 has a local private Thai pack with two checks, one worked lesson, two distinct marked probes and C/C++ verification programs. Structure and pattern separation passed. Human review and approved isolated execution remain pending. GRA-37 classifies marked cases inside Submit and saves evidence with the verdict. The API returns only detected labels and lesson availability to the owner. The judging and diagnosis suites passed 25 tests. Study-specific disclosure remains gated on the separate study lifecycle.

GRA-41 uses only authored hint text in practice, preserves the delivered wording in history and retries, and keeps the Qwen pilot disabled there. The hint, quota and practice suite passed 22 tests. Dedicated study access was added in PRs #50 and #65. Full regression on disposable PostgreSQL 18 passed 153 tests with nine opt-in live Judge0 skips. [Frontend PR #36](https://github.com/labspace-graduation-project/lab-tutor-fe/pull/36) passed typecheck, lint and build. Edge passed the 320 px keyboard, check retry, lesson completion, skip and capability tests with synthetic API responses. Live acceptance with reviewed private content remains pending.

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
- [x] For the study laptop only ([evidence](docs/judge0-trial.md#own-judge-on-the-study-laptop)); a judge for the public site stays open. Provision the self-hosted Judge0 instance and confirm the C and C++ compiler versions, active language IDs, execution limits, quotas, isolation, and retention.
- [x] Load visible examples and private cases for the five development problems through a transactional import.
- [ ] Review visible examples and hidden tests for release before loading them into the release database.
- [x] Connect Monaco and the frontend Run, Submit, polling, and result views. Render stdout as plain text.
- [x] Verify a C Run, a C++ full Submit, and a compile error through FastAPI, PostgreSQL, the standalone worker, and live Judge0 using synthetic development data.
- [x] Verify that Run sends only visible examples using a sample program that would fail on every private fixture.
- [ ] Verify runtime errors, timeouts, provider failures, and worker restarts on the selected instance. Done on public Judge0 CE with synthetic code (`tests/test_live_judge0.py`) and on the database queue (expired and interrupted attempts); repeat on the instance chosen for students. Repeated on the study laptop on 2026-12-28 except a worker restart during judging.
- [x] Verify that a second account cannot retrieve another account's attempt and that the API exposes aggregate hidden results for the owner.
- [x] Verify [the browser judging lifecycle](docs/015-judge0-browser-lifecycle-verified.md) against real Judge0 with synthetic data. Observe queued, running, accepted, compile error, wrong answer, and expired attempts. Inspect browser payloads and routine logs for hidden case details, source, and credentials.

## Phase 3 · Progress, recommendations, and tutor (weeks 7–8)

- [x] Add `GET /api/v1/me/submissions` for own recent attempts and `GET /api/v1/me/progress` for solved problems, hint counts, and topic progress.
- [x] Add `GET /api/v1/me/recommendations` with simple topic and difficulty rules and a short explanation for each suggestion.
- [x] Connect frontend attempt history, course progress, and recommendations. Verify their API endpoints with local synthetic activity.
- [x] Verify the frontend history, progress, and recommendations against live judging and hint activity. Done on 2026-12-28 on the laptop with our own Judge0, not on staging.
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

- [ ] Verify the browser flow end to end across sign-in, course browsing, editing, visible runs, full submissions, hints, progress, and recommendations. Passed on the laptop with a password account on 2026-12-28; staging and Google sign-in remain.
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
