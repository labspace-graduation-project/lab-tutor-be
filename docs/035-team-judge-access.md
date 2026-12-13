# 035 - Team accounts on the public judge

Date: 2026-12-13
Type: Decision

## Summary

Listed team accounts may use the public Judge0 CE endpoint on staging. Everyone else stays blocked. This is temporary and changes the synthetic-only rule in [033](033-judge0-staging.md).

## Context

The project owner asked for team testing before a private or managed judge is chosen. CE receives source code and input, and its retention is not confirmed for this project. Emails are verified by Google or by a mailed code before they are stored, so the list cannot be claimed by typing an address.

## Outcome / Next steps

- Set `JUDGE0_TEAM_EMAILS` on Render to the team's sign-in emails, separated by commas. Do not commit the addresses.
- Team members should submit only code without personal data.
- Clear the value to remove access. Before students use judging, choose a reviewed provider, then turn demo mode off.
