# Contributor and AI assistant instructions

## Project goal and boundaries

Long-term direction: build a tutoring platform for multiple subjects, where students choose subjects and learn through paths, lessons, practice activities, and projects. A tutor should guide reasoning and learning from feedback without immediately giving away answers. This is not a school administration/class-management platform. Shared future capabilities may include subject/path catalogs, activity and project definitions, submissions and practice history, tutoring, progress, skill levels, milestone badges, and explainable recommendations. Subjects may need different evaluators (for example, tests for DSA code and UI/behavior checks for Flutter projects); correctness must come from suitable tests or rubrics, not AI alone. Current scope remains a university DSA programming lab. The intended stack is FastAPI, PostgreSQL, Google OAuth, Judge0, and model providers for progressive tutoring; the separate frontend uses Next.js and Monaco Editor. Treat any capability as implemented only when source code proves it.

The project targets a first release in about three months for a two-person team. The first release should focus on Data Structures and Algorithms course/problem pages, Monaco editing, visible-example runs, full-suite submissions and safe results, Google sign-in, on-demand hint levels, basic progress, and simple explainable recommendations. Keep the course/language scope small and raise schedule risks early.

## Decisions and open questions

The first Data Structures and Algorithms course supports C and C++. Published courses and problems are public. V2 follows decision 040 as revised by decision 042. The training data is planned to combine project-created material and external sources; source permissions, privacy, quality, and evaluation splits must be reviewed. General multi-subject activities, Flutter evaluation, skill mastery levels, and badges are future work unless source code proves otherwise. V2 (the practice loop: skill checks, micro-lessons, mistake detection, delayed review, test-out) is approved and planned; [docs/v2-requirements.md](docs/v2-requirements.md) is its single source of truth, and none of it is built until source code proves it. Use "V2" only for that product version. Keep V2 private assessment content (problems, marked tests, patterns, check and lesson answers) out of this public repository. Call the tables from migration 0009 the platform catalog schema, and prefix new V2 tables with `practice_`. Hosting, exact model/provider, compiler versions, course content, and production student-data retention requirements remain open (V2 pilot data is covered by R47 in docs/v2-requirements.md). Do not silently settle these choices or claim integrations work before they are implemented and verified.

## Working rules

- Inspect the repository and relevant files before changing anything. Preserve existing work and explain material changes.
- Follow conventions that actually exist. If none exist, propose a small consistent structure and document it; do not claim a formatter, test runner, migration tool, or command exists until configured.
- Base docs and code on repository evidence. Distinguish implemented behavior, planned work, and open decisions.
- Validate IDs, language choices, source code, prompts, and all other input; impose sensible size and rate limits. Handle provider failures and malformed responses safely.
- Treat submitted code as untrusted. Send it only to the isolated judging service; never execute it inside the API process or expose hidden tests, expected outputs, Judge0 credentials, model keys, OAuth secrets, or session secrets to the frontend.
- Enforce ownership checks for student submissions, hints, and progress. Avoid logging source code, hidden test data, credentials, or unnecessary personal data.
- Give progressive AI hints that guide reasoning. Do not reveal a complete solution by default. Keep hidden tests and answer keys out of model context, treat generated content as untrusted, and return a safe unavailable error in V2 if the chat model fails.
- Make hints explicitly student-triggered and level-based; after a failed submission, the UI may offer help but must not show a hint automatically. Never use hidden-test inputs or expected outputs as tutor context. Use simple topic/difficulty rules with a short explanation for initial recommendations; do not claim adaptive recommendations are implemented until they are.
- Keep visible-example runs separate from full submissions. A Run request must execute visible examples only; a Submit request may execute hidden tests through the isolated judging service, with hidden inputs and expected answers kept private.
- Before using external fine-tuning data, verify the source, usage rights, privacy constraints, quality, and evaluation split. Do not train on student submissions without an approved data policy.
- Run the project's configured tests and lint before opening a pull request. Add tests when the user asks or the repository requires them. State which checks are unavailable and identify any new checks.

## Engineering principles

- **Keep It Simple (KISS):** Prefer the most straightforward solution that meets the requirements.
- **Don't Repeat Yourself (DRY):** Reuse shared behavior when it has the same purpose and contract.
- **You Aren't Gonna Need It (YAGNI):** Implement the requirements in scope.
- **Maintainability first:** Make code easy to understand, modify, test and debug.
- **Minimal complexity:** Add abstractions, dependencies, classes and layers only when they clearly simplify current work.
- **Continuous improvement:** Review each completed change and refactor when a demonstrably better solution exists.
- **Readability over brevity:** Use shorter code only when it remains clear, correct and maintainable.
- **Controlled refactoring:** Keep improvements relevant to the task and preserve existing contracts.
- **Evidence-based completion:** Verify each acceptance criterion and record the evidence before marking a task Done.

## Mandatory task tracking

Follow this workflow in every session for every project task, regardless of size. It covers frontend, backend, AI model, database, documentation, and bug-fix work.

### Before starting

