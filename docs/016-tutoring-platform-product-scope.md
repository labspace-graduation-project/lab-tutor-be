# 016 - Tutoring platform product scope

Date: 2026-12-11
Type: Decision

## Summary

Clarify that the product's long-term direction is a multi-subject tutoring platform, while the current MVP and implemented backend remain focused on DSA programming labs in C and C++.

## Context

Students should choose subjects and learn through paths, lessons, practice activities, and projects. Subject activities may require different evaluation methods: test cases for DSA code, UI or behavior checks for Flutter projects, and suitable quizzes or rubrics for other subjects. The backend currently has DSA-specific catalog, judging, hint, progress, and recommendation behavior. Documentation must distinguish that evidence from the broader product direction.

## Outcome / Next steps

- Treat multi-subject activity support, Flutter evaluation, skill mastery levels, and milestone badges as future work until implemented and verified.
- Keep correctness decisions grounded in activity-appropriate tests or rubrics; an AI tutor is not the sole correctness judge.
- Protect student submissions, hidden tests, credentials, and model secrets.
- Preserve the DSA MVP and current API contracts while future activity types are still undecided.
- Continue to review production Judge0 selection, tutor provider/model and hosting, training-data rights and quality, reviewed course content, and student-data retention before release.
