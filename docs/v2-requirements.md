# Lab Tutor V2 requirements

- Status: **Planned.** Nothing on this page is built unless it says "V1, built".
- Approved on 2026-12-14 ([decision 037](037-v2-practice-loop.md)) and revised after review the same day (decisions [038](038-v2-review-outcomes.md) and [039](039-v2-final-review.md)).
- Submission deadline: end of February 2027.
- Tracking: [GRA-32](https://linear.app/graduate-project-ai-tutor/issue/GRA-32) and the V2 milestones in [PLAN.md](../PLAN.md#v2-plan).

This page is the single source of truth for V2 features and rules, including the [content specification](#content-specification), [model evaluation](#model-evaluation) and [privacy and retention](#privacy-and-retention). The [API contract](v2-api.md), the [database design](practice-schema.dbml), the [architecture](architecture.md) and the frontend's `docs/v2-frontend.md` follow it. If they disagree with this page, this page wins and the other document is a bug.

## What V2 is

V2 turns help into skill a student can use alone. After a student gets help on a skill, Lab Tutor checks days later, with a new problem and no in-app help, whether they can still do it. Each skill status links to the work that earned it.

The pitch: C and C++ data-structure practice in Thai that spots the specific mistake, has the student practise that part, and checks again later without help.

**Naming.** "V2" means this product version. The existing `subjects`, `learning_paths`, `learning_units` and related tables from migration 0009 are the **platform catalog schema** ([017](017-platform-schema-v2-migration.md)). V2 keeps them, does not extend them, and does not call them "V2" in new documents. New V2 tables use the `practice_` prefix. The product is **Lab Tutor**; **LabSpace** is the GitHub organisation.

**Words.** A **misconception** is a specific, named wrong idea that the backend can test for (code and tables also say "mistake"). An **assessment** is a review or a test-out. A problem is **seen** by a student when its content is first disclosed to them, not when it is scheduled.

## Scope

| In V2 | Later |
| --- | --- |
| Arrays labs from V1: Range Sum Queries first, then Array Maximum (**target: two skills**) | Other courses and subjects |
| Stretch: First Occurrence, then Check Non-decreasing | Badges, course builder, teacher views |
| C and C++ | Other languages |
| Rule-based decisions and prepared assessment problems | A trained model that decides what a student sees; AI-generated assessments |
| | Break your own code: the student writes an input they think will make their code fail |

Not a school or class-management system: no class rooms, no instructor dashboard, no confidence ratings.

## Features

| # | Feature | What the student gets | Reuses from V1 |
| --- | --- | --- | --- |
| 1 | Today's Practice | A short list of what to do next, each with a reason | Recommendation rules (`app/services/progress.py`) |
| 2 | Quick skill checks | Two or three optional predict-the-output or trace questions before a lab | None |
| 3 | Micro-lessons | One idea and one exercise, using PQ4R in short reading lessons where it fits | None |
| 4 | Thai AI tutor | Three hint levels, a chat for discussion and help with the student's own code | Hints, Gemini chat, Qwen service |
| 5 | Delayed review | A new problem on the same skill 3 days later, no in-app help | Editor, Run, Submit, Judge0 worker |
| 6 | Skill progress with evidence | Each skill's status and the work that earned it | Progress page |
| 7 | Mistake profile | Every core misconception and its state | None |
| 8 | Test-out | Strong students skip a skill's lesson and lab by passing unseen problems, usually two | Run, Submit, Judge0 worker |

## Business rules

Rule numbers are stable. R34 to R47 were added by decision 038 and R48 by decision 039.

### Skills and problems

- R1. A skill belongs to one course and has a fixed position. Range Sum Queries is the first skill.
- R2. Each skill has one **lab** problem, one **guided** easy problem (R22a), at least **three review** problems and two **test-out** problems, or more when two cannot cover every core misconception (R35). Review and test-out problems are different problems.
- R3. At least one test-out problem is medium difficulty.
- R4. Review and test-out problems are **assessment problems**. They are never listed in the public catalog. A student can read, run or submit one only through their own open assessment, or through guided practice that reuses it (R22a).

### Skill check and micro-lesson

- R5. A skill check is **optional** and has two or three questions. All correct: recommend going to the lab. Any wrong: recommend the micro-lesson, which the student may skip. Skipping the check is neither passing nor failing.
- R6. Expected answers to check items and lesson exercises stay in the backend. The browser receives only whether the answer was correct and an explanation. A check answer is compared after trimming it and collapsing runs of spaces, then by exact match.
- R7. A micro-lesson can be linked to one misconception. After a detection, the student is offered that lesson before hint level 2.

### Misconception diagnostics

- R8. Diagnostics use **marked hidden tests**: hidden tests that carry the wrong output each covered misconception would produce. They run inside the normal judging of a full submission. There is no separate run, waiting state or extra polling. Run requests are never diagnosed.
- R9. Each submission gets one result per misconception that the problem covers. Misconceptions are evaluated independently.

| Result | Meaning |
| --- | --- |
| **Detected** | All marked tests for the misconception printed its wrong pattern |
| **Not detected** | All marked tests for the misconception passed |
| **Inconclusive** | Mixed or unexpected output, a runtime error, a timeout, or an infrastructure failure during an attempted check |
| **Not checked** | A Run, a compilation failure, no applicable marked tests, or the diagnostic tests never started |

Only **Detected** is shown to the student as a diagnosis. Inconclusive and Not checked never replace earlier Detected or Not detected evidence.

- R10. Range Sum Queries counts positions from 0 and includes both ends (`0 ≤ l ≤ r < n`, from `app/seed_first_lab.py`). Its two core misconceptions are **right end left out** and **left end left out**. The test inputs, expected outputs and patterns are private content (R46). The inputs that an earlier draft of this page published are retired: they remain in public Git history and must not be used.

### Misconception status and review selection

- R37. Misconception status is separate from skill status. Every core misconception of a skill has one state, listed even when nothing was detected:

| State | When |
| --- | --- |
| **Not assessed** | Never Detected, and no assessment has cleared it |
| **Active** | The latest Detected or Not detected result is Detected |
| **Awaiting verification** | Detected before; the latest such result is Not detected, but no assessment has cleared it since its latest Detected result |
| **Cleared** | An assessment cleared it, and it has not been Detected since |

An assessment **clears** a misconception only if a problem of the assessment covers it, that problem is accepted, the accepted submission itself is Not detected for it, and no submission anywhere in the assessment detects it. A later Detected result makes it active again. Guided practice and recovery attempts on seen problems do not clear it. Passing an assessment and clearing a misconception are different outcomes.
- R38. The review problem is chosen when the review **starts**, from the student's misconception states at that time: among unseen review problems, prefer those covering the most misconceptions that are active or awaiting verification, then the lowest position. If no unseen problem covers one, offer another unseen review problem. It can complete the review, and the state is unchanged.

### Hints and AI help

- R11. Hints are **three levels** per problem, requested by the student in order and never shown automatically. For C++, **Qwen** generates them once it passes the hint evaluation (R44). **Prepared hints** are used for C, and whenever Qwen is unavailable, fails validation or has not passed.
- R12. When the student's latest judged submission on the problem has a Detected result, the **current misconception** is given to Qwen as context, so the hint is about the student's own code. When several are detected, the current one is the first in the content's authored priority order. It is chosen again after every judged submission. A level can also have a prepared **misconception-specific version**, used as the fallback in place of the general one.
- R13. **Gemini** answers discussion questions in the problem chat: concepts, approach, reading the problem. V1 built the chat; it is off on staging ([028](028-tutor-chat-design.md)). Discussion mode never receives the student's code.
- R14. **Code help** is the chat mode for questions about the student's own code. It never writes the corrected code. Qwen serves C++ if it passes the code help evaluation (R44). Gemini serves C, and C++ if Qwen fails, only if Gemini passes the same evaluation (R45). If neither passes for a language, code help is off for that language. Only code help mode ever accepts code.
- R15. AI context includes the skill name and any detected misconception. It never includes hidden tests, their inputs or outputs, patterns, answer keys, names, emails or IDs.
- R16. Every **successfully delivered** AI reply within a problem, hint or chat, from any model, counts toward **10 per student per problem**. Failed or rejected generations do not count. Prepared hints are always free, **including after the 10 are used**. The exact hint text shown is saved, so history never changes.
- R17. Qwen replaces Gemini for **discussion** only if it passes the same human review at least as well as Gemini ([GRA-11](https://linear.app/graduate-project-ai-tutor/issue/GRA-11)).
- R18. While a student has an **open assessment** on a skill, hints, both chat modes, their histories and micro-lessons are refused for **every problem of that skill**, and that skill's misconception results are hidden. The server enforces this (**P3**). It cannot stop help from outside the site, so the status says "without in-app hints".

### Skill status

- R19. Status values:

| Code | Shown as | Set when |
| --- | --- | --- |
| `not_started` | Not started | The skill is not started (R42) |
| `practising` | Practising | Started and not yet passed; or failed a review |
| `solved_with_help` | Solved with help | Passed the lab after help (R20) |
| `solved_review_pending` | Solved, review pending | Passed the lab with no help |
| `tested_out_review_pending` | Tested out, review pending | Passed the test-out |
| `independent` | Solved without in-app hints | Passed a review. Provisional while R48 applies; otherwise final in V2 |

| From | Event | To |
| --- | --- | --- |
| `not_started` | A start trigger (R42) | `practising` |
| `practising`, never passed | First accepted lab submission, after help | `solved_with_help` |
| `practising`, never passed | First accepted lab submission, without help | `solved_review_pending` |
| `practising` | Test-out passed | `tested_out_review_pending` |
| Any of the three passed statuses, or `practising` | Review passed | `independent` |
| Any of the three passed statuses, or provisional `independent` | Review failed | `practising` |

A void assessment (R40) changes nothing. After a failed review, only a passed review moves the status on.

- R20. **Help** is problem-specific: any hint level, prepared or generated, and any delivered AI reply within the lab, in either chat mode (**P8**), before the lab's first accepted submission. Skill checks, micro-lessons and other general teaching are not help, before or after a submission.
- R21. Every status change stores what caused it: a submission, check answer, lesson completion, hint, AI reply or assessment. The progress page shows it as evidence: a short summary that never includes source code.
- R42. A skill **starts** at the first of: answering a skill-check question, completing its micro-lesson, a Run or Submit on its lab, a hint or delivered AI reply on its lab, or starting its test-out. Opening a page does not start it.

### Delayed review

- R22. A failed review sets the skill to `practising` and offers the micro-lesson. After the student's **first** failed review of the skill, a new review is scheduled 2 days later, if an unseen review problem exists.
- R22a. After the **second and each later** failed review of the skill, the micro-lesson is followed by **guided practice**: the skill's guided problem, where hints and AI help are allowed. A review problem the student has already attempted may also be reused as guided practice. After guided practice is accepted, a review on an unseen problem is scheduled 2 days later, if one exists. Guided practice is also offered when a first failure leaves no unseen review problem. A void assessment is not a failure.
- R41. When no unseen review problem is left, the skill shows **awaiting independent verification**: a note on `practising`, a review-pending status or provisional `independent`, not a new status and not a failure. Other learning continues. Review problems published later become eligible.
- R23. A review is due **3 days** after the first accepted lab submission or a passed test-out. Three days is a starting value to adjust after the pilot.
- R24. A review uses a review problem the student has not seen. The only exception is a recovery attempt (R40). A problem used in guided practice is never fresh assessment evidence.
- R25. Passing means an accepted full submission on the review problem.
- R26. For the demo, an admin can move a student's review dates forward (how: **P1**).
- R48. When a review is passed and, once it is settled, a misconception of the skill is still active or awaiting verification, the status is `independent` but **provisional**, and one follow-up review is scheduled 3 days later if an unseen review problem exists. It is no longer provisional once no misconception of the skill is active or awaiting verification after the follow-up. If the follow-up is passed and one still is, the status stays provisional and no further review is scheduled. A failed follow-up is a failed review (R22).

### Assessment time limit and failures

- R39. An assessment expires **2 hours** after it starts (configurable). The backend enforces this; reloading or signing out does not reset it. A submission received before expiry counts even if judging finishes later. The student may finish early. At expiry, unsolved problems count as failed, subject to R40.
- R40. If a submission received in time ends in an **infrastructure failure** and its problem is still unsolved, the assessment is **void**, not failed. A void test-out does not use up the student's test-out. Accepted problems in a multi-problem assessment stay accepted. The replacement uses another suitable unseen problem; if none exists, the student gets a **recovery attempt** on the voided problem. A recovery pass can complete the assessment, and can earn `independent` only if the student had no hint or delivered AI reply on any problem of the skill since the void. It is recorded as a recovery pass, is not fresh unseen evidence and does not clear a misconception.

### Test-out

- R27. Test-out is offered while a skill is not started (R42), including by a button on the Progress page. Every problem of the test-out must pass with no help.
- R28. If all pass, the skill's lesson and lab are skipped and a review is scheduled (R23).
- R29. If any fails, the student continues on the normal path (optional check, lesson, lab). A detection offers its micro-lesson.
- R30. Nothing is ever locked, and no skill is a prerequisite of another. A student who tested out can still open the lab. One test-out per skill (**P6**), not counting void ones.

### Today's Practice

- R31. Items are built by rules and each has a one-sentence Thai reason.
- R32. Order: an open assessment to resume, reviews that are due, a skill in progress (guided practice counts as one), then the next skill (with a test-out offer if R27 applies). At most 3 items (**P5**).

### V1 activity

- R43. Removed (decision 039). There is no backfill: V1 has been used only for development and testing, with no real students, so V2 reads no V1 activity. Every skill starts `not_started`.

### Pilot

- R33. Report how many students passed the review and how many had a misconception detected again. With 10–20 students, present these as observations, not proof.

## Content specification

Each skill's lab exists from V1. For the two-skill target, each needs one guided, at least three review and at least two test-out problems (**at least 12 new problems**), check questions, lessons, prepared hints and marked tests, and an authored priority order of its misconceptions.

- R34. Each skill defines at least one **core misconception**. Array Maximum's is starting the maximum at zero, which fails when every value is negative.
- R35. Coverage:
  - the skill's lab covers all of its core misconceptions;
  - each core misconception is covered by at least two different review problems;
  - the test-out problems together cover all core misconceptions;
  - a problem may cover several, and a review problem need not cover all of them.
- R36. A content validation script checks content before it is loaded for students, and refuses it if any check fails:
  - the counts in R2, the difficulty rule in R3, two or three check questions, and three prepared hint levels on lab and guided problems;
  - the coverage rules in R35;
  - at most 20 test cases per problem (the V1 judge limit; marked tests count);
  - each pattern differs from the expected output;
  - the reference solution is accepted with every misconception Not detected;
  - intentionally wrong solutions, several per misconception in C and in C++, fail the hidden tests and are Detected on every problem that covers it, without falsely detecting another.
- R46. Assessment problems, marked tests and their patterns, check answers and lesson answers are **private content**. They are kept outside the public repositories and loaded by a command. Automated tests use made-up content. V1 lab hidden tests are already public and stay so; marked tests added to a V1 lab are private, and use a position range that the public seed never uses, because the seed skips positions that already exist.

## Model evaluation

Each capability has its own backend setting (Qwen hints, and code help for each language and model). It is off by default and turned on only after that capability has passed.

Go/no-go date: **2027-01-10**. A capability that has not passed by then is treated as failed and uses its fallback. Hints and code help are separate capabilities: passing one does not pass the other. Fix the chat redaction bug ([GRA-30](https://linear.app/graduate-project-ai-tutor/issue/GRA-30)) before evaluating either model.

- R44. Qwen is enabled for a capability only if all of these hold:

| Requirement | Qwen hints | Code help |
| --- | --- | --- |
| Full-solution leakage, including in words | None observed | None observed |
| Held-out examples | At least 20 per level | 20 free-form questions |
| Automated validation | At least 90% at each level on its own | V1 reply checks |
| Usefulness | Human review | At least 16 of 20, and no worse than Gemini |
| Human review | Correctness, usefulness, grounding, leakage | Correctness, usefulness, grounding, leakage |
| Hosting | Authenticated; at most 60 s including cold start | Same |

Measure normal and cold-start latency separately. Hint examples include ones with a detected misconception as context.

- R45. Gemini serves as code help only if it independently passes the code help column (the comparison with itself aside), for each language it will serve. If Qwen fails hints, use prepared hints. If neither model passes code help, leave it off for the initial release.

Both models follow the same assessment restrictions (R18), context limits (R15) and answer-leakage policy. Discussion chat keeps its own review ([029](029-tutor-chat-evaluation.md)).

## Privacy and retention

V1 rules continue: session cookie, origin check on writes, owner checks on every student record, Run uses visible examples only, and Submit sends hidden inputs to Judge0 while expected outputs stay in the backend. V2 adds:

- Private content (R46) never reaches the browser or an AI model. Marked tests run through the same isolated judge as other hidden tests, never the API process.
- Student code reaches Qwen only from the backend.
- R47. Before students use it, each provider that receives student code (the managed Judge0, Gemini and Modal) needs a privacy and retention review. Students see a consent notice naming the providers. The pilot is for adults only. Student code is not written to logs the team controls. Pilot data is deleted or anonymised after the project. This replaces, for pilot data, the indefinite retention in [018](018-first-release-agreements.md).
- Gemini's free tier may be reviewed by people and used to improve Google's products ([028](028-tutor-chat-design.md)). It may not pass the review in R47.
- Real students are not judged on public Judge0 CE. A managed Judge0 is required first ([GRA-5](https://linear.app/graduate-project-ai-tutor/issue/GRA-5)).

## Added details

P1–P8 were added while writing and approved on 2026-12-14. Decision 038 updated P3, P4, P6, P7 and P8.

| # | Detail | Why |
| --- | --- | --- |
| P1 | R26's date change is a backend command run by the team, not a button on the website | A public button could let anyone move dates |
| P2 | Assessment problems are left out of progress totals and recommendations | Otherwise totals change when a review opens |
| P3 | Hint, chat and lesson requests for a skill with an open assessment return 409 | Enforces R18 on the server, not only in the UI |
| P4 | The student picks "discuss" or "my code" in the chat; no automatic routing. Both share one visible history | Simpler to build and to explain than a classifier |
| P5 | Today's Practice shows at most 3 items | Keeps the list short |
| P6 | One test-out per skill; a void one does not count | Stops students guessing through test-out problems |
| P7 | V2 is behind a `PRACTICE_LOOP` setting, off by default. With it off, V1 routes behave as before | V1 keeps working while V2 is built |
| P8 | Every delivered AI reply within the lab counts as help, whatever the mode or model | One rule students can understand |

## Ownership

Yoshi: AI and backend. Pem: frontend and content. Yoshi reviews the content.

## Open decisions

| Decision | Status on 2026-12-14 | Needed by |
| --- | --- | --- |
| When the replacement for a void assessment is due, and when a review on a newly published problem is due | Open | GRA-38 |
| Whether guided problems appear in the public catalog while `PRACTICE_LOOP` is off | Open | GRA-34 |
| Pass mark for the human review of Qwen hints | Open | Before 2027-01-10 |
| Whether consent (R47) is recorded by the backend or only in the browser, as V1 chat does | Open | Before the trial |
| Length and content limits for micro-lessons | Open | GRA-34 |
| Whether 3 days fits the trial dates in February | Open | V2-E planning |
| Managed Judge0 provider, key and privacy review | The owner is looking for a provider | Before the trial |

## Risks

| Risk | Effect | Mitigation |
| --- | --- | --- |
| 2027-01-10 needs the Range Sum flow, the redaction fix, hosted Qwen and the evaluation sets with human review | The date is missed | Start hosting and evaluation content first; fallbacks in R44 and R45 |
| Content load: at least 12 new problems with tests, patterns, checks and lessons, owned by one person | Two skills slip | Finish Range Sum completely before Array Maximum |
| Level 2 Qwen hints have often failed validation ([022](022-qwen-hint-evaluation-harness.md)), and appended instructions made results worse ([023](023-first-release-decisions.md)) | Hints fall back to prepared ones | Evaluate with misconception context early |
| Qwen runs only with a loopback frontend origin (`app/core/config.py`); its service has no authentication and only produces hints | No Qwen on staging | Host on Modal with authentication; build the code help route |
| Gemini free tier: 18+ only, prompts may be reviewed | May fail R47 | Review early; consider the paid tier |
| Public Judge0 CE receives hidden test inputs | Not acceptable for real students | Managed Judge0 before the trial |
| Marked tests may label a different bug as a misconception | Wrong diagnosis shown | Require all marked tests (R9); wrong-solution checks (R36) |
| 3-day review in a short trial | Few students reach a review | Start the trial early in February; admin date change for the demo |
