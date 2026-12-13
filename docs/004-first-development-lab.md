# 004 - First development lab published locally

- Date: 2026-12-09
- Type: Milestone

## Summary

The local development catalog now contains the Thai-language Data Structures and Algorithms course and its first lab on finding the maximum value in an array. The public API returned the course, lab, examples, and both starter languages from PostgreSQL. In Chrome, the public course and lab opened, the visible example appeared, and Monaco loaded the C++ starter.

## Context

The team agreed on the first course and problem in the frontend plan. The local catalog was empty, so the integrated frontend could reach the API but had no real lab to display. The development import uses the existing judge's standard input and output contract and provides a full-program starter for each language.

## Outcome / Next steps

Run `python -m app.seed_first_lab` after migrations to recreate the first lab on other local environments. The development import includes private cases and progressive hints. Review the content for release and verify both languages once the approved Judge0 instance is configured.
