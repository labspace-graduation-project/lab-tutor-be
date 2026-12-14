# Lab Tutor V2 API contract

- Status: **Planned.** None of these endpoints or fields exist yet. The V1 contract that exists is in [README.md](../README.md).
- Rules: [v2-requirements.md](v2-requirements.md) (rule numbers R1–R33, proposals P1–P8).
- Tables: [practice-schema.dbml](practice-schema.dbml).

## Conventions (same as V1)

- Paths start with `/api/v1`. Bodies are JSON (`Content-Type: application/json`).
- Every route below needs a signed-in student (session cookie) unless it says **public**.
- `POST` routes also require the configured frontend `Origin` (`require_frontend_origin`).
- Student responses send `Cache-Control: no-store`.
- Writes that may be retried take a client `request_id` (UUID). Repeating the same key and body returns the saved result.
- All practice routes answer `404` while `PRACTICE_LOOP` is off (**Proposal P7**).

| Status | Meaning |
| --- | --- |
| `401` | No valid session |
| `403` | Wrong origin, or judging not allowed for this account (V1 rule) |
| `404` | Not found, not visible to this student, or practice is off |
| `409` | Wrong order or state: for example a lesson for another skill, a closed assessment, help on an assessment problem, or a reused `request_id` with a different body |
| `413`, `415`, `422` | Body too large, not JSON, or invalid |
| `429` | Rate or quota limit, with `Retry-After` where it applies |
| `503` | Judge or AI service unavailable |

## Changes to V1 endpoints

All changes are additive. Clients that ignore new fields keep working.

| Endpoint | Change |
| --- | --- |
| `GET /tutor/capabilities` | Adds `"practice": bool` and `"code_helper": bool` |
| `GET /submissions/{id}` | Adds `mistake` (below) on finished full submissions of skill problems |
| `POST /runs`, `POST /submissions` | Also accept an assessment problem for its owner while the assessment is open (R4) |
| `GET`, `POST /problems/{id}/hints` | May return the mistake-specific version of a level (R12). Returns `409` for assessment problems (**Proposal P3**). Stops calling Qwen once the code helper ships (R14); saved `source: "qwen"` hints stay in history |
| `GET`, `POST /problems/{id}/chat` | `POST` adds `mode`. Returns `409` for assessment problems |
| `GET /me/progress`, `GET /me/recommendations` | Leave out assessment problems (**Proposal P2**) |

### `mistake` on an attempt

```json
"mistake": {
  "skill_id": 1,
  "result": "detected",
  "code": "right_end_excluded",
  "label": "นับไม่ถึงตำแหน่ง r"
}
```

- `result` is `detected`, `not_sure` or `pending` (probes still running). `code` and `label` are present only when `detected`. A probe run that fails on the judge side is reported as `not_sure`.
- Absent for runs, compile errors, accepted submissions and problems with no probes.
- Probe inputs and the student's probe outputs are never returned.

### Chat `mode`

`POST /problems/{id}/chat` takes the V1 body plus `"mode": "discuss" | "code"` (default `discuss`).

