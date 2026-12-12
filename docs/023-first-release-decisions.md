# 023 - First release decisions: v1 first, managed Judge0, Gemini deferred

Date: 2026-12-11
Type: Decision

## Summary

The project owner decided to finish the DSA lab tutor (v1) before starting the multi-course platform (v2), to use a managed Judge0 service for students, and to defer Gemini until after the first release. For Qwen level 2 hints, retune the prompt before changing any safety rule.

## Context

The public catalog reads the v2 tables while judging, progress, and hints read the legacy tables. `app/seed_first_lab.py` calls `platform_import_missing_dsa_catalog()`, so seeded content appears in both. Problems inserted by hand into the legacy tables appear in the public catalog only after that function runs. A first evaluation of the Qwen checkpoint ([022](022-qwen-hint-evaluation-harness.md)) rejected 4 of 6 level 2 hints.

## Outcome / Next steps

- Keep the legacy tables as the working v1 path. Do not port judging, progress, or hints to v2 or build multi-course features until v1 is ready. After loading content by hand, run `SELECT platform_import_missing_dsa_catalog();`.
- Managed Judge0 is the target for student code. Still needed from the owner: the provider, an API key, and a review of privacy, retention, and quotas. Then run `tests/test_live_judge0.py` against it with `LIVE_JUDGE0_URL` and the provider's language IDs.
- Gemini is out of the first release. Revisit it after release with a model, budget, key, and a policy on sending student code.
- Level 2 prompt: the owner chose to retune the wording only and keep the validators unchanged. First attempt (2026-12-11): adding "name a variable or line from the code and do not copy a whole line" to the level 2 guidance made results worse, from 13/18 to 11/18 replies passing and from 2 to 0 of 6 level 2 hints passing. The fine-tuned checkpoint does not follow extra instructions appended to its notebook-style prompt, so the change was reverted and not shipped. Next options for the owner: try other wordings (each run takes about two minutes on the local GPU), relax the grounding or code-quote rule, or address level 2 in the next fine-tune.
