# 041 - Practice storage

- Date: 2026-12-14
- Type: Milestone

## Summary

[GRA-33](https://linear.app/graduate-project-ai-tutor/issue/GRA-33) adds [0013_practice](../migrations/versions/0013_practice.py) and its [PostgreSQL definitions](../migrations/sql/0013_practice.sql). No practice endpoints or private content are included.

## Context

The schema follows [decision 040](https://github.com/labspace-graduation-project/lab-tutor-be/blob/3ec734b/docs/040-learning-cycle.md) in PR #38. It keeps V1 activity separate. A missing skill status means not started. Unique indexes protect consent history, assessment obligations, first disclosure and replacement links. Application-level authorization, eligibility and settlement remain separate tasks.

## Outcome / Next steps

In Progress. Revision 0013_practice adds 17 empty practice tables, including ordered lessons, diagnostic evidence, consent history and replacement links. V1 tables stay unchanged. On disposable PostgreSQL 18 the upgrade from seeded 0012, downgrade and re-upgrade preserved five labs with no practice backfill. Fresh database suite passed 136 tests, 9 live tests skipped. No backend lint command configured. Review pending. Next steps are the private loader and admission checks.

A 2026-12-18 disposable PostgreSQL 18 rehearsal passed the fresh migration and a separate seeded upgrade from 0012. All five labs were preserved and practice skills remained empty. The baseline suite passed 136 tests with nine live Judge0 skips.

## February scope

[Decision 043](043-february-v2-agreement.md) reuses existing practice storage where it fits the Range Sum check, lesson and diagnostics, versioned consent and prepared hints in V1 `problem_hints`. Migration 0013 does not establish the dedicated study lifecycle. Define storage for private assignments, closure and follow-up timestamps, counted submissions, interruption and pilot withdrawal before treating it as supported. Check the [protocol](evaluation-plan.md). The platform catalog schema and migration are unchanged by this documentation.

## Repeatable upgrade check

```sh
TEST_DATABASE_URL=<disposable PostgreSQL> python -m pytest tests/test_migration_upgrade.py
```

The role needs permission to create databases. The test creates its own database and drops it afterwards. It also runs in the normal suite and in GitHub Actions, so a later migration is checked without editing the test.

1. Migrate to `0012_hint_replies`, seed the five Arrays labs, and add a synthetic student with a Run, an accepted Submit and a saved hint.
2. Upgrade to head. Every V1 row must be identical, new tables must be empty, and the API must still return the labs, both results, Progress and the hint.
3. Downgrade to `0012_hint_replies`. The V1 tables, columns and rows must match step 1.
4. Upgrade again and repeat the row and API checks.

**Downgrading deletes all practice records, including consent history.** The test adds one practice row to confirm this. Take a verified snapshot first and treat a downgrade as a last resort on any database with real students.

Result on 2026-12-26 with PostgreSQL 18: passed from 0012 to 0015, and again with [PR #50](https://github.com/labspace-graduation-project/lab-tutor-be/pull/50) merged locally to 0017. As a control, a deliberately harmful edit to 0015 that changed saved hints made it fail. Staging rollout is still unverified.
