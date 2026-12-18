# 041 - Practice storage

- Date: 2026-12-14
- Type: Milestone

## Summary

[GRA-33](https://linear.app/graduate-project-ai-tutor/issue/GRA-33) adds [0013_practice](../migrations/versions/0013_practice.py) and its [PostgreSQL definitions](../migrations/sql/0013_practice.sql). No practice endpoints or private content are included.

## Context

The schema follows [decision 040](https://github.com/labspace-graduation-project/lab-tutor-be/blob/3ec734b/docs/040-learning-cycle.md) in PR #38. It keeps V1 activity separate. A missing skill status means not started. Unique indexes protect consent history, assessment obligations, first disclosure and replacement links. Application-level authorization, eligibility and settlement remain separate tasks.

## Outcome / Next steps

In Progress. Revision 0013_practice adds 17 empty practice tables, including ordered lessons, diagnostic evidence, consent history and replacement links. V1 tables stay unchanged. On disposable PostgreSQL 18 the upgrade from seeded 0012, downgrade and re-upgrade preserved five labs with no practice backfill. Fresh database suite passed 136 tests, 9 live tests skipped. No backend lint command configured. Review pending. Next steps are the private loader and admission checks.

On 2026-12-18, a second disposable PostgreSQL 18 rehearsal verified a fresh migration and a separate 0012-to-0013 upgrade. All five seeded labs were preserved and no practice skills were imported. The backend suite passed 136 tests, with nine live Judge0 tests skipped. Target-environment rollout and dedicated study storage remain unverified.
