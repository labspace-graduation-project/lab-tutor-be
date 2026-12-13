# 021 - One publication rule and the code-hint contract tests

- Date: 2026-12-11
- Type: Decision

## Summary

A lab is published only when the public catalog says so. Runs, submissions, the judging worker, hint requests, progress and recommendations now use the same published-problem query as the catalog, so a withdrawn lab disappears from all of them together. Contract tests pin the code-hint endpoint's behavior.

## Context

[019](019-platform-v2-public-catalog.md) made the catalog require the platform v2 publication state (subject, path and revision `published_at`) as well as the legacy `published` flags. Judging, tutoring and progress still checked only the legacy flags, so a lab withdrawn on the v2 side vanished from the catalog but could still be run, submitted, hinted and recommended. The five Arrays labs from `app/seed_first_lab.py` satisfy the rule and stay visible.

`feature/tutor-idempotent-quota` (the planned `docs/020`, `request_id` replay) was not on `develop` when this was written, so the replay test skips itself until `HintSelection` has a `request_id` field. It passed when run against that branch's code. This entry uses 021 so it does not take 020.

## Outcome / Next steps

- `platform_catalog.PUBLISHED_PROBLEM_IDS` is the single rule. `repositories/catalog.py` and `repositories/progress.py` filter on it. A job already queued for a lab that is withdrawn ends as `judging_error`.
- Withdrawing a revision's `published_at` is blocked by a database trigger, so a revision cannot be withdrawn in place; withdraw at the problem, course, path or subject level.
- Tests: `tests/test_publication.py` (withdrawal at each level, other labs unaffected, Arrays seed visible) and `tests/test_hint_contract.py` (new hint, replay, provider failure 503 with no quota used, exhausted quota 429 without `Retry-After`).
- Open for the project owner: whether to move judging, tutoring and progress fully to v2 (019's next step), and the launch questions listed in the pull request.
