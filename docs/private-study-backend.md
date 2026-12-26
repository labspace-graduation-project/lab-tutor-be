# Private C++ study backend proposal

[Decision 043](043-february-v2-agreement.md) and the [study protocol](evaluation-plan.md#human-pilot) govern the proposed contract. Migration 0016 and the [synthetic rehearsal](v2-api.md#pilot-consent) cover server-assigned session timing and consent. Task delivery, judging and disclosure remain proposed.

## API and data boundaries

Use a dedicated authenticated study namespace for session status, start, finish, Run, Submit and result polling. Resolve the assigned private task on the server from the session and signed-in participant. Return only the assigned task's editor content and visible examples after admission. Keep session status and consent management available when consent needs refreshing. Apply the existing browser-origin controls to writes.

Use a study attempt link to reuse the judging queue, worker and bounded result serialization. Public lab access, attempt polling, history, Progress, recommendations, hints and chat must exclude study tasks and attempts. Study results must exclude hidden inputs, expected outputs and diagnostic patterns. Permit only the initial session's approved code help and misconception feedback. On follow-up allow standard judge feedback and deny study help and help history. Prepared hints and Gemini concept chat are unavailable throughout the study.

## Storage and concurrency

- Reuse versioned consent history from migration 0013. Store study admission and explicit withdrawal separately so accepting consent again cannot undo withdrawal from the same pilot.
- Model initial and follow-up sessions separately. Store each assignment, start time, deadline, admission close timestamp and reason. Derive the follow-up window from the initial admission close timestamp using 72 and 96 elapsed hours. Record a missed follow-up separately from an interrupted session and from correctness.
- Link each judge attempt to one study session. Serialize Submit admission against the session row and reserve a slot for each admitted submission pending judgment. Keep the slot for a completed judgment and release it for a provider failure. Run uses the existing visible-only path and does not consume a Submit slot. A result that passes closes admission using its receipt timestamp if admission is still open. Preserve the close event if Finish or expiry has already closed admission.
- Recheck consent at admission, before provider dispatch, when committing results and when reading feedback. Invalidate queued or running attempts on consent loss. Persist that invalidation so a version refresh cannot revive an attempt admitted under old consent. A provider call already dispatched may complete, but its result must be discarded. Keep the provider call outside the database transaction.

## Verification and open inputs

Use synthetic C++ fixtures and a fake judge to exercise assignment and ownership, consent refresh and withdrawal, competing requests for the final Submit slot, provider failure, Finish or expiry during judging, exact follow-up boundaries, missed and interrupted outcomes, and the initial and follow-up feedback rules. Run these cases against disposable PostgreSQL. Rehearse provider integration with synthetic data separately.

The approved task pair, session duration, outage rescheduling and analysis rules, and retention and withdrawal details are pending delivery. Real-participant verification also needs team provider approval and the recorded code-help go. Confirm the response schemas with the frontend before it implements the study workspace.
