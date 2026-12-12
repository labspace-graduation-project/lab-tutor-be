# 022 - Judging and progress read platform v2

- Date: 2026-12-12
- Type: Decision

## Summary

Runs, submissions, the judging worker, attempt history, solved status and recommendations now use the v2 tables (`practice_attempts`, `attempt_check_results`, `activity_checkers`, `learner_unit_progress`) instead of `judging_attempts`. The HTTP responses are unchanged. Tutoring and the hint counts still use the legacy `hint_requests` table.

## Context

[017](017-platform-schema-v2-migration.md) said to reconcile newer legacy writes and verify the frontend contract before switching. [019](019-platform-v2-public-catalog.md) moved only the catalog. [021](021-publication-rule-and-hint-contract.md) made every route share the catalog's publication rule, which is why this step could reuse it.

## Outcome / Next steps

- Migration `0013_judging_v2_reconcile` imports legacy attempts missing from v2 (same mapping as 0010; repeat-safe) and fills `learner_unit_progress`. Run it, then deploy the API and worker together.
- The attempt ID is also its `client_request_id`, so the client sends nothing new. v2 requires the payload while an attempt is pending, so the source now stays in `submission_payload` until the terminal transition (before, the worker cleared it at claim). It is cleared on every finish, expiry and failure, for runs and submissions. Nothing keeps student source, as before.
- `source_sha256` is still set only for the C++ tutor pilot and cleared after 30 minutes.
- A judging failure or expiry is `failed`; any verdict is `completed` (`passed` or `needs_work`) with the verdict in `public_feedback.outcome_code`. The API maps these back to its existing status values. A passing full submission records `learner_unit_progress` completion in the same transaction. A run never does.
- Only revision 1 is served and judged, the same limit as the catalog.
- Cutover window (open): attempts the old API or worker writes between running 0013 and deploying the new code are not reconciled, because Alembic runs 0013 once. Either stop the old API and worker before migrating, or rerun `migrations/sql/0013_judging_v2_reconcile.sql` by hand after the deploy. It is repeat-safe.
- Grading source changed (open): grading reads `activity_checkers` and the revision's `public_content`, not `hidden_tests` and `visible_examples`. Edits to the legacy test tables after import no longer affect grading, and published checkers cannot be edited, so content changes need a new v2 revision. That authoring workflow is not decided.
- Open: legacy attempts still queued or running at cutover are imported as failed and read as `judging_error`; whether to drain the queue first is a launch decision. The legacy `judging_attempts` table is left in place, unwritten, until the project owner decides when to drop it.
- Not done: `audit_events` rows for judge status transitions, which the v2 design calls for.
- Not done: tutoring on v2 (`tutoring_sessions`, `tutoring_messages`, `code_hint_usage`). v2 code hints require a `request_id`, which only `feature/tutor-idempotent-quota` adds, so that work should follow it. Its migration is also numbered 0012 from `0011_platform_catalog`, so whichever branch merges second needs its `down_revision` updated. When tutoring moves, quota reads switch to `code_hint_usage`, so it needs a `hint_requests` to `code_hint_usage` reconcile at that point (0010 copied only slots charged by then).
