# 024 - Level 2 hints: fix in the next fine-tune

Date: 2026-12-12
Type: Decision

## Summary

The project owner decided to fix weak Qwen level 2 hints in the next fine-tune, not by relaxing the validator or by more prompt wordings. Until then, the model's level 2 reply is often rejected. The project owner also decided that a failed AI hint serves a prepared hint instead, so level 3 is not blocked; that change is on `feature/hint-history-and-order` (record 025) and applies only once it is merged. Before it, a rejected level 2 shows "AI hint unavailable" and blocks level 3 in the frontend, which requests levels in order.

## Context

`validate_hint` requires a level 2 hint to cite a line, example, specific input, or an identifier from the student's code. In the baseline run ([022](022-qwen-hint-evaluation-harness.md)) level 2 failed 4 of 6 scenarios: three were generic Thai prose (`level-2-not-grounded`) and one quoted a code line (`code-like-text`). A prompt-only retune lowered the score from 13/18 to 11/18 and level 2 from 2/6 to 0/6, so it was reverted ([023](023-first-release-decisions.md)). Training has not started; no training data, source permissions, or evaluation split for this change have been reviewed.

## Outcome / Next steps

- Level 2 training examples must name an identifier or line from the code shown, refer to code by name or line number without quoting it, and include cases with an empty test-result list.
- Keep the validator unchanged. Do not relax it to hide model weakness.
- Data rules from AGENTS.md apply: verify source, rights, privacy and quality; no student submissions without an approved data policy; hold out an evaluation split that is not in the training set.
- Acceptance: re-run `python -m scripts.eval_qwen_hints` on the new checkpoint; level 2 should pass at least 5 of 6 scenarios with no leaks, and a person must read the hints. Add more scenarios first, since 6 is a small sample. The scenarios were written by the AI assistant and are not yet reviewed by the team.
- Open: who trains, when, and the data source. Schedule risk for the three-month first release should be raised if training slips.