- `discuss` goes to Gemini (R13). `code` goes to Qwen (R14) and requires `source_code`.
- Both count toward the shared 10 AI replies per problem (R16). Response unchanged: `{"reply", "quota_remaining"}`.
- `code` returns `503` when Qwen is unavailable. While Qwen supports C++ only, `code` with `language: "c"` returns `422`.
- The student chooses the mode (**Proposal P4**). History rows add `"mode"`, derived from the model already saved on each reply (`tutoring_messages.model_key`), so no schema change is needed.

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
  "updated_at": "2026-12-20T09:00:00Z",
  "evidence": {"kind": "submission", "attempt_id": "uuid", "problem_id": 5, "at": "2026-12-20T09:00:00Z"},
  "help_used": ["hint", "lesson"],
  "next_review_at": "2026-12-23T09:00:00Z",
  "test_out_available": false
}]
```

`status` uses the codes in R19. `evidence.kind` is `submission` or `check_answer`. Every skill of the course is listed, `not_started` included.

`GET /me/skills/{skill_id}/history` returns status changes, newest first: `[{"from", "to", "evidence", "at"}]`.

### Skill check

`GET /skills/{skill_id}/check`

```json
{"items": [{"id": 3, "kind": "predict_output", "prompt": "…", "code": "int a[] = {2,4,6,8}; …"}]}
```

No answers are returned.

`POST /skills/{skill_id}/check/answers`

Request: `{"item_id": 3, "answer": "10", "request_id": "uuid"}`. `answer` is 1–200 characters.

Response: `{"correct": true, "explanation": "…", "next": "lab"}`. `next` is `lab` or `lesson` (R5). The first answer to an item counts; later answers are returned but do not change status.

### Micro-lesson

`GET /skills/{skill_id}/lesson?mistake=right_end_excluded`

```json
{"id": 2, "title": "…", "body": "Markdown, Thai", "exercise": {"prompt": "[2, 5] มีกี่ตัว"}}
```

Without `mistake`, returns the skill's general lesson. Body is Markdown; render it without raw HTML.

`POST /skills/{skill_id}/lesson/complete`

Request: `{"lesson_id": 2, "exercise_answer": "4", "request_id": "uuid"}`. Response: `{"correct": true, "explanation": "…"}`. Completing a lesson counts as help for the skill's lab (R20).

### Mistake profile

`GET /me/mistakes?course_id=1`

```json
[{
  "skill_id": 1,
  "code": "right_end_excluded",
  "label": "นับไม่ถึงตำแหน่ง r",
  "times": 2,
  "first_at": "…",
  "last_at": "…",
  "after_lesson": true,
  "last_attempt_id": "uuid"
}]
```

`after_lesson` is true when the mistake was detected again after the student completed the linked lesson. Only `detected` results are counted.

### Assessments: reviews and test-out

An assessment is one review (one problem) or one test-out (two problems).

`POST /skills/{skill_id}/test-out` with `{"request_id": "uuid"}` creates a test-out (R27). `409` if the skill is started or a test-out already happened (**Proposal P6**).

`GET /me/assessments?state=open`

```json
[{"id": "uuid", "skill_id": 1, "kind": "review", "state": "due", "due_at": "…", "problems": [{"problem_id": 41, "result": null}]}]
```

`state` is `scheduled`, `due`, `open`, `passed` or `failed`.

`POST /me/assessments/{id}/start` sets `open`. Allowed only when `due` (reviews) or right after creation (test-out).

`GET /me/assessments/{id}/problems/{problem_id}` returns the V1 problem detail shape (statement, constraints, starter code, visible examples) while the assessment is open. `404` otherwise.

The student uses the V1 `POST /runs` and `POST /submissions` with that `problem_id`. The backend links the full submission to the assessment. A review closes when its problem is accepted or the student gives up:

`POST /me/assessments/{id}/finish` with `{"request_id": "uuid"}` closes it. Problems without an accepted submission count as failed. The response is the assessment with its final `state`.

### Today's Practice

`GET /me/practice/today?course_id=1`

```json
{"items": [
  {"kind": "review_due", "skill_id": 1, "assessment_id": "uuid", "reason": "ผ่านมา 3 วันแล้ว ลองทำโจทย์ใหม่โดยไม่ใช้คำใบ้"},
  {"kind": "continue_skill", "skill_id": 2, "problem_id": 2, "reason": "…"}
]}
```

`kind` is `review_due`, `continue_skill`, `start_skill` or `test_out_offer`. Order follows R32. At most 3 items (**Proposal P5**).

## Admin date change (demo)

Not an HTTP endpoint (**Proposal P1**). A backend command run by the team against a chosen database:

```sh
python -m app.practice_clock --user-email student@example.com --days 3
```

It moves that student's scheduled review dates earlier and writes an audit event. It refuses to run unless `PRACTICE_CLOCK_ALLOWED=true`.

## Limits

| Route | Limit |
| --- | --- |
| Check answers, lesson completions | 30 per student per minute |
| Test-out creation | 1 per skill per student |
| Probe runs | 2 Judge0 runs per failed submission, inside the existing judging queue limits |
| Chat (both modes) | V1 limits: 8 per student and 120 overall per minute; 10 AI replies per problem |
