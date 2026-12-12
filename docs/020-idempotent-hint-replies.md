# 020 - Idempotent hint replies

Date: 2026-12-11
Type: Decision

## Summary

Qwen pilot code hints accept an optional client-generated `request_id`. The reply is saved in `hint_requests` together with its quota slot, and a retry with the same key returns that reply without a model call or another slot.

## Context

The 10-hint quota per student per problem is charged only after a reply is generated and saved. A lost response or a double submit could still charge a second slot for one hint. The full planned design (reopenable conversations across devices, conceptual questions that use no slot) needs new tables and an agreed retention period, which are still open.

## Outcome / Next steps

- Migration `0012_hint_replies` adds `request_id`, `reply`, and `reply_source`, unique per user and request key.
- Saved replies hold model output only, never source code or hidden test data.
- Conversation threads, cross-device history, and conceptual no-slot questions remain future work.
- Decide the retention period for saved replies together with the student-data retention policy.
