# 040 - V2 learning cycle and pilot safeguards

- Date: 2026-12-14
- Type: Decision

## Summary

**Diagnose → Learn → Guided Practice → Independent Assessment → Delayed Review → Adapt.** A valid first lab pass or test-out qualifies the student. Only an unseen, unassisted review verifies independence. Guided practice is dedicated and private. The practice switch preserves existing progress. All changes are planned, with V1 behavior unchanged when disabled.

Each skippable lesson targets 3–5 minutes and 2,500 Thai characters excluding code (soft guidance only). One objective, ≥1 worked example and one retrieval exercise. Split complex topics into ordered lessons. No timer or assessment solutions.

First valid lab acceptance or passed test-out starts configurable 72h default. Keep overdue available. Fixed 48h retry and one 72h provisional follow-up. Use unseen same-skill problems only. Keep original due date for invalid reviews, immediately available if due. Preserve void reasons, attempts and unique links. Wait when exhausted. Invalid qualifying evidence requires a valid replacement pass and fresh interval.

All three V2 levels are Qwen-only for separately qualified C and C++. One controlled regeneration on validation failure. Share 10 delivered AI replies per student/problem. Return 429 for exhausted quota or 503 for unavailable/unreliable output. No prepared fallback, charge or advancement on error. Practice continues.

Per language AND level, score final results after at most one retry, missing replies fail. Development ≥20 held-out samples and ≥85% human pass by Jan 10. Trial ≥100 and ≥90% human before student access. Both require ≥90% automated, ≥95% technical correctness and zero observed solution leaks.

Store student, type, version, accepted and withdrawn timestamps on backend. Current terms, privacy acknowledgement and research consent required for adults in pilot. Withdrawal of any required item stops pilot activity. AI training independent and optional, no training authorized by this change.

Use a provider-independent managed Judge0 CE adapter. Selection awaits owner approval after estimates, live checks and privacy review. Demo time shifts require explicit authorization in demo or test only. Adaptive timing is future work.

## Context

The owner revised 037–039 after the implementation review. This supersedes prepared V2 hints, guided reuse of assessments, seen-problem recovery, browser-only consent and prior evaluation gates. The [requirements](v2-requirements.md) govern. GRA-32 tracks documentation.

## Outcome / Next steps

Implement the [plan](../PLAN.md#v2-plan) in separate changes. No runtime, migration or provider approval is included. Verify both language gates separately and allow practice without AI. Review the trial calendar and provider terms before recruiting.
