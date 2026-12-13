# 007 - Arrays unit loaded for frontend development

- Date: 2026-12-10
- Type: Milestone

## Summary

The development catalog contains all five agreed Arrays problems. The updated import added four problems to the existing local course and preserved the original maximum-value lab. A repeat import added zero rows.

## Context

The frontend already reads course and problem data from FastAPI. Extending the existing local seed gives it a populated Arrays unit with the same catalog, judging, and tutor contracts it uses for the first lab.

## Outcome / Next steps

Apply migrations and run `python -m app.seed_first_lab` to populate another local development database. The frontend can use the ordered catalog response and open each entry using its returned ID. Each problem includes both starter languages, two visible examples, three private development cases, and three progressive hints. Content and judging still need release review.
