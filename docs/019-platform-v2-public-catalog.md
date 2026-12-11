# 019 - Public catalog reads from platform v2

- Date: 2026-12-11
- Type: Milestone

## Summary

The three public DSA catalog endpoints read v2 paths, skills, units, and public revisions. They preserve the frontend response format, IDs, and pagination.

## Context

The [v2 schema migration](017-platform-schema-v2-migration.md) imported the existing DSA catalog. The current judge and tutor still use the legacy problem IDs and content. The catalog serves only eligible published first revisions during this transition so students see material the current worker can grade.

## Outcome / Next steps

- Apply migration `0011_platform_catalog` before deploying the API. It imports missing legacy catalog entries and preserves existing v2 revisions. New steps are appended in legacy order within each path.
- The local Arrays seeder fills both schemas in one transaction. The public endpoints read only the fields they return. Private judging cases stay in the checker configuration.
- PostgreSQL and HTTP smoke checks covered entries added after the original snapshot, repeated seeding, ordering, pagination, draft visibility, and the public/private test split.
- Move judging, tutoring, and progress to v2 before enabling new catalog revisions for student use.
