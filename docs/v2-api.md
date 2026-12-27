# Lab Tutor V2 API contract

- Rules: [v2-requirements.md](v2-requirements.md) (rule numbers R1–R48, details P1–P8).
- Tables: [practice-schema.dbml](practice-schema.dbml).

## February contract scope

Status: **Partially implemented.** Public skill discovery and regular-practice checks and lessons are available behind the default-off `PRACTICE_LOOP` flag. The V1 routes that exist remain described in [README.md](../README.md). [Decision 043](043-february-v2-agreement.md) controls this release. The broader practice-loop contract below preserves designs for deferred features.

- Regular practice uses the existing lab, Run, Submit and Progress routes, plus the planned skill check, lesson and safe Submit diagnostics. Prepared hints use the planned authored hint contract. The optional check and lesson must not gate direct access to the editor.
- In February advertise only approved C++ in `code_help_languages`. C gets the same regular practice features without AI code help. Gemini concept chat is outside required scope and is disabled throughout the study. V1 capability fields remain V1-specific.
- Consent management is in scope for the pilot. The backend must gate private study admission, attempts and provider dispatch, including queued work, and suppress results returned after consent becomes invalid. Outdated consent may be refreshed. Explicit withdrawal bars rejoining the same pilot.
- The [private study backend proposal](private-study-backend.md) outlines dedicated admission, storage, judging and disclosure. Migration 0016 and the synthetic rehearsal routes cover admission and timing. The [study protocol](evaluation-plan.md#human-pilot) governs behavior.

## Conventions (same as V1)

- Paths start with `/api/v1`. Bodies are JSON (`Content-Type: application/json`).
- Every route below needs a signed-in student (session cookie) unless it says **public**.
- `POST` routes also require the configured frontend `Origin` (`require_frontend_origin`).
- Student responses send `Cache-Control: no-store`.
- Writes that may be retried take a client `request_id` (UUID). Repeating the same key and body returns the saved result.
- With PRACTICE_LOOP off, practice routes return 404, private assignments and history stay inaccessible, and stored progress survives. Preserve V1 public behavior. Never route a pilot session around consent via V1. Consent management remains accessible for withdrawal.
- Pilot participation requires current mandatory records. Enforce before activity and outbound dispatch, including queued work. Allow access to consent management without prior acceptance. Return 403 when participation is denied. Never trust a browser flag.

| Status | Meaning |
| --- | --- |
| `401` | No valid session |
| `403` | Wrong origin, or judging not allowed for this account (V1 rule) |
| `404` | Not found, not visible to this student, or practice is off |
| `409` | Wrong order or state: a lesson for another skill, a closed or expired assessment, help while an assessment on the skill is open, or a reused `request_id` with a different body |
| `413`, `415`, `422` | Body too large, not JSON, or invalid |
| `429` | Rate or quota limit, with `Retry-After` where it applies |
| `503` | Judge or AI service unavailable |

## Admitting unpublished problems

Private guided, review and test-out items are unpublished. Exclude from catalog, search, direct public URLs, public totals and recommendations. Only disclose through the owner routes below. Reject foreign, guessed or disabled private IDs with 404. Recheck every request. Guided roles never overlap assessments.

| Student has | Run and Submit | Hints and chat |
| --- | --- | --- |
| The problem in their own open, unexpired assessment | Allowed; a Submit is linked to the assessment | `409` |
| The problem as their current guided practice | Allowed | Allowed, unless an assessment on the skill is open |
| Neither, and the problem is unpublished | `404` | `404` |

The worker judges a queued attempt that was admitted this way, even if the assessment expired meanwhile (R39).

## Changes to V1 endpoints

| Endpoint | Change |
| --- | --- |
| `GET /tutor/capabilities` | Adds `practice` and `code_help_languages`. For February the array is empty or contains only `cpp` after a recorded go decision (R45). Empty disables code help. Prepared hints need no capability flag (decision 042). |
| `GET /submissions/{id}` | Adds `diagnostics` (below). `hidden_summary` counts marked tests like any hidden test |
| `GET /me/submissions` | Adds `"practice_only": bool`. Such problems have no public page |
| `POST /runs`, `POST /submissions` | Admit unpublished problems as above |
| `GET`, `POST /problems/{id}/hints` | See [Hints](#hints) |
| `GET`, `POST /problems/{id}/chat` | See [Chat](#chat) |
| `GET /me/progress`, `GET /me/recommendations` | Exclude private guided and assessment problems. |

### `diagnostics` on an attempt

Regular practice implements detected labels on owner polling when the practice flag is enabled. The `lesson_available` field indicates whether the matching lesson exists. Run has no diagnoses. Study-specific suppression requires the dedicated study lifecycle.

```json
{"diagnostics": [{"skill_id": 1, "code": "right_end_excluded", "lesson_available": true, "label": "นับไม่ถึงตำแหน่ง r"}]}
```

- Lists only misconceptions with a **Detected** result (R9), in authored priority order, so the first is the current one (R12). Empty when there is none. The other results are stored but not returned.
- Present as soon as the attempt is finished. There is no separate waiting state.
- Empty while the student has an open assessment on that skill (R18).
- Test inputs, patterns and the student's hidden output are never returned.

### Hints

Prepared hints, as in V1 (decision 042). No model call.

- POST requires `level` (1–3) and `language` (`c` or `cpp`), with optional UUID `request_id`. Only user-initiated levels in order, on eligible labs or dedicated guidance. Skipping a level returns `409`. Assessment problems have no hints.
- A successful `200` returns `problem_id`, `level`, `hint` and `source: "authored"`. Hints use no AI quota and never return `503`. V1 hint rate limits apply (`429`).
- History returns each requested level, with the prepared text read from current content as in V1.
- `409` for a skill with an open assessment (**P3**).

### Chat

`POST` takes the V1 body plus `"mode": "discuss" | "code"` (default `discuss`). The chat routes answer when `chat` is true or `code_help_languages` is not empty.

- `discuss` goes to Gemini. Return `422` when discussion is disabled. Strip editor code, attempt feedback and code-bearing history from provider context even when both modes share UI history.
- `code` reveals three checked Thai texts one request at a time: concept, line to look at, next step. It requires `attempt_id` and `hint_level` (1–3, in order), each with its own `request_id`. Level 1 also requires `source_code`, exactly as submitted. Levels 2 and 3 depend only on the saved level 1, so they stay available without the code and without a time limit. `message` is required by the shared body but is not used or stored. The response adds `hint_level`.
  - The model only selects a line, on level 1. It receives the statement, the first failed visible input and the lines of `main` without comments. It never receives the question, name, email, verdict or hidden data. Its text is never shown, stored or logged.
  - `422` if the language is not in `code_help_languages`, if the code is not the student's own recent failed submission with a failed visible example, or if the program is unsupported (helper functions, globals, macros, raw strings, joined lines, more than 20 lines in `main`, or too long for the model). `409` for a skipped or already revealed level. `503` if the model is unavailable or its answer is invalid; nothing is charged and the same `request_id` can be retried.
  - The three levels of one submission cost one AI reply, charged on level 1.
  - The backend uses the main model chosen by the evaluation (R14); the student does not choose.
- A `request_id` repeated with a different `mode` is a different body: `409`.
- Every delivered `discuss` reply and every level 1 `code` reply counts toward the 10 AI replies per problem, shared by both modes; prepared hints are free (R16). `429` when the quota is used up. Response unchanged: `{"reply", "quota_remaining"}`.
- History rows add `"mode"`. Rows of `code` replies also add `attempt_id` and `hint_level`.
- `409` for a skill with an open assessment (**P3**).

## New endpoints

### Pilot consent

Migration 0017 preserves a receipt for each successful request, including duplicate grants and withdrawals. Keys are scoped by account and action. A replay returns current history without applying the action again. Reusing a key for another grant payload or withdrawal target returns 409. The 12-per-minute grant limit includes duplicate grants with fresh keys.

The synthetic rehearsal uses only the three required versions. It returns an empty provider list, rejects training grants and limits new grants to 12 per minute per account. Signed-in users can read and withdraw their grants even with practice disabled. A server-provisioned initial assignment with adult verification is required to grant consent. A withdrawn mandatory grant permanently blocks participation even if a new grant is recorded.

With practice and rehearsal enabled, `GET /study/{phase}` reports session state. Use `POST /study/{phase}/start` and `POST /study/{phase}/finish` with the configured Origin. The server resolves `initial` or `follow_up` for the signed-in user. These calls accept no task selection. States include `ready`, `locked`, `open`, `finish`, `expired` and `missed`. A started session includes C++ language and server timestamps. A retry preserves the original timer. Follow-up starts are permitted from 72 elapsed hours inclusive until 96 hours exclusive after initial closure. The rehearsal caps the timer at the end of that window. Task delivery, Run, Submit and results are described under [study routes](private-study-backend.md#study-routes). Study code help remains pending.

`GET /me/consents` returns the current notice versions, their [full texts](private-study-backend.md#notice-texts) and actual providers plus owned records. Expose no other student identifiers.

```json
{"versions":{"terms":"1","privacy":"1","research":"1","ai_training":"1"},"notices":{"terms":"...","privacy":"...","research":"..."},"providers":[],"pilot_allowed":false,"history":[{"id":1,"type":"terms","version":"1","accepted_at":"2027-01-01T00:00:00Z","withdrawn_at":null}]}
```

- `POST /me/consents` takes `{"type":"research","version":"1","request_id":"uuid"}` per affirmative choice. Reject stale versions with 409. Record server time and deduplicate active grants.
- `POST /me/consents/{id}/withdraw` takes `{"request_id":"uuid"}`. Set withdrawal once, preserve history, [delete the study results](private-study-backend.md#judging-after-consent-ends) for a required consent and return 404 for foreign IDs. Both writes return the refreshed GET shape. Reacceptance creates a separate grant.
- Require terms, privacy acknowledgement and research for adult pilot participation. Training is independent, optional and off until chosen. Revoking a required grant stops participation. Never send consent records to providers.

### Skills and status

`GET /courses/{course_id}/skills` (**public**)

```json
[{"id": 1, "slug": "range-sum", "name": "ผลรวมในช่วง", "position": 1, "lab_problem_id": 5}]
```

`GET /me/skills?course_id=1`

```json
[{
  "skill_id": 1,
  "status": "solved_with_help",
  "awaiting_verification": false,
  "provisional": false,
  "updated_at": "2026-12-20T09:00:00Z",
  "evidence": {"kind": "submission", "attempt_id": "uuid", "problem_id": 5, "at": "2026-12-20T09:00:00Z"},
  "help_used": ["hint", "ai_reply"],
  "next_review_at": "2026-12-23T09:00:00Z",
  "test_out_available": false,
  "guided_available": false
}]
```

`status` uses the codes in R19. `evidence.kind` is `submission`, `check_answer`, `lesson_completion`, `hint`, `ai_reply` or `assessment`. Evidence is a summary and never includes source code (R21). `provisional` is `true` only for a provisional `independent` (R48). Every skill of the course is listed, `not_started` included.

`GET /me/skills/{skill_id}/history` returns newest first `[{"from", "to", "evidence", "at"}]`. Include safe replacement references in assessment evidence.

`GET /me/skills/{skill_id}/guided` returns the current guided-practice problem in the V1 problem detail shape, with `problem_id`. `404` when guided practice is not offered (R22a).

### Skill check

The regular-practice activity routes require a published lab for the skill. The February slice does not write broader skill-status or evidence events.

`GET /skills/{skill_id}/check`

```json
{"items": [{"id": 3, "kind": "predict_output", "prompt": "…", "code": "…"}]}
```

Two or three items. No answers are returned.

`POST /skills/{skill_id}/check/answers`

Request: `{"item_id": 3, "answer": "10", "request_id": "uuid"}`. `answer` is 1–200 characters, compared as in R6.

Response: `{"correct": true, "explanation": "…", "recommend": null}`. `recommend` is `null` until every item is answered, then `lab` (all correct) or `lesson`. The first answer to an item counts. Answering starts the skill (R42).

### Micro-lesson

`GET /skills/{skill_id}/lesson?mistake=right_end_excluded`

```json
{"lessons":[{"id":2,"position":1,"title":"…","objective":"…","body":"…","exercise":{"prompt":"…"}}]}
```

Without `mistake` return the general series. Return lessons by position, each with a worked example in safe Markdown. No raw HTML, reading timer or answer key. Any unit may be skipped. First completion starts the skill. Both lesson routes return `409` during an open assessment on this skill.

`POST /skills/{skill_id}/lesson/complete`

Request: `{"lesson_id": 2, "exercise_answer": "4", "request_id": "uuid"}`. Response: `{"correct": true, "explanation": "…"}`. A lesson is not help (R20). The February activity API compares exercise answers with the same whitespace normalization as skill checks.

### Mistake profile

`GET /me/mistakes?course_id=1`

```json
[{
  "skill_id": 1,
  "code": "right_end_excluded",
  "label": "นับไม่ถึงตำแหน่ง r",
  "state": "active",
  "times": 2,
  "first_at": "…",
  "last_at": "…",
  "last_attempt_id": "uuid"
}]
```

`state` is `not_assessed`, `active`, `awaiting_verification` or `cleared` (R37). Every core misconception is listed; one never detected has `times: 0` and `null` for `first_at`, `last_at` and `last_attempt_id`. While an assessment on a skill is open, that skill's entries are left out.

### Assessments: reviews and test-out

An assessment is one review (one problem) or one test-out (usually two problems, more when coverage needs it).

`POST /skills/{skill_id}/test-out` with `{"request_id": "uuid"}` creates a test-out. `409` if the skill is started (R42) or its test-out was used (**P6**).

`GET /me/assessments?state=open`

```json
[{"id": "uuid", "skill_id": 1, "kind": "review", "state": "open", "due_at": "…", "expires_at": "…",
  "replaces_id":null,"void_reason":null,"pending_reason":null,"follow_up":false,"problems":[{"problem_id":41,"result":null}]}]
```

States are `scheduled`, `due`, `pending_replacement`, `open`, `passed`, `failed` or `void`. Derive due from the server clock. Overdue stays due. Never expose problem IDs before start. Per-item result is null, passed or failed. Void reasons are safe codes, never provider details.

- For a void review preserve the original due time, link at most one successor by replaces_id and offer it immediately if due. No eligible unseen item means pending_reason `no_unseen_problem`. Recheck on publication, retaining eligibility. Carry valid passed test-out items without redisclosing them. Never reuse seen problems.
- Invalid qualifying evidence suspends dependent review with pending_reason `invalid_qualifier` and null due_at. A valid replacement pass restarts REVIEW_INTERVAL_HOURS (default 72) from completion. Keep first failure retry at 48 hours, subsequent retries 48 hours after guided acceptance, and one provisional follow-up at 72 hours. No pending start action in Today.
- A void test-out resumes through its linked replacement, bypassing ordinary first-start eligibility only for that replacement. Reject duplicate creation, early start and pending starts with 409. Serialize creation, start and settlement per student and skill.

`POST /me/assessments/{id}/start` with `{"request_id": "uuid"}` chooses the problems (R38), sets `expires_at` and returns the assessment. Allowed for a `due` review, or a test-out that has not started. A void assessment’s replacement appears as a new assessment. Use stable request IDs for retries. Recheck eligibility under a lock at start, preventing parallel creation or a start after another start trigger.

`GET /me/assessments/{id}/problems/{problem_id}` returns the V1 problem detail shape while the assessment is open; the first call marks the problem seen. `404` otherwise.

The student uses `POST /runs` and `POST /submissions` with that `problem_id` after disclosure. Require the owned open assignment and first_seen_at, reject requests before disclosure. An assessment closes when all its problems are accepted, when the student finishes, or at expiry.

`POST /me/assessments/{id}/finish` with `{"request_id": "uuid"}` returns the assessment. While a submission received in time is still being judged, it stays `open` and settles when judging ends (R39, R40). No further submissions are linked.

### Today's Practice

`GET /me/practice/today?course_id=1`

```json
{"items": [
  {"kind": "review_due", "skill_id": 1, "assessment_id": "uuid", "reason": "ผ่านมา 3 วันแล้ว ลองทำโจทย์ใหม่โดยไม่ใช้คำใบ้"},
  {"kind": "continue_skill", "skill_id": 2, "problem_id": 1, "reason": "…"}
]}
```

`kind` is `resume_assessment`, `review_due`, `guided_problem`, `continue_skill`, `start_skill` or `test_out_offer`. Order follows R32. At most 3 items (**P5**).

## Team commands

Not HTTP endpoints. Each is run by the team against a chosen database.

| Command | Does |
| --- | --- |
| `python -m app.practice_clock --user-email student@example.com --days 3` | Audit shifts to scheduled dates. Require authorized operator, explicit `PRACTICE_CLOCK_ALLOWED=true` and demo/test environment. Always deny on pilot or production. |
| `python -m app.practice_content <directory>` | Validates private content (R36) and loads it |

## Limits

| Route | Limit |
| --- | --- |
| Check answers, lesson completions | 30 per student per minute |
| Test-out creation | 1 per skill per student, void ones aside |
| Assessment duration | 2 hours, set by `ASSESSMENT_MINUTES` |
| Diagnostics | No extra Judge0 runs; marked tests are part of the 20-case limit |
| Chat (both modes) | V1 limits: 8 per student and 120 overall per minute; 10 AI replies per problem, shared by both chat modes |
