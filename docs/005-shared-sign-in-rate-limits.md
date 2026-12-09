# 005 - Shared sign-in rate limits

- Date: 2026-12-09
- Type: Milestone

## Summary

Google sign-in now shares its existing limits across API processes using PostgreSQL. A local check sent 15 attempts through two API processes and confirmed that the next request received HTTP 429 with a retry interval.

## Context

Each process previously kept its own counters, so running multiple processes increased the effective limit. PostgreSQL is already required for sessions and can coordinate the checks across processes.

## Outcome / Next steps

Apply Alembic revision `0006_shared_login_limits` before running the updated API. Configure the trusted proxy addresses for the deployed environment and verify the rate limit there. Provider budgets and operational monitoring remain open.
