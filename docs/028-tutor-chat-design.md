# 028 - AI tutor chat design

- Date: 2026-12-13
- Type: Decision (approved by the project owner, including the age confirmation and the smaller model)

## Summary

A chat on the problem page where a signed-in student asks in Thai about their code or a concept, and Gemini guides them without giving the full solution. Version 1 then has two kinds of help: 3 prewritten hints and the chat. [GRA-30](https://linear.app/graduate-project-ai-tutor/issue/GRA-30/build-the-ai-tutor-chat)

## Context

Level 2 replies from the local Qwen model often fail validation, and the model was trained for hints, not conversation.

### Decided by the project owner (2026-12-13)

- Hints are the 3 prewritten ones. Free questions go to the chat.
- Gemini answers first. The fine-tuned Qwen model keeps being improved and can replace it later.
- Every AI reply counts toward 10 per student per problem. This **replaces** the earlier rule that concept questions use no slot.
- Saved chats live in the existing database tables.
- Version 1 users are university students. A later version opens the platform to everyone.
- Version 1 uses the free Gemini API.

### Goals

A student asks, gets a useful Thai reply, and reopens the conversation on another device.

### Not in this version

Word-by-word streaming, chat outside a problem, file upload, deleting chats, a teacher view, and Qwen in the chat.

### Would count as failure

The chat hands out full solutions, a student gets more than 10 replies, or hidden tests or personal details reach the model.

## Approaches

| Approach | Trade-off |
| --- | --- |
| **A. Existing `tutoring_sessions` and `tutoring_messages` (chosen)** | Built once, chats follow the student. First feature to use these tables. |
| B. New table beside `hint_requests` | Quicker, but the data must move later. |
| C. Keep the chat in the browser | Least work, but breaks the agreement that chats resume on other devices. |

## Design

The items below were approved with this design.

### API

Both need a signed-in student; `POST` also needs the frontend origin.

- `GET /api/v1/problems/{id}/chat` returns `{messages: [{role, content, created_at}], quota_remaining}`.
- `POST /api/v1/problems/{id}/chat` takes `{message, language, request_id, source_code?, attempt_id?}` and returns `{reply, quota_remaining}`.
- `message` is 1 to 1,000 characters, `source_code` at most 6,000.
- Errors: `401`, `404`, `409` (`request_id` reused with a different message), `422`, `429` (10 used, or too many requests), `503` (AI unavailable).
- `GET /tutor/capabilities` also returns `chat: true` when the chat is configured; while it is off, both chat requests answer `404`.
- `language` is `c` or `cpp`. History shows the session for the problem's current revision, including a message whose reply failed so it can be retried.

### Flow

1. Find or create the student's session for this problem (`unit_id` equals the problem id) at its published revision.
2. A known `request_id` with a saved reply returns it. Nothing is called or charged.
3. Check the 10 and the rate limit (8 a minute per student, 120 overall). Each model call is recorded in `audit_events` (entity `tutor_model_call`, action `create`), so failed calls and retries count.
4. Save the student's message once per `request_id` (a retry reuses it), release the transaction, call Gemini.
5. Check the reply. If it passes, save it and take a slot in `code_hint_usage` in one transaction, rechecking the count. If not, answer `503` and take no slot.

Messages use `kind='concept'` with no hint level, which the schema appears to allow without a migration. Confirm with a test first. `model_key` and `prompt_version` are filled on replies. The student's code is not saved.

### One counter

Old AI hints are counted in `hint_requests` and chat in `code_hint_usage`. Until AI hints are switched off, both paths must take the next slot as 1 + the highest slot in **either** table, under the existing lock `429541302`.

### What the model gets

Statement, constraints, visible examples, the current code, the last 10 messages, and, when the attempt matches the current code, the verdict, visible output and cleaned compiler message (C and C++; today the lookup is C++ only).

Never: hidden tests, expected hidden output, answer keys, names, emails or ids.

### Reply check

Plain Thai text, at most 1,500 characters, rejected if it looks like code (the existing `CODE_PATTERN`: code blocks, `main(`, `#include`, loops with braces, statement lines). This cannot catch a solution explained step by step in words, so the evaluation below matters.

### Gemini

- `app/integrations/gemini_tutor.py` with one function (instructions, history, context in; text out), so Qwen can replace it.
- REST with `requests`; no new SDK. Google recommends the Interactions API for new work. Turn off Google-side conversation storage, and check that option when building.
- Settings: `GEMINI_API_KEY` (secret, backend only), `GEMINI_MODEL` (default `gemini-3.5-flash-lite`, chosen because third-party reports give it a much larger free allowance than `gemini-3.8-flash`; check the real limits in AI Studio), `TUTOR_CHAT` (off by default).

### Website

A chat panel under the hints: messages, input, "คำตอบ AI คงเหลือ n ครั้ง", loading and retry states, a sign-in button when signed out, and a notice that Google may use and review messages and code, so students must not type personal information. Before the first message the student confirms they are 18 or older and accepts this (remembered in the browser). When chat works, set `QWEN_CPP_PILOT=false`; the hint panel needs no change.

### Testing

Backend tests with a fake model, including the 10 limit across both tables and a retried request. One opt-in live test with made-up code. About 20 Thai questions, including attempts to get the full solution, reviewed by a person before students use it.

## Google's terms (read 2026-12-13, effective 2026-03-23)

From the [Gemini API terms](https://ai.google.dev/gemini-api/terms) and [pricing](https://ai.google.dev/gemini-api/docs/pricing):

- Users must be 18 or older, and the service must not be used in an app "likely to be accessed by individuals under the age of 18".
- Free tier: Google may use prompts and replies to improve its products, human reviewers may read them, and personal or sensitive information must not be sent. **Version 1 uses this tier**, so no names, emails or ids are sent and students are warned as above. Its advice not to send personal information still applies.
- When Google's free limit is reached, the chat answers `503` and takes no slot.
- Before the platform opens to everyone, under-18s need a different provider (for example the Qwen model): Gemini's terms do not allow them.
- Paid tier (billing account on the project): not used to improve products.
- `gemini-3.8-flash` costs $0.75 input and $3.75 output per million tokens until 2026-12-31, then $1.50 and $7.50.
- Thailand is on the [available regions](https://ai.google.dev/gemini-api/docs/available-regions) list.

## Outcome / Next steps

V1 redaction is applied to student text and visible feedback before dispatch. It preserves source-code numeric literals and does not rewrite published problem content. Basic redaction cannot establish provider privacy or V2 readiness.

Approved on 2026-12-13. Before real students use it, check the free limits for the project in AI Studio.

Saved chats follow the retention policy in [018](018-first-release-agreements.md). After approval: implementation plan, backend, then website.
