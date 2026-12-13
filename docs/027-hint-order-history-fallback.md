# 027 - Hint order, saved history and fallback on AI failure

- Date: 2026-12-13
- Type: Decision

## Summary

The project owner decided that hint history is saved on the server, and that a failed AI hint is replaced by a prepared hint. Levels can no longer be skipped. Gemini is planned as a later second fallback and is not built.

## Context

Level 2 AI replies often fail validation (023-level-2-hints), which left students without level 2 and, in the frontend, without level 3. Hints were only kept in the browser tab.

## Outcome / Next steps

- `POST /problems/{id}/hints` returns `409` for a level more than one above the highest recorded for that student and problem.
- A failed or invalid AI reply returns the authored or fallback hint with status 200 and uses no quota. `source` shows which was served. It is saved under the client's `request_id`, so a retry returns the same hint.
- `GET /problems/{id}/hints` returns the signed-in student's latest hint per level. AI replies are stored; prepared hints are rebuilt from the current text.
- Saved hints follow the retention policy in [018](018-first-release-agreements.md): kept until an admin or teacher deletes them, with university approval to be confirmed before production.
- Fallback hints are now Thai and need the team's wording review.
- Follow-up: add Gemini as the second fallback.
