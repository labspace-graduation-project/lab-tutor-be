# 030 - V1 staging and rollback

Date: 2026-12-13
Type: Milestone

## Summary

Local release rehearsal only. Staging remains pending. The frontend team manages Vercel. Judge0 hosting is undecided.

## Context

A disposable PostgreSQL 18 database reached Alembic head `0012_hint_replies`. The development seed imported five Arrays labs. Public CE accepted synthetic C17 and C++17 macro probes on IDs 103 and 105 and passed nine live checks including a queued submission. This verifies that endpoint only. The local Compose instance was offline and its cgroup v1 requirement differs from the local Docker engine (v2). Keep the privileged judging environment isolated from the API, database and secrets.

## Outcome / Next steps

### Deploy

1. Record the release SHA, previous working API and worker images, Alembic revision, secret versions and a restorable database snapshot. Use a dedicated staging database and synthetic accounts. Verify restore in isolation.
2. Build from the same commit for both processes using Python 3.12 and `python -m pip install -r requirements.txt`. Provide `DATABASE_URL` with the postgresql+psycopg driver and encrypted database transport. Use the secret manager and [.env.example](../.env.example) for names. Keep Qwen and chat off until reviewed.
3. Agree an exact HTTPS `FRONTEND_ORIGIN` with the frontend team. Use same-site HTTPS domains or a same-origin proxy because session cookies use SameSite=Lax. Set `SESSION_COOKIE_SECURE=true`. Register the web origin with Google and set the matching `GOOGLE_CLIENT_ID`. Configure SMTP host, port, TLS mode, verified sender and credentials. Do not log tokens, code, or request bodies.
4. Stop writes and drain workers. Run `python -m alembic current`, `python -m alembic upgrade head`, then compare current to `python -m alembic heads`. For the local-only seed use a verified secure loopback tunnel to the empty staging database with a temporary direct URL. Confirm the target and run `python -m app.seed_first_lab` twice. Expect five imports then zero. Restore the runtime URL. Review the development cases before release.
5. Configure both processes with the approved HTTPS Judge0 base URL, auth mode, credentials if required and distinct language IDs. Review retention, isolation, quotas and availability. Check /languages and run the live suite below on that instance. Avoid sending student code to the public demo.
6. Start `python -m uvicorn app.main:app --host 0.0.0.0 --port 8000` behind TLS and `python -m app.worker` separately with restart supervision. Reopen traffic after readiness checks.

### Verify

- Run `python -m pytest -q` using requirements-dev.txt on a clean runner. TEST_DATABASE_URL must point to a disposable database. Tests truncate it. Never use staging. For a keyless CE endpoint set LIVE_JUDGE0=1, LIVE_JUDGE0_URL, LIVE_JUDGE0_C_ID and LIVE_JUDGE0_CPP_ID explicitly and run `python -m pytest -q tests/test_live_judge0.py`. The live fixture does not load provider credentials.
- From the Vercel site check /health, /api/v1/courses and all five published labs. Verify credentialed requests, cookie persistence and rejection of another Origin.
- Use a controlled Gmail inbox. Register a password account, verify the email once, check replay rejection, link the same Google identity while signed in, sign out and sign back in with Google. Confirm the same profile. Request a reset, use its email link, verify old password and reused link fail and new password works.
- Run a synthetic solution in both languages. Check queued work completes and Run reports only visible cases. Submit a deliberately incomplete answer and check hidden results contain counts only. Check a compile error for cleaned diagnostics and another account for denied attempt access. After chat approval check history on two devices, retries and quota.
- Record SHA, time, provider versions and redacted outcomes. Block release on any failed check. Only open develop into main after owner sign-off.

### Roll back

Disable chat if implicated. Pause new attempts, drain active work and stop workers. Restore the previous application images and compatible settings together. Keep additive schema changes when backward compatible. For incompatible changes, freeze writes and restore the verified snapshot into a separate database, reconcile intervening writes with the owner, then switch both services together. Avoid blind downgrades or deleting seeded rows. Recheck migration state, catalog, login and one queued synthetic attempt before reopening traffic.
