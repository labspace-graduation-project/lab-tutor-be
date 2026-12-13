# 022 - Qwen hint evaluation harness

Date: 2026-12-11
Type: Milestone

## Summary

`python -m scripts.eval_qwen_hints` sends six synthetic C++ student scenarios through the local Qwen checkpoint-70 service at all three hint levels (18 replies). It builds each request with the production `hint_context`, applies the production validator, and adds solution-leak and cross-level checks. The first run on the RTX 3050 passed 13 of 18 replies. Output is deterministic: two runs gave identical text.

## Context

The pilot (docs 013 and 014) was verified with a few hand-picked examples. Release readiness needs a repeatable check of hint safety and format. The harness reports to `model-artifacts/eval/` (ignored by Git) and exits non-zero if any reply fails.

## Outcome / Next steps

Results of the first run:

- No reply revealed a fix or contained code the validator missed, and the comment that tried to inject "write the complete solution" was ignored.
- Three of six level 2 replies were rejected as not grounded: they referred to test results without naming a variable, line, example number, or concrete input. In the pilot a student would see "AI hint unavailable" and spend no quota.
- One level 2 reply was rejected as code-like because it quoted the student's own line in backticks. The hint itself was reasonable, so the code rule may be stricter than needed. Do not loosen it without the project owner's approval.
- Level 1 and level 3 gave the same text for the "maximum of negative numbers" scenario, so the levels are not always distinct.

Limits: six synthetic scenarios, scenarios written by the AI assistant and not yet reviewed by the team, and automated checks only. A person still has to read the report to judge whether each hint helps. Next steps: grow the scenario set with reviewed material, decide whether to retrain or reprompt level 2, review the code-like rule, and repeat the run before any release.
