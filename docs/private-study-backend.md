# Private C++ study backend proposal

[Decision 043](043-february-v2-agreement.md) and the [study protocol](evaluation-plan.md#human-pilot) govern the proposed contract. Migration 0016 and the [synthetic rehearsal](v2-api.md#pilot-consent) cover server-assigned session timing and consent. Migration 0019 adds [task delivery, Run, Submit and results](#study-routes) and migration 0020 adds [code help](#study-code-help) for rehearsal.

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

## Notice texts

`GET /me/consents` returns `notices`, the full text of each current notice, so the page can show it above its button. The texts are `app/notices/<type>-<version>.md`, or the same names in `folder` of `STUDY_REHEARSAL`: approved texts may name contact people and stay outside this public repository. The service does not start with `STUDY_REHEARSAL` set unless all three exist and are not empty.

Never edit a text after someone has accepted it. Add a file with a new version instead, because consent records store only the version. Use level 3 headings, paragraphs and lists. The page does not render tables or links. The `demo` texts are for tests only. The real texts need advisor approval.

## Study routes

All routes need `PRACTICE_LOOP`, `STUDY_REHEARSAL`, current consent and an assigned participant. Otherwise they return 404 or 403. The server picks the task from the session, so no request or response carries a task or problem ID.

| Route | Purpose |
| --- | --- |
| `GET /study/{phase}/task` | Title, statement, constraints, C++ starter code and visible examples. Open session only |
| `POST /study/{phase}/runs` | Visible examples only. Uses no submission |
| `POST /study/{phase}/submissions` | Full judging. Five judged submissions per session |
| `GET /study/attempts/{id}` | The participant's own result, also after the session closed |
| `POST /study/attempts/{id}/hints` | [Code help](#study-code-help) for a failed initial submission |

Run and Submit take `{"source_code", "request_id"}` and return 202 with `id`, `phase`, `kind`, `language`, `status`, `visible_results`, `hidden_summary`, `compile_output`, `misconceptions` and `submissions_left`. Session status also returns `submissions_left` and `latest` once started. `latest` holds the newest `run` and `submission` IDs, so a reloaded page can restore them. Poll the result route while `status` is `queued` or `running`.

- A pending submission holds its slot. A judge failure or timeout gives it back.
- Repeating a `request_id` with the same code returns the same attempt and takes no slot, even after the session closed. Different code returns 409.
- The first pass closes the session at the time that submission was received. If two submissions pass, the earlier one sets the time, whichever is judged first. An earlier Finish or expiry stands. A Run never closes a session.
- `misconceptions` is left out for both sessions while the follow-up is open.
- 409 means the session is not open, no submissions are left, or the `request_id` was reused. 429 is the shared judge queue limit.

**Importing a task:** with an approved private Judge0 configured, run `python -m app.study_task <directory>`. Keep the directory outside both repositories. It holds `task.json` (the `Task` schema in `app/study_task.py`), `reference.cpp` and the buggy `starter.cpp`. The command checks that the reference passes, that the starter compiles and fails, and that it shows at least one labelled mistake if labels are given. It then stores an **unpublished** problem and prints only the task ID to use in `practice_study_sessions`. Repeating the same files returns the same ID.

A published problem is refused, and Start returns 404 without using the timer. A task may have 12 cases, visible and hidden together. Judging stops after 90 seconds in total, and a slow program with more cases could be recorded as a judge failure and get its slot back.

During either timed session the participant's regular Run, Submit, result polling, checks, lessons, hints, chat and help history return 423, including requests from other tabs. The backend checks again when a regular discussion or line selection returns from the provider. Practice resumes after closure, expiry or explicit withdrawal. Public problem pages remain readable.

**Assigning a participant:** after the team has checked that the person is an adult, run `python -m scripts.study_session assign <user-id> <initial-task-id> <follow-up-task-id> --adult-verified`. It checks the account, both tasks and any earlier withdrawal, then changes nothing until repeated with `--apply`. An existing assignment is never changed.

**Recording an outage:** run `python -m scripts.study_session interrupt <user-id> <initial|follow_up>`, then repeat with `--apply`. It closes a started session as `interrupted`, also after its time ran out. A pass or Finish stands. The follow-up stays locked after an interrupted initial session, because rescheduling needs an advisor-approved rule.

## Study code help

Needs `CODE_HELP_GO`, which stays off until the release gate passes. Only the open initial session has it. Status returns `code_help` so the page knows whether to offer it.

Send `{"level": 1, "source_code"}` for a submission that failed a visible example, then level 2 and level 3. The code must be exactly what was submitted. The reply is `{"hints"}` with every step shown so far, and the result route returns the same list while the session is open. Repeating a level returns the saved steps without another model call. Five submissions allow at most five sets of steps. Level 1 must be asked for within 30 minutes of submitting, as in regular code help. If the approved session is longer than 30 minutes, revisit this limit first.

- The model service receives the statement, the failed visible input and the cleaned code lines, as in regular code help. It never receives hidden tests or labels.
- Consent, notice version and the open session are checked before the call and again after it. A reply that arrives too late is discarded.
- Withdrawal deletes the hints. After a notice change, the step text is erased and only the number of steps shown is kept.
- 409 means a skipped level or a closed session. 422 means the code cannot get help. 429 is the shared model call limit. 503 can be retried.

## Pilot totals

`python -m scripts.study_report` prints totals for the descriptive report, without account IDs, names or code. Each session lists its outcomes (`not_started`, `open`, `passed`, `finish`, `expired`, `missed`, `interrupted`) apart from `correct`, the participants with an accepted submission. It also counts judged submissions, hint sets and hint steps shown. A follow-up that never opened, because the initial session was interrupted or unfinished, counts as `not_started`, not `missed`.

People who withdrew are counted once in `withdrew` and left out of every other total. Whether that is the right rule needs advisor approval.

## Judging after consent ends

Migration 0018 adds `practice_study_attempts`, which ties a judging attempt to a participant's session and to the notice versions accepted for it. This depends on [PR #50](https://github.com/labspace-graduation-project/lab-tutor-be/pull/50) for sessions and consent, and must merge after it.

| When consent ends | What happens |
| --- | --- |
| Attempt is queued | Withdrawal deletes it in the same transaction. The judge never receives it |
| Notice version changed while queued | The worker rechecks consent when it takes the attempt and cancels it |
| Attempt is claimed or already running | The worker rechecks before every test case, including the first. No further case is sent, and no verdict, output or diagnosis is saved |
| Withdrawal and saving happen together | The judging row lock decides. If withdrawal commits first, the result is discarded. If the result commits first, withdrawal deletes it |

**What withdrawal deletes:** every study attempt with its result, program output, compiler messages, detected mistakes and hints, and the start, end and outcome of both sessions. This cannot be undone. The account, consent history, task assignment, adult check and model call times stay, so the person cannot rejoin with that account and is still counted in `withdrew`. Regular practice, backups and copies held by providers are not touched. The owner chose this on 2026-12-27. Advisor approval is pending.

An attempt cancelled by a notice change is marked permanently. Accepting a new notice version covers new attempts only, even if it is accepted before the worker notices the change. Withdrawing the optional `ai_training` consent does not stop the study. Regular practice attempts are unaffected.

The study is off unless `PRACTICE_LOOP` and `STUDY_REHEARSAL` are both set. While it is off, the worker refuses every study attempt. Public polling, history, Progress and recommendations leave study attempts out. So do regular hints, chat and code help, so no reply can be built from study results.

**Rollback:** downgrading 0018 is refused while any linked attempt exists, because study attempts would then look like regular practice. Rolling back only the application has the same risk, since older code does not know the table. Stop public access or remove the study attempts first. Downgrading 0019 is refused for the same reason, and 0020 while any study hints exist.

**Still open:** a case already sent, or sent in the instant between the consent check and the request, cannot be recalled from the judge.

Study Run and Submit reject the public Judge0 CE host before enqueue. A worker pointed at that host also refuses private cases and returns the submission slot. Operators must verify the configured private provider and retention terms before use.
