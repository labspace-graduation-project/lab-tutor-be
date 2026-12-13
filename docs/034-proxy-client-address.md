# 034 - Client address behind the frontend route

- Date: 2026-12-13
- Type: Decision

## Summary

FastAPI counts sign-in attempts by the student's address when the frontend route proves itself with a shared secret.

## Context

The frontend calls the API through its own `/api/v1` route so the session cookie stays same-origin. The API then saw the route's address, so all students shared one limit of 15 requests per minute. A plain forwarded-address header can be faked by anyone who calls the API directly.

## Outcome / Next steps

The route sends `x-client-ip` with `x-proxy-secret`. The API uses the address only when the secret matches `PROXY_SECRET`, and falls back to the connection address otherwise. The global limit of 120 requests per minute is unchanged. Set the same random value in Vercel and Render, then deploy both.
