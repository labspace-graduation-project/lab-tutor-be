# 031 - Free Render and Neon staging

Date: 2026-12-13
Type: Decision

## Summary

Use one Render Free Python web service and a dedicated Neon Free PostgreSQL project for V1 staging. Vercel remains with the frontend team. This supersedes the separate worker and local seed tunnel steps in [030](030-v1-staging.md) for this sandbox only.

## Context

A standalone worker polls every second and would keep Neon active. In single-process mode the worker checks the queue at startup and after each committed enqueue, then sleeps when empty. It sends untrusted code only to the configured external judge. An interrupted running attempt can expire. Queued work resumes on startup subject to the queue deadline. Expect cold starts and free-tier limits. Do not increase the replica count or Uvicorn worker count in this mode.

## Outcome / Next steps

1. Use a dedicated empty Neon Free database in Singapore. In Connect choose a direct connection with pooling off. Keep the connection string private.
2. Create a Render Blueprint from this repository on the chore/v1-staging-checks branch using render.yaml. Verify a single free web service. Enter the direct Neon URI as DATABASE_URL only in Render. For a manual service, copy the build, start and environment settings from the Blueprint. Keep deploys manual.
3. Startup validates the Neon host and TLS settings, runs Alembic upgrade head, and seeds missing Arrays labs when STAGING_SEED_ARRAYS=true. Switch seeding off once verified. The standalone development seed retains its local-only guard.
4. Verify /health, /api/v1/courses and /api/v1/courses/{id}/problems with five Arrays labs. Set FRONTEND_ORIGIN to the exact Vercel HTTPS origin and coordinate a same-origin proxy or same-site domains for cookies. The Blueprint allows the supplied lab-tutor-fe-yoshi4489s-projects.vercel.app origin.
5. Judging stays unavailable until an HTTPS Judge0 endpoint and both language IDs are supplied. Use only synthetic data for public CE checks. Review isolation and retention before enabling student traffic. Set GOOGLE_CLIENT_ID for Google sign-in. Render Free blocks standard SMTP ports, so email needs an HTTPS integration. Chat remains separate pending review.
6. For rollback, suspend traffic and restore the previous compatible commit and environment, with seeding off. For schema incompatibility follow the snapshot procedure in 030. Never run pytest against the hosted database.

References include [Render Free limits](https://render.com/docs/free), [Blueprint settings](https://render.com/docs/blueprint-spec) and [Neon connection details](https://neon.com/docs/connect/connect-from-any-app).