1. Review [PLAN.md](PLAN.md) and the [Linear project](https://linear.app/graduate-project-ai-tutor/project/ai-tutor-for-data-structures-and-algorithms-c-and-c-e28293bbc677) for current status, requirements, acceptance criteria, and dependencies.
2. Search both records for the same work and reuse the matching Linear issue. Create an issue with scope and acceptance criteria only after confirming that no match exists.
3. Set the issue to **In Progress** and record the issue link and matching status in `PLAN.md` before implementation.

### During the task

- Keep `PLAN.md` and Linear synchronized by updating both whenever the status, scope, dependencies, blockers, technical decisions, unresolved issues, or next steps change. Maintain one plan record per issue and update it in place.
- If Linear is unavailable or an update fails, record the failure, the issue link if known, and the pending changes in `PLAN.md`. Report the synchronization failure in the task handoff and keep the task open. When access returns, search again before creating any issue, reconcile the pending updates with the current Linear record, and confirm both records agree.

### Definition of Done

- Run relevant tests and perform a code review of the changes against the issue's acceptance criteria. Record results, including any failed or unavailable checks.
- Update `PLAN.md` with the work performed, implementation details, test and review results, remaining issues, and next steps.
- Update the same Linear issue with the change summary, test and review results, outstanding work, and the appropriate status. Verify that both records agree.
- Mark the task **Done** only after every acceptance criterion is satisfied and verified. Set and confirm **Done** in both records as part of closing the task. Keep incomplete, blocked, unverified, or unsynchronized work open and document what remains.

## V2 decisions (planned)

Follow [decision 040](docs/040-learning-cycle.md) as revised by [decision 042](docs/042-tutor-roles-and-evaluation.md). Never expose private assignments in public routes, URLs, search or API results. Enforce authorization on the backend. Never put assessment material into AI context or public fixtures.

**Diagnose → Learn → Guided Practice → Independent Assessment → Delayed Review → Adapt.** A valid first lab pass or test-out qualifies the student. Only an unseen, unassisted review verifies independence. Guided practice is dedicated and private. The practice switch preserves existing progress. All changes are planned, with V1 behavior unchanged when disabled.

Each skippable lesson targets 3–5 minutes and 2,500 Thai characters excluding code (soft guidance only). One objective, ≥1 worked example and one retrieval exercise. Split complex topics into ordered lessons. No timer or assessment solutions.

First valid lab acceptance or passed test-out starts configurable 72h default. Keep overdue available. Fixed 48h retry and one 72h provisional follow-up. Use unseen same-skill problems only. Keep original due date for invalid reviews, immediately available if due. Preserve void reasons, attempts and unique links. Wait when exhausted. Invalid qualifying evidence requires a valid replacement pass and fresh interval.

V2 hints are three prepared levels per lab and guided problem, with no model call and no AI quota. Discussion chat uses Gemini. Code help uses the fine-tuned main model (Qwen, Gemma or Llama, chosen by evaluation) on Modal, only after a recorded go decision. Chat shares 10 delivered AI replies per student and problem. Return 429 for an exhausted quota or 503 for unavailable or unreliable output, with no charge or advancement on error. Practice continues.

Evaluate with the advisor-approved plan in decision 042: fine-tune Qwen, Gemma and Llama, choose on validation, then compare base model, Lab Tutor and Lab Tutor without fine-tuning with simulated students on 50 buggy programs. The main metric is the percentage fixed without the AI giving the answer. Owners of tasks are provisional until the team splits the work. The second V2 skill is sorting.

Store student, type, version, accepted and withdrawn timestamps on backend. Current terms, privacy acknowledgement and research consent required for adults in pilot. Withdrawal of any required item stops pilot activity. AI training independent and optional, no training authorized by this change.

Use a provider-independent managed Judge0 CE adapter. Selection awaits owner approval after estimates, live checks and privacy review. Demo time shifts require explicit authorization in demo or test only. Adaptive timing is future work.

## Git workflow

- Reserve `main` for stable releases and `develop` for integration through pull requests. Never commit directly to or push directly to either branch.
- Before any feature, fix, or other change, fetch the latest `develop` and create a dedicated branch from it. Name it `type/short-description` in lowercase with hyphens, using a type such as `feature`, `fix`, `docs`, `refactor`, or `chore`. Keep unrelated work on separate branches.
- Make small, focused commits with clear messages, such as `feat: add login form validation`.
- After the configured tests and lint pass, push the work branch and open a pull request into `develop`. Use a short title and describe what changed, why, and how to test it. Link the related issue or documentation when available. Leave the pull request open for the project owner to review and share the branch name and pull request link in one line.
- Open a single release pull request from `develop` into `main` only after the project owner says the first version is ready. Wait for the owner to review it.

## Checks and documentation

Record significant decisions, agreements, milestones, changes of direction, and accepted trade-offs in a new `docs/NNN-short-name.md` file. Check `docs/` and use the next three-digit number with a lowercase, hyphen-separated name. Never reuse a number or overwrite an existing entry. Use `# NNN - Title`, a `YYYY-MM-DD` date, a type of `Decision`, `Agreement`, or `Milestone`, and sections titled `Summary`, `Context`, and `Outcome / Next steps`. Skip minor edits, small fixes, and routine progress. Tell the project owner the new filename in one line so they can confirm or correct it.

The FastAPI entry point is `app/main.py` and dependencies are declared in the root `requirements.txt`. Database migrations live in `migrations/`. Run `python -m pytest` after installing `requirements-dev.txt` (see `README.md`); no linter is configured. Inspect for newly added project instructions before each implementation task. Update setup instructions and status claims when real code or integrations are added. The detailed proposed architecture and milestones are in `PLAN.md`. Local setup and implementation status are in `README.md`.
