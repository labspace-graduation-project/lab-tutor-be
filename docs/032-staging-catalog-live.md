# 032 - Staging catalog live

Date: 2026-12-13
Type: Milestone

## Summary

The [Render service](https://lab-tutor-staging.onrender.com/health) runs commit 0592433 from chore/v1-staging-checks with a dedicated Neon PostgreSQL 18 project. Both services use free plans in Singapore.

## Context

The Blueprint starts the API after migrations and the repeatable seed. A cold start took about a minute during verification. Keep the staging branch available until the Blueprint and service have been retargeted.

## Outcome / Next steps

- [Course 1](https://lab-tutor-staging.onrender.com/api/v1/courses/1/problems) returned all five titles matching the Thai seed. Each detail endpoint returned two visible examples. /health and /docs returned HTTP 200.
- The credentialed POST preflight for /api/v1/runs accepted https://lab-tutor-fe-yoshi4489s-projects.vercel.app and rejected an unrelated origin. Vercel redirected unauthenticated visitors to SSO. Verify frontend routing and SameSite cookies in a signed-in session.
- The staging branch excludes the pending chat PR. The embedded worker needs an approved Judge0 endpoint and language IDs before it starts. Verify a queued attempt, account linking and email delivery before release.
