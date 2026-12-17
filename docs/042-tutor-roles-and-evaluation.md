# 042 - Prepared hints, tutor roles, evaluation plan and second skill

- Date: 2026-12-17
- Type: Decision

## Summary

The project summary of 2026-12-17 changes five parts of V2. This record supersedes the conflicting parts of [040](040-learning-cycle.md) and of decisions 037–039. Everything stays planned. Nothing here is built.

1. **Hints are prepared.** Each lab and guided problem has three prepared hint levels, written in advance, from broad to specific. Each level has one text that must fit both C and C++. A hint request calls no model, uses no AI quota and has no model gate. Students still ask for hints themselves, one level at a time, and hints stay off during an open assessment.
2. **Tutor roles.** Gemini answers discussion questions. The fine-tuned main model, starting from Qwen3-4B and hosted on Modal, answers questions about the student's own code. The fine-tuned model replaces Gemini for discussion only if it is good enough. Still open: making Gemini the main tutor and using the fine-tuned model for another task.
3. **Evaluation plan.** The advisor approved this plan on 2026-12-16. It replaces the 040 gates (≥85% and ≥90% human pass, ≥120 and ≥600 ratings, a Qwen-only pin). Fine-tune Qwen, Gemma and Llama on the same training data. Choose the best teacher on a validation set. Then compare three tutors with AI-simulated students on 50 buggy programs. The main metric is the percentage of programs fixed without the AI giving the answer.
4. **Ownership.** The two students have not divided the work. Owners in `PLAN.md` and Linear are provisional.
5. **Second skill.** A sorting skill replaces Array Maximum as the second V2 skill. Its problem, lab and core misconceptions are not defined yet.

## Context

The [project summary](https://claude.ai/artifact/7zFME93FiSrUtZv4pvSejd) records the advisor's evaluation feedback: the base model probably finds the wrong line well already, so that is not measured. The work should test several models instead of one, and it needs numbers that show the built system beats the base model. On 2026-12-17 the owner chose to follow the summary on all four conflicts with 040: prepared hints, a new evaluation plan, no agreed split of work, and sorting as the second skill.

### Evaluation plan

| Step | What |
| --- | --- |
| 1 | Fine-tune Qwen, Gemma and Llama on the same training data. Choose the best teacher on the validation set, not on the 50 reported programs |
| 2 | Put the chosen model into Lab Tutor and check that it works |
| 3 | AI-simulated students (4 types) each fix 50 buggy programs with one of three tutors. A: the base model alone. B: Lab Tutor, meaning the fine-tuned model inside the system. C: the same system without fine-tuning |
| 4 | Measure the percentage of programs fixed without the AI giving the answer |
| 5 | Two human raters score teaching quality blind |
| 6 | Pilot with 5–15 real students, then a retest without AI after 3 days |
| 7 | B better than A shows Lab Tutor works. B better than C shows fine-tuning helps |

**Success.** A simulated student resubmits through Judge0 to the hidden tests at most 5 times. A program counts as fixed only if it passes and the AI did not give the answer. A failure counts as not fixed, whether or not the AI gave the answer.

**Giving the answer** means the AI gave a corrected line of code, named the correct operator or value, or stated the fix directly in words. Pointing at a line or asking a leading question does not count. A second LLM labels every reply with this rule. People recheck a random sample, and the report gives the agreement rate.

**Safeguards.** A, B and C use the same base model. A also gets the no-answer prompt, so the baseline is not set up to lose. Add a no-tutor group, because simulated students may fix some programs alone. The simulated student is never the tutor model. Run each program 3 times, report confidence intervals and fix in advance the improvement that counts as success. The real-student pilot is only a pilot and does not prove that students learn more.

## Outcome / Next steps

- [v2-requirements.md](v2-requirements.md) rules R11–R17, R36, R44–R45 and R46, the [API contract](v2-api.md), [architecture](architecture.md), [practice tables](practice-schema.dbml), `PLAN.md` and Linear follow this record. Tracked by [GRA-32](https://linear.app/graduate-project-ai-tutor/issue/GRA-32).
- Prepared V2 hints reuse the V1 `problem_hints` table (problem and level, no language column). No new table and no migration. Migration 0013 is unchanged. Separate C and C++ text would need a schema change and is not planned.
- Training runs on Colab using the 200 monthly compute units of Google AI Pro. The main model is served on Modal ($30 free credit a month). Simulated students and the answer checker use the free Gemini API, with synthetic data only.
- Open: whether Gemini becomes the main tutor; the split of work; the sorting problem and its misconceptions; the success threshold to fix before the experiment.
