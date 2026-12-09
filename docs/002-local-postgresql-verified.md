# 002 - Local PostgreSQL verified

- Date: 2026-12-09
- Type: Milestone

## Summary

The local PostgreSQL 18 instance started through Docker Compose and reached Alembic revision `0005_record_timestamps`. FastAPI returned HTTP 200 with an empty list from `GET /api/v1/courses`, confirming that the catalog could query the database.

## Context

The Windows PostgreSQL service already uses port `5432`. We considered connecting to that service and chose Docker Compose for a repeatable local setup with its own credentials and a persistent volume. The Compose instance listens on `127.0.0.1:5433` so both services can run on the same machine.

## Outcome / Next steps

Use the Compose database for local development. Load reviewed course content, then verify that the frontend can browse published courses and problems. Production database hosting remains open.
