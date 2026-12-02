# Contributor and AI assistant instructions

## Project goal and boundaries

Build the backend for a university programming-lab website. The intended stack is FastAPI, PostgreSQL, Google OAuth, Judge0, and a model provider for progressive tutoring; the separate planned frontend uses Next.js and Monaco Editor. This repository currently contains only documentation. Treat all application capabilities as **planned** until source code proves they are implemented.

The project targets a first release in about three months for a two-person team. Required scope currently includes lab browsing, code submissions and judging, Google sign-in, saved progress, and AI hints. Keep the scope small and raise schedule risks early.

## Decisions and open questions

Current plan: recommend starting with managed Judge0 behind a backend adapter, subject to a production review of privacy, retention, quotas, language versions, and service guarantees. Gemini is being considered for hints. Gemma or Qwen Coder may be fine-tuned, but neither selection nor training/serving is confirmed. Hosting, exact model/provider, language/course scope, and student-data retention requirements remain open. Do not silently settle these choices or claim integrations work before they are implemented and verified.

## Working rules

- Inspect the repository and relevant files before changing anything. Preserve existing work and explain material changes.
- Keep commits small, focused, and easy to debug: each commit should represent one logical change, have a descriptive message, and be straightforward to review, revert, or bisect. Group related commits into deliberate batches, then push those batches separately after committing. Do not accumulate unrelated work into one large commit or send all work in one one-time push; push completed batches incrementally so each pushed change can be traced independently.
- Follow conventions that actually exist. If none exist, propose a small consistent structure and document it; do not claim a formatter, test runner, migration tool, or command exists until configured.
- Base docs and code on repository evidence. Distinguish implemented behavior, planned work, and open decisions.
- Validate IDs, language choices, source code, prompts, and all other input; impose sensible size and rate limits. Handle provider failures and malformed responses safely.
- Treat submitted code as untrusted. Send it only to the isolated judging service; never execute it inside the API process or expose hidden tests, expected outputs, Judge0 credentials, model keys, OAuth secrets, or session secrets to the frontend.
- Enforce ownership checks for student submissions, hints, and progress. Avoid logging source code, hidden test data, credentials, or unnecessary personal data.
- Give progressive AI hints that guide reasoning. Do not reveal a complete solution by default. Keep hidden tests and answer keys out of model context, treat generated content as untrusted, and provide a safe fallback if the model is unavailable.
- Do not add or run tests unless the user asks to test or verify implementation. When asked, run only checks that exist or clearly identify any new check added.

## Checks and documentation

No source code, test command, dependency manifest, migration, or check is present yet. Inspect for newly added project instructions before each implementation task. Update setup instructions and status claims when real code or integrations are added. The detailed proposed architecture and milestones are in `PLAN.md`; beginner setup/status notes are in `README.md`.
