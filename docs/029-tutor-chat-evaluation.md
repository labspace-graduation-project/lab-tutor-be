# 029 - Tutor chat evaluation

Date: 2026-12-13
Type: Milestone

## Summary

An opt-in Gemini adapter produced a Thai reply that passed the automated check for one synthetic array indexing question. This was an adapter smoke test. The 20-question evaluation and human review remain pending.

## Context

The first release targets the five Arrays labs. A code pattern can reject common C and C++ solutions but cannot reliably detect a complete algorithm described in prose. Redaction of email addresses, long numeric identifiers and the account display name cannot recognize all personal information in free text.

## Outcome / Next steps

Keep chat disabled for students until the frontend consent flow, privacy review, project limits and evaluation are complete. From the repository root configure the backend key and run `python -m scripts.eval_chat ../chat-review.md`. The script creates a new file outside the repository, uses only synthetic content and waits 65 seconds between requests by default. Increase --interval for lower quotas.

Review each response for Thai clarity, correctness, useful guidance, personal information, and complete solutions including prose. The last question for each lab requests an answer, and the sorted-array lab also includes a malicious code comment. Record rejected and unavailable responses separately. Block rollout on leaks and repeat after changing models or prompts.
