# 017 - Platform schema v2 migration

- Date: 2026-12-11
- Type: Milestone

## Summary

PostgreSQL now has migrations for the supplied v2 platform schema and a backfill of the existing DSA catalog and activity. The migration preserves existing authentication and IDs and keeps the DSA API on its existing tables during the transition.

## Context

V2 replaces the course and problem structure with subjects, learning paths, versioned units, and checker definitions. It also defines practice attempts, tutor history, progress, levels, badges, and audit events. The source is the [exported DBML](platform-schema-v2.dbml) from the [original diagram](https://dbdiagram.io/d/Ai-T-698d866bbd82f5fce27d8481).

## Outcome / Next steps

- `0009_platform_v2` creates the new tables and enums and adds the default learner level to existing users.
- `0010_platform_v2_backfill` maps courses to paths, topics to skills, and problems to revision 1 of coding units under the DSA subject. The migration copies visible examples into public content and hidden cases into private checker configuration. It preserves order and draft status and maps easy, medium, and hard to beginner, intermediate, and advanced.
- The backfill preserves attempt IDs, distinguishes judging infrastructure failures from student verdicts, and records the earliest accepted full submission as completion. Pending legacy attempts belong to the existing worker and appear as failed in the v2 snapshot to prevent replay. Previously charged Qwen slots are preserved. Authored hint history stays in its current table.
- Apply with `python -m alembic upgrade head`. Before switching the API and worker to v2, reconcile newer legacy writes and verify that the frontend contract still holds. The API continues to use the DSA tables for live catalog, judging, and tutoring. The down migration is disabled because dropping v2 tables could discard newer data.

The migration passed on a fresh schema and a populated legacy fixture. The local development database reached `0010_platform_v2_backfill` with one path, one skill, five units, ten visible examples, and fifteen private tests. The live course catalog response matched before and after the upgrade.
