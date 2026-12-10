# 009 - Password authentication backend

- Date: 2026-12-10
- Type: Milestone

## Summary

FastAPI now supports registration with a verified recovery email, username and password sign-in, and password setup for a signed-in Google user. All three flows use the existing browser session, and password setup preserves the original Google-linked user ID.

## Context

The planned authentication design called for both sign-in methods, Argon2id password hashes, and proof of recovery email ownership. Google account setup also requires a recent credential for the same Google subject, so the user keeps the account and progress they already have.

## Outcome / Next steps

Apply migration `0007_password_accounts` and set the SMTP environment values. The frontend can use the request formats in the [backend README](../README.md#username-and-password-sign-in). Configure delivery and verify the new forms and both sign-in methods in the browser.
