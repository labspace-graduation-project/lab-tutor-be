# 018 - First release content, deployment, and student records

- Date: 2026-12-11
- Type: Agreement

## Summary

The project owner confirmed the original five Arrays problems for the first release and chose separate Docker services for the frontend, FastAPI, PostgreSQL, and Judge0. The owner requested staff-only administrative access to submissions and hint records, with indefinite retention unless an admin or teacher deletes them.

## Context

The [original Arrays agreement](006-first-five-array-problems.md) established the first five problems for development. The release scope now uses that set. The earlier plan proposed managed judging; the owner chose a self-hosted Judge0 deployment alongside the application services. The owner also offered their Google account for the local sign-in test.

## Outcome / Next steps

- Ship Array Maximum, First Occurrence, Reverse Array, Check Nondecreasing Order, and Range Sum Queries in the first release. Keep the release content and judging-case checks in the plan.
- Run the frontend, backend, and application PostgreSQL as distinct services. Deploy Judge0 with its own server and workers and keep the judging services separate from FastAPI. Confirm the production host, execution isolation, compiler versions, and language IDs before enabling student judging. [Docker Compose networking](https://docs.docker.com/compose/how-tos/networking) · [Judge0 service layout](https://github.com/judge0/judge0/blob/master/docker-compose.yml)
- Record indefinite retention as the owner's requested product policy. Restrict staff access and deletion to authorized admins and teachers. Define teacher access scope, audit deletion, and confirm university approval and handling of backups and provider copies before enabling the policy in production.
- Use the owner's approved Google account for a local browser test of sign-in, account setup, session handling, and logout. The owner can complete any interactive Google prompt using their own browser session.
