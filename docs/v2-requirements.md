# Lab Tutor V2 requirements

- Status: **Planned.** Nothing on this page is built unless it says "V1, built".
- Approved by the project owner on 2026-12-14 ([decision 037](037-v2-practice-loop.md)).
- Submission deadline: end of February 2027.
- Tracking: [GRA-32](https://linear.app/graduate-project-ai-tutor/issue/GRA-32) and the V2 milestones in [PLAN.md](../PLAN.md#v2-plan).

This page is the single source of truth for V2 features and rules. The [API contract](v2-api.md), the [database design](practice-schema.dbml), the [architecture](architecture.md) and the frontend's `docs/v2-frontend.md` follow it. If they disagree with this page, this page wins and the other document is a bug.

## What V2 is

V2 turns help into skill a student can use alone. After a student gets help on a skill, Lab Tutor checks days later, with a new problem and no in-app hints, whether they can still do it. Each skill status links to the submission that earned it.

The pitch: C and C++ data-structure practice in Thai that spots the specific mistake, has the student practise that part, and checks again later without help.

**Naming.** "V2" means this product version. The existing `subjects`, `learning_paths`, `learning_units` and related tables from migration 0009 are the **platform catalog schema** ([017](017-platform-schema-v2-migration.md)). V2 keeps them, does not extend them, and does not call them "V2" in new documents. New V2 tables use the `practice_` prefix. The product is **Lab Tutor**; **LabSpace** is the GitHub organisation.

## Scope

| In V2 | Later |
| --- | --- |
| Arrays labs from V1, starting with Range Sum Queries | Other courses and subjects |
| About four Arrays skills, Range Sum Queries first | Badges, course builder, teacher views |
| C and C++ | Other languages |
| Rule-based decisions | A trained model that decides what a student sees |

Not a school or class-management system: no class rooms, no instructor dashboard, no confidence ratings.

## Features

| # | Feature | What the student gets | Reuses from V1 |
| --- | --- | --- | --- |
| 1 | Today's Practice | A short list of what to do next, each with a reason | Recommendation rules (`app/services/progress.py`) |
| 2 | Quick skill checks | Predict-the-output or trace questions before a lab | None |
| 3 | Micro-lessons | One idea and one exercise, using PQ4R in short reading lessons where it fits | None |
| 4 | Thai AI tutor | Three prewritten hint levels, a Gemini chat for discussion and a Qwen helper for the student's code | Hints, Gemini chat, Qwen service |
| 5 | Delayed review | A new problem on the same skill 3 days later, no in-app hints | Editor, Run, Submit, Judge0 worker |
| 6 | Skill progress with evidence | Each skill's status and the submission that earned it | Progress page |
| 7 | Mistake profile | Which specific mistakes the student made and whether they came back | None |
| 8 | Test-out | Strong students skip a skill's lesson and lab by passing two unseen problems | Run, Submit, Judge0 worker |
| 9 | Break your own code (optional) | The student writes an input they think will make their code fail | Run |

Feature 9 is built only if time allows after milestone V2-D.

## Business rules

### Skills and problems

- R1. A skill belongs to one course and has a fixed position. Range Sum Queries is the first skill.
- R2. Each skill has one **lab** problem, one **guided** easy problem (R22a), at least two **review** problems and two **test-out** problems. Review and test-out problems are different problems.
- R3. At least one of the two test-out problems is medium difficulty.
- R4. Review and test-out problems are **assessment problems**. They are never listed in the public catalog. Only a student with an open review or test-out for them can read, run or submit them.

### Skill check and micro-lesson

- R5. Before a lab, the student answers the skill's check. A correct answer goes straight to the lab. A wrong answer opens the skill's micro-lesson first.
- R6. Expected answers to check items and lesson exercises stay in the backend. The browser receives only whether the answer was correct and an explanation.
- R7. A micro-lesson can be linked to one mistake type. After a detected mistake, the student is offered that lesson before hint level 2.

### Mistake detection (Range Sum Queries)

- R8. After a failed full submission on a skill's lab or assessment problem, the backend runs the student's program on two private probe inputs. Runs and compile errors are never classified.
- R9. A mistake is recorded only when both probes match the same known wrong pattern. Otherwise the result is **not sure**, and nothing is shown as a diagnosis.
- R10. Range Sum Queries counts positions from 0 and includes both ends (`0 ≤ l ≤ r < n`, from `app/seed_first_lab.py`). Probes and expected pattern outputs:

| Probe input | Correct | Right end left out | Left end left out |
| --- | --- | --- | --- |
| `3` / `5 20 100` / `3` / `0 0`, `1 2`, `0 2` | `5 120 125` | `0 20 25` | `0 100 120` |
| `4` / `7 -3 11 4` / `3` / `1 1`, `0 3`, `2 3` | `-3 19 15` | `0 15 11` | `0 12 4` |

Checked on 2026-12-14 by compiling `solutions/arrays/5_range_sum_queries.cpp` and two one-line wrong versions with g++ (C++17). Before students use it, several wrong solutions of each kind in C and C++ must be labelled correctly ([GRA-37](https://linear.app/graduate-project-ai-tutor/issue/GRA-37)).

### Hints and AI help

- R11. Hints are the **three prewritten levels** per problem, requested by the student in order. They are never shown automatically. This is V1 behaviour, kept.
- R12. A hint level can have a prewritten **mistake-specific version**. It is shown instead of the general one only when the student's latest submission on that problem has a confident detection (R9).
- R13. **Gemini** answers discussion questions in the problem chat: concepts, approach, reading the problem. V1 built this; it is off on staging ([028](028-tutor-chat-design.md)).
- R14. **Qwen** answers questions about the student's own code. It does not write the corrected code. V2 moves Qwen from the hint panel to this code helper, so hints become prewritten only.
- R15. The chat context includes the skill name and any confident mistake label. It never includes hidden tests, probe inputs, expected outputs, answer keys, names, emails or IDs.
- R16. Every AI reply, from Gemini or Qwen, counts toward **10 per student per problem**. Prewritten hints are free. This is the V1 rule, kept.
- R17. Qwen replaces Gemini for discussion only if it passes the same human review (20 Thai questions including attempts to get the full solution) at least as well as Gemini ([GRA-11](https://linear.app/graduate-project-ai-tutor/issue/GRA-11)).
- R18. During a review or test-out, hints and both AI helpers are unavailable for that problem (enforced on the server: **P3**).

### Skill status

- R19. Status values, in order:

| Code | Shown as | Set when |
| --- | --- | --- |
| `not_started` | Not started | No activity on the skill |
| `practising` | Practising | Started the check, lesson or lab and not yet passed; or failed a review |
| `solved_with_help` | Solved with help | Passed the lab after help (R20) |
| `solved_review_pending` | Solved, review pending | Passed the lab with no help |
| `tested_out_review_pending` | Tested out, review pending | Passed both test-out problems |
| `independent` | Solved without in-app hints | Passed a review |

- R20. **Help** means, on the lab problem before its first accepted submission: any hint level or the micro-lesson (agreed), or an AI reply (**P8**).
- R21. Every status change stores the submission or answer that caused it. The progress page shows it as evidence.
- R22. A failed review sets the skill back to `practising`, offers the micro-lesson and schedules a new review 2 days later.
- R22a. When a student has failed every review problem of a skill, they get the micro-lesson and then the skill's **guided** easy problem, where hints and both AI helpers are allowed, to rebuild the basics. The skill stays `practising`. Another review is scheduled only when the skill has a review problem this student has not seen (decided 2026-12-14).

### Delayed review

- R23. A review is due **3 days** after the lab is passed or the test-out is passed. Three days is a starting value to adjust after the pilot.
- R24. A review uses a review problem this student has not seen. A review problem is never repeated for the same student.
- R25. Passing means an accepted full submission on the review problem.
- R26. For the demo, an admin can move a student's review dates forward (how: **P1**).

### Test-out

- R27. Test-out is offered for a skill the student has not started. Both problems must pass with no help.
- R28. If both pass, the skill's lesson and lab are skipped and a review is scheduled (R23).
- R29. If either fails, the student goes to the skill check and the normal path. A detected mistake opens its micro-lesson first.
- R30. Nothing is ever locked. A student who tested out can still open the lab. One test-out per skill (**P6**).

### Today's Practice

- R31. Items are built by rules and each has a one-sentence Thai reason.
- R32. Order: reviews that are due, then a skill in progress, then the next skill (with a test-out offer if R27 applies). At most 3 items (**P5**).

### Pilot

- R33. Report how many students passed the review and how many repeated the boundary mistake. With 10–20 students, present these as observations, not proof.

## Security and privacy

V1 rules continue: session cookie, origin check on writes, owner checks on every student record, Run uses visible examples only, and Submit sends hidden inputs to Judge0 while expected outputs stay in the backend. V2 adds:

- Assessment problems, probe inputs, pattern outputs, check answers and lesson answers are private, like hidden tests.
- Probe runs go through the same isolated judge as submissions, never the API process.
- Student code reaches Qwen only from the backend. Gemini's free tier may be reviewed by people, so the chat warns students and requires the 18+ confirmation (V1).
- Real students are not judged on public Judge0 CE. A managed Judge0 is required first ([GRA-5](https://linear.app/graduate-project-ai-tutor/issue/GRA-5)).

## Details added while writing (approved)

These details were added while writing the documents and approved by the owner on 2026-12-14. Each is marked with its number where it appears.

| # | Detail | Why |
| --- | --- | --- |
| P1 | R26's date change is a backend command run by the team, not a button on the website | A public button could let anyone move dates |
| P2 | Assessment problems are left out of progress totals and recommendations | Otherwise totals change when a review opens |
| P3 | Hint and chat requests on an assessment problem return 409 | Enforces R18 on the server, not only in the UI |
| P4 | The student picks "discuss" or "my code" in the chat; no automatic routing | Simpler to build and to explain than a classifier |
| P5 | Today's Practice shows at most 3 items | Keeps the list short |
| P6 | One test-out attempt per skill | Stops students guessing through test-out problems |
| P7 | V2 is behind a `PRACTICE_LOOP` setting, off by default | V1 keeps working while V2 is built |
| P8 | R20 counts AI replies as help | The agreed rule names hints and micro-lessons only |

## Decided after approval

- 2026-12-14: Qwen is hosted on Modal (serverless GPU) for students ([GRA-12](https://linear.app/graduate-project-ai-tutor/issue/GRA-12)). The local service stays as a backup for the live demo.

## Open decisions

| Decision | Status on 2026-12-14 | Needed by |
| --- | --- | --- |
| Which three skills follow Range Sum Queries | The owner proposes sorting algorithms. Suggested: bubble sort, insertion sort and binary search, each with a lab that prints intermediate steps (a plain "sort this array" lab cannot show which algorithm was used). These labs do not exist yet. | 2027-01-18 |
| Who builds which part | Two people: Yoshi (currently on AI and backend) and Pem. Split not decided. | Now |
| Whether 3 days fits the trial dates in February | Open | V2-E planning |
| Managed Judge0 provider, key and privacy review | The owner is looking for a provider | Before the trial |

## Risks

| Risk | Effect | Mitigation |
| --- | --- | --- |
| Content load: per skill, check items, a lesson, probes, a guided problem and four assessment problems with tests; sorting skills also need new labs | Four skills may not fit by 31 January | Finish Range Sum fully first; cut to three skills if V2-C slips |
| Qwen runs only with a loopback frontend origin (`app/core/config.py`) and its service has no authentication | The code helper cannot reach students on staging | Host Qwen on Modal (decided 2026-12-14), lift the loopback rule and add a shared secret (GRA-12); keep the local service as a demo backup |
| Gemini free tier: 18+ only, prompts may be reviewed | Trial limited to adult university students | Keep the V1 warning and consent step |
| Public Judge0 CE receives hidden and probe inputs | Not acceptable for real students | Managed Judge0 before the trial |
| Probes may label a different bug as a boundary mistake | Wrong diagnosis shown | Require both probes (R9); test with several wrong solutions |
| 3-day review in a short trial | Few students reach a review | Start the trial early in February; admin date change for the demo |
| Chat redaction damages code (known V1 issue, GRA-30) | Bad model context | Fix before chat is turned on |
