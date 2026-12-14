# 038 - V2 review outcomes

- Date: 2026-12-14
- Type: Decision

## Summary

The project owner reviewed the V2 documents before merging and settled how diagnostics, assessments, help, tutoring models, content and data work. The full rules are in [v2-requirements.md](v2-requirements.md). This record supersedes the parts of earlier records listed below. [GRA-32](https://linear.app/graduate-project-ai-tutor/issue/GRA-32)

## Context

[037](037-v2-practice-loop.md) approved V2. Reviewing its documents against the code found that assessment problems could not be judged under the V1 publication rule, probes were tied to a skill although they ran on different problems, help stayed reachable during a review, and probe values were published in a public repository.

### What this supersedes

| Earlier | Superseded part |
| --- | --- |
| [037](037-v2-practice-loop.md), decision 2 | "About four Arrays skills" becomes a target of two |
| 037, decision 3 | Two private probes and "not sure" become marked hidden tests and four results |
| 037, decision 5 | "Hints are the three prewritten levels" becomes Qwen hints with a prepared fallback |
| 037, decision 6 | C gets code help from Gemini only if Gemini passes the evaluation |
| 037, guided practice (Outcome) | It no longer waits until every review problem is failed; it follows the second failed review (R22a) |
| [028](028-tutor-chat-design.md) | For V2: hints are not prewritten only, and discussion chat no longer receives the student's code |
| [018](018-first-release-agreements.md) | Indefinite retention no longer applies to pilot data |

Earlier records are left unchanged.

The decisions are:

1. Diagnostics are marked hidden tests run in the normal judging pass, with the results Detected, Not detected, Inconclusive and Not checked, one per misconception per submission. The separate probe run is dropped.
2. **Coverage rule** (called "D2" during the review; no earlier written source was found in either repository or in Linear): the lab covers all core misconceptions; each skill has at least three review problems; each core misconception is covered by at least two of them; the test-out problems together cover all of them; a validation script enforces this.
3. Every skill defines at least one core misconception. Misconception status is separate from skill status, with the clearing rule in R37.
4. Qwen is the primary C++ hint generator once it passes. Prepared hints are the fallback, cover C, and are free.
5. Code help and hints are evaluated separately, with a go/no-go on 2027-01-10. Gemini is a code help fallback only if it passes too.
6. Skill checks are optional. General teaching is not help; hints and every delivered AI reply within the lab are.
7. Assessments expire after 2 hours, block in-app help for the whole skill, and are void on infrastructure failure.
8. Private content stays outside the public repositories.
9. The delivery target is two skills, Range Sum Queries then Array Maximum; four is a stretch.
10. Providers that receive student code need a review and consent; the pilot is for adults; pilot data is deleted or anonymised afterwards.
11. Yoshi takes AI and backend, Pem takes frontend, and both share content.

## Outcome / Next steps

- Requirements, API, schema, architecture and plan are updated. Nothing is built.
- Open decisions are listed in [v2-requirements.md](v2-requirements.md#open-decisions).
- The unmerged branch `docs/level-2-finetune-decision` holds a record numbered 024 about level 2 hints. Reconcile it with decision 4 before merging it.
