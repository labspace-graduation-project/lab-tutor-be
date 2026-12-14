# Lab Tutor V2 API contract

- Status: **Planned.** None of these endpoints or fields exist yet. The V1 contract that exists is in [README.md](../README.md).
- Rules: [v2-requirements.md](v2-requirements.md) (rule numbers R1–R48, details P1–P8).
- Tables: [practice-schema.dbml](practice-schema.dbml).

## Conventions (same as V1)

- Paths start with `/api/v1`. Bodies are JSON (`Content-Type: application/json`).
- Every route below needs a signed-in student (session cookie) unless it says **public**.
- `POST` routes also require the configured frontend `Origin` (`require_frontend_origin`).
- Student responses send `Cache-Control: no-store`.
- Writes that may be retried take a client `request_id` (UUID). Repeating the same key and body returns the saved result.
- All practice routes answer `404`, and every change to a V1 route below is inactive, while `PRACTICE_LOOP` is off (**P7**).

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

V1 accepts published problems only, in the judging routes, the judging worker, hints and chat. Assessment problems stay unpublished, so V2 adds a second admission rule:

| Student has | Run and Submit | Hints and chat |
| --- | --- | --- |
| The problem in their own open, unexpired assessment | Allowed; a Submit is linked to the assessment | `409` |
| The problem as their current guided practice | Allowed | Allowed, unless an assessment on the skill is open |
| Neither, and the problem is unpublished | `404` | `404` |

The worker judges a queued attempt that was admitted this way, even if the assessment expired meanwhile (R39).

## Changes to V1 endpoints

| Endpoint | Change |
| --- | --- |
| `GET /tutor/capabilities` | Adds `"practice": bool`, `"qwen_hints": bool` and `"code_help_languages": ["c", "cpp"]` (only languages with a model that passed). With practice on, `qwen_cpp_pilot` equals `qwen_hints` |
| `GET /submissions/{id}` | Adds `diagnostics` (below). `hidden_summary` counts marked tests like any hidden test |
| `GET /me/submissions` | Adds `"practice_only": bool`. Such problems have no public page |
| `POST /runs`, `POST /submissions` | Admit unpublished problems as above |
| `GET`, `POST /problems/{id}/hints` | See [Hints](#hints) |
| `GET`, `POST /problems/{id}/chat` | See [Chat](#chat) |
| `GET /me/progress`, `GET /me/recommendations` | Leave out assessment problems (**P2**) |

### `diagnostics` on an attempt

```json
"diagnostics": [{"skill_id": 1, "code": "right_end_excluded", "label": "นับไม่ถึงตำแหน่ง r"}]
```

- Lists only misconceptions with a **Detected** result (R9), in authored priority order, so the first is the current one (R12). Empty when there is none. The other results are stored but not returned.
- Present as soon as the attempt is finished. There is no separate waiting state.
- Empty while the student has an open assessment on that skill (R18).
- Test inputs, patterns and the student's hidden output are never returned.

### Hints

- With `qwen_hints` on, a C++ request takes the V1 pilot body (`level`, `language`, `source_code`, optional `attempt_id` and `request_id`). The backend adds the current misconception (R12).
- If Qwen cannot deliver (unavailable, rejected, or the 10 replies are used), the response is `200` with a prepared hint. This replaces V1's `429` for an exhausted quota. The per-minute rate limit still returns `429`.
- `source` is `qwen`, `authored` (prepared, general or misconception-specific) or `fallback` (generic text).
- History returns the exact text that was shown.
- `409` for a skill with an open assessment (**P3**).

### Chat

`POST` takes the V1 body plus `"mode": "discuss" | "code"` (default `discuss`). The chat routes answer when `chat` is true or `code_help_languages` is not empty.

- `discuss` goes to Gemini (R13); `422` when `chat` is false. `source_code` and `attempt_id` are ignored, so discussion never receives the student's code.
- `code` requires `source_code`. It returns `422` if the language is not in `code_help_languages`, and `503` if the model is unavailable. The backend chooses the model (R14); the student does not.
- A `request_id` repeated with a different `mode` is a different body: `409`.
- Every delivered reply counts toward the 10 AI replies per problem, shared with hints (R16). Response unchanged: `{"reply", "quota_remaining"}`.
- History rows add `"mode"`.
- `409` for a skill with an open assessment (**P3**).

## New endpoints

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

`GET /me/skills/{skill_id}/history` returns status changes, newest first: `[{"from", "to", "evidence", "recovery", "at"}]`.

`GET /me/skills/{skill_id}/guided` returns the current guided-practice problem in the V1 problem detail shape, with `problem_id`. `404` when guided practice is not offered (R22a).

### Skill check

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
{"id": 2, "title": "…", "body": "Markdown, Thai", "exercise": {"prompt": "…"}}
```

Without `mistake`, returns the skill's general lesson. Body is Markdown; render it without raw HTML. `409` for a skill with an open assessment.

`POST /skills/{skill_id}/lesson/complete`

Request: `{"lesson_id": 2, "exercise_answer": "4", "request_id": "uuid"}`. Response: `{"correct": true, "explanation": "…"}`. A lesson is not help (R20).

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
  "recovery": false, "follow_up": false, "problems": [{"problem_id": 41, "result": null}]}]
```

`state` is `scheduled`, `due`, `open`, `passed`, `failed` or `void`. `due` is a scheduled assessment whose `due_at` has passed. `problems` is empty until the assessment starts. `result` is `null`, `passed` or `failed`.

`POST /me/assessments/{id}/start` with `{"request_id": "uuid"}` chooses the problems (R38), sets `expires_at` and returns the assessment. Allowed for a `due` review, or a test-out that has not started. A void assessment's replacement appears as a new assessment.

`GET /me/assessments/{id}/problems/{problem_id}` returns the V1 problem detail shape while the assessment is open; the first call marks the problem seen. `404` otherwise.

The student uses `POST /runs` and `POST /submissions` with that `problem_id`. An assessment closes when all its problems are accepted, when the student finishes, or at expiry.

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
| `python -m app.practice_clock --user-email student@example.com --days 3` | Moves that student's scheduled review dates earlier and writes an audit event (**P1**). Refuses unless `PRACTICE_CLOCK_ALLOWED=true` |
| `python -m app.practice_content <directory>` | Validates private content (R36) and loads it |

## Limits

| Route | Limit |
| --- | --- |
| Check answers, lesson completions | 30 per student per minute |
| Test-out creation | 1 per skill per student, void ones aside |
| Assessment duration | 2 hours, set by `ASSESSMENT_MINUTES` |
| Diagnostics | No extra Judge0 runs; marked tests are part of the 20-case limit |
| Chat (both modes) | V1 limits: 8 per student and 120 overall per minute; 10 AI replies per problem, shared with hints |
