# Lab Tutor V2 requirements

- Status: **Partially implemented.** The regular-practice check and lesson backend is available behind a default-off flag. See the [API contract](v2-api.md#february-contract-scope) for implementation boundaries.
- Approved 2026-12-14. [Decision 040](040-learning-cycle.md) supersedes conflicting parts of decisions 037–039, and [decision 042](042-tutor-roles-and-evaluation.md) (2026-12-17) supersedes 040 on hints, tutor roles, model evaluation, ownership and the second skill. Decision 043 governs February scope, tutor availability, scoring and pilot behavior.
- Submission deadline: end of February 2027.
- Tracking: [GRA-32](https://linear.app/graduate-project-ai-tutor/issue/GRA-32) and the V2 milestones in [PLAN.md](../PLAN.md#v2-plan).

This page is the single source of truth for V2 features and rules, including the [content specification](#content-specification) and [privacy and retention](#privacy-and-retention). The [API contract](v2-api.md), the [database design](practice-schema.dbml), the [architecture](architecture.md) and the frontend's `docs/v2-frontend.md` follow it. If they disagree with this page, this page wins and the other document is a bug.

## February release

[Decision 043](043-february-v2-agreement.md) governs the February 2027 product and study. The [evaluation plan](evaluation-plan.md) is authoritative for the C++ study.

- **Required regular practice.** Range Sum Queries is the sole required skill and the existing lab is the entry point. C and C++ both have the editor, visible-example Run, full Submit, three ordered and explicitly requested prepared hints, an optional skill check and micro-lesson, and safe misconception feedback after a full Submit. Show only detections and link to the relevant lesson when available. Reuse V1 Progress.
- **Conditional code help.** Only C++ can receive AI code help in February, after the recorded study-based go decision. Gemini concept chat is outside the required release and disabled during the study. The product can release its verified non-AI practice independently if affected AI paths are inaccessible.
- **Stretch and deferred.** Sorting is the only February stretch skill. Today's Practice, dedicated guided problems, product delayed review, test-out, full skill-evidence and mistake-profile screens are deferred. The full-cycle rules below preserve their design for later planning. Requirements attached solely to deferred features do not gate February.
- **Study boundary.** The C++ pilot uses two dedicated private debugging tasks and its own consent, submission and help policies. Its day-three follow-up is a dedicated research session. Apply the timing and access rules in the [evaluation plan](evaluation-plan.md). Existing public lab problems and the deferred product-assessment pool are separate from the study assignments.

## Broader practice-loop design

**Diagnose → Learn → Guided Practice → Independent Assessment → Delayed Review → Adapt.** These are learning purposes, not locked steps. The lab or test-out establishes review eligibility. Only the later unseen review verifies independent performance. A check, lesson or guided problem never proves independence.

The pitch: C and C++ data-structure practice in Thai that spots the specific mistake, has the student practise that part, and checks again later without help.

**Naming.** "V2" means this product version. The existing `subjects`, `learning_paths`, `learning_units` and related tables from migration 0009 are the **platform catalog schema** ([017](017-platform-schema-v2-migration.md)). V2 keeps them, does not extend them, and does not call them "V2" in new documents. New V2 tables use the `practice_` prefix. The product is **Lab Tutor**; **LabSpace** is the GitHub organisation.

**Words.** A **misconception** is a specific, named wrong idea that the backend can test for (code and tables also say "mistake"). An **assessment** is a review or a test-out. A problem is **seen** by a student when its content is first disclosed to them, not when it is scheduled.

## Broader product scope

| Earlier practice-loop design | Beyond that design |
| --- | --- |
| Range Sum Queries (V1 Arrays lab) first, then a sorting skill (**target: two skills**, decision 042) | Other courses and subjects |
| Stretch: First Occurrence, then Check Non-decreasing | Badges, course builder, teacher views |
| C and C++ | Other languages |
| Rule-based decisions and prepared assessment problems | A trained model that decides what a student sees; AI-generated assessments |
| | Break your own code: the student writes an input they think will make their code fail |

Not a school or class-management system: no class rooms, no instructor dashboard, no confidence ratings.

## Broader practice-loop features

| # | Feature | What the student gets | Reuses from V1 |
| --- | --- | --- | --- |
| 1 | Today's Practice | A short list of what to do next, each with a reason | Recommendation rules (`app/services/progress.py`) |
| 2 | Quick skill checks | Two or three optional predict-the-output or trace questions before a lab | None |
| 3 | Micro-lessons | One idea and one exercise, using PQ4R in short reading lessons where it fits | None |
| 4 | Thai AI tutor | Three prepared hint levels, a chat for discussion and help with the student's own code | Prepared hints, Gemini chat, Qwen service |
| 5 | Delayed review | Unseen same-skill problem after a configurable 72 hours by default, no assistance | Editor, Run, Submit, Judge0 worker |
| 6 | Skill progress with evidence | Each skill's status and the work that earned it | Progress page |
| 7 | Mistake profile | Every core misconception and its state | None |
| 8 | Test-out | Strong students skip a skill's lesson and lab by passing unseen problems, usually two | Run, Submit, Judge0 worker |

## Business rules

Rule numbers are stable. R34 to R47 were added by decision 038 and R48 by decision 039.

### Skills and problems

- R1. A skill belongs to one course and has a fixed position. Range Sum Queries is the first skill.
- R2. Each skill has one **lab** problem, one **guided** easy problem (R22a), at least **three review** problems and two **test-out** problems, or more when two cannot cover every core misconception (R35). Review and test-out problems are different problems.
- R3. At least one test-out problem is medium difficulty.
- R4. Guided, review and test-out problems stay unpublished and private. Deny public listing, search, direct links and guessed API identifiers. Enforce student ownership, current guided assignment or open assessment, consent and expiry on the backend. Do not reveal assessment content before authorized disclosure. Never repurpose an assessment as guidance. Disabled practice denies all private access while preserving records and V1 behavior.

### Skill check and micro-lesson

- R5. A skill check is **optional** and has two or three questions. All correct: recommend going to the lab. Any wrong: recommend the micro-lesson, which the student may skip. Skipping the check is neither passing nor failing.
- R6. Expected answers to check items and lesson exercises stay in the backend. The browser receives only whether the answer was correct and an explanation. A check answer is compared after trimming it and collapsing runs of spaces, then by exact match.
- R7. Each skippable lesson targets 3–5 minutes and 2,500 Thai characters excluding code (soft guidance only). One objective, ≥1 worked example and one retrieval exercise. Split complex topics into ordered lessons. No timer or assessment solutions. A topic is general or linked to one misconception. Offer the matching lesson before level 2 after detection. Completing any first unit starts the skill. Skipping does not. Review examples for answer leakage.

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

An assessment clears a misconception only if a covered problem is accepted, the passing submission itself is Not detected, and no submission in that assessment detects it. Later detection reactivates it. Guided work, invalid evidence and void assessments never clear it. Passing and clearing are separate outcomes.
- R38. The review problem is chosen when the review **starts**, from the student's misconception states at that time: among unseen review problems, prefer those covering the most misconceptions that are active or awaiting verification, then the lowest position. If no unseen problem covers one, offer another unseen review problem. It can complete the review, and the state is unchanged.

### Hints and AI help

- R11. Hints are **three prepared levels** per lab and guided problem, written in advance, from broad to specific (decision 042). Each level has one text that must fit both C and C++, because the V1 `problem_hints` table has no language column. Student requests only, in order. A hint request calls no model, uses no AI quota and has no model gate. A delivered hint counts as help (R20). Prepared hints for private problems are private content (R46). Assessment problems have no hints.
- R12. Choose the first detected misconception by authored priority on the latest judged submission for this problem. Recompute after each judgment and include it in the chat context when present.
- R13. Gemini concept chat is deferred for February and disabled throughout the study. A later decision may enable discussion for C, C++ or both after provider privacy, leakage and history review. Discussion mode never receives the student's source code.
- R14. **Code help** is the chat mode for questions about the student's own code. It never writes the corrected code. The fine-tuned **main model** answers it: Qwen, Gemma or Llama, whichever the evaluation chooses (R44), starting from Qwen3-4B, served on Modal. February code help is C++ only and requires the owner to record a go decision (R45). Within chat only code help accepts editor code.
- R15. AI context includes the skill name and any detected misconception. It never includes hidden tests, their inputs or outputs, patterns, answer keys, names, emails or IDs.
- R16. Each student has 10 delivered AI replies per problem, shared by both chat modes. Prepared hints are free. Charge only successfully delivered replies. Store the exact delivered reply. Replays with the same key and body return it without generation or charging. Return 429 for an exhausted quota and 503 for unavailable or unreliable output, with no charge. Never include code-mode context or code-bearing history in discussion prompts.
- R17. The choice of model and supported languages for future concept chat remains open (R13).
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

Void attempts never count as legitimate failures or passes. Recompute from valid evidence when a prior pass is invalidated. Only a valid passed review advances a skill after a failed review.

- R20. Help means a delivered hint or chat reply on the lab before first acceptance. Checks, lessons, unsuccessful requests and rejected generations do not count.
- R21. Every status change stores what caused it: a submission, check answer, lesson completion, hint, AI reply or assessment. The progress page shows it as evidence: a short summary that never includes source code.
- R42. A skill **starts** at the first of: answering a skill-check question, completing any unit of its micro-lesson series, a Run or Submit on its lab, a delivered hint or chat reply on its lab, or starting its test-out. Opening a page does not start it.

### Delayed review

- R22. A legitimate failed review returns the skill to practising and offers a lesson. Retry 48 hours after the first failure. If exhausted, also offer guidance and preserve the retry date.
- R22a. After each subsequent failure offer the lesson and require acceptance on the dedicated private guided problem before scheduling a retry 48 hours later. Guidance may include eligible AI. Never treat it as fresh assessment evidence.
- R41. Without an eligible unseen problem keep the obligation pending replacement and show awaiting verification without a new skill status or failure. On publication allow immediate start if overdue, otherwise honor the original date. Other skills stay available.
- R23. Set due_at from the first valid accepted lab or valid passed test-out completion plus REVIEW_INTERVAL_HOURS (default 72 elapsed hours). No extra qualifying assessment. Use server time and enforce eligibility on start. An overdue review remains available until started. Adaptive intervals and advanced spaced repetition are future work.
- R24. Select a different unseen review problem for the same skill at start. First disclosure marks it seen permanently, including after a void. Never assign a seen problem again.
- R25. Passing means an accepted full submission on the review problem.
- R26. Only authorized operators in explicitly enabled demonstration or test environments can shift dates through the audited backend command. Deny in pilot and production even if enabled accidentally.
- R48. If a passed review leaves any core misconception active or awaiting verification, grant provisional independent status and schedule exactly one follow-up at a fixed 72 hours. If exhausted use R41. A passing follow-up removes provisional only if none remains unresolved. Otherwise retain provisional with no further automatic review. Failure follows R22–22a.

### Assessment time limit and failures

- R39. An assessment expires **2 hours** after it starts (configurable). The backend enforces this; reloading or signing out does not reset it. A submission received before expiry counts even if judging finishes later. The student may finish early. At expiry, unsolved problems count as failed, subject to R40.
- R40. An in-time infrastructure failure on an unsolved problem voids the assessment. Wrong answers and ordinary expiry remain legitimate failures. Keep the void reason, attempts, evidence and replacement chain. A void consumes neither a failure nor test-out eligibility. Preserve valid passed items in multi-problem replacements. Replace only unresolved items with suitable unseen ones.
  - When the review itself is invalid, retain its original due time and follow-up role. If already due, offer a replacement immediately. R41 applies if none is available. Serialize settlement and create at most one successor for each void, including on retries.
  - If the qualifying pass itself is invalidated, suspend its dependent review and exclude invalid evidence from derived status. Require a valid replacement pass on the qualifying path before starting a fresh interval. Never create two active obligations. A void replacement can itself be replaced under the same rule.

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

- R33. February uses the descriptive 5-15-adult C++ pilot and dedicated follow-up in the [evaluation plan](evaluation-plan.md#human-pilot). The product delayed review is deferred.

## Content specification

February requires the Range Sum lab materials, prepared hints, optional check and micro-lesson, and private diagnostic patterns. Counts for guided, review and test-out packs describe deferred work. Use the separate [study task criteria](evaluation-plan.md#dataset-and-model-selection) for the private C++ tasks.

Range Sum Queries reuses its V1 lab. The sorting skill needs a new lab, because V1 has no sorting lab. Each skill needs one dedicated guided, ≥3 review and ≥2 test-out problems (≥12 new problems total, plus the sorting lab), checks, ordered lessons, marked tests, authored misconception priority, and three prepared hint levels for each lab and guided problem.

- R34. Each skill defines at least one **core misconception**. The sorting skill's problem and core misconceptions are not defined yet (decision 042).
- R35. Coverage:
  - the skill's lab covers all of its core misconceptions;
  - each core misconception is covered by at least two different review problems;
  - the test-out problems together cover all core misconceptions;
  - a problem may cover several, and a review problem need not cover all of them.
- R36. A content validation script checks content before it is loaded for students, and refuses it if any check fails:
  - R2–3 counts and difficulty, 2–3 checks, ordered lessons with objective, worked example and one retrieval exercise. Warn on length, never reject solely for length or duration. Human review checks instructional quality and assessment separation,
  - three prepared hint levels for each lab and guided problem, none on assessment problems,
  - the coverage rules in R35;
  - at most 20 test cases per problem (the V1 judge limit; marked tests count);
  - each pattern differs from the expected output;
  - the reference solution is accepted with every misconception Not detected;
  - intentionally wrong solutions, several per misconception in C and in C++, fail the hidden tests and are Detected on every problem that covers it, without falsely detecting another.
- R46. Dedicated guided content and its prepared hints, assessment problems, marked tests and their patterns, check answers and lesson answers are **private content**. They are kept outside the public repositories and loaded by a command. Automated tests use made-up content. V1 lab hidden tests are already public and stay so; marked tests added to a V1 lab are private, and use a position range that the public seed never uses, because the seed skips positions that already exist.

## Model evaluation

- R44. Use the [URMF evaluation plan](evaluation-plan.md). A/B/C is required. The no-tutor group is optional after the main comparison.
- R45. Enable C++ code help only after the recorded go decision and integration checks. Apply the [leak and no-go rules](evaluation-plan.md#code-help-release-gate).

## Privacy and retention

V1 rules continue: session cookie, origin check on writes, owner checks on every student record, Run uses visible examples only, and Submit sends hidden inputs to Judge0 while expected outputs stay in the backend. V2 adds:

- Keep assessment content, marked patterns, hidden outputs and answer keys out of the frontend and models, except authorized disclosure of the assigned assessment statement to its owner. Send isolated Judge0 only the required code and case inputs. For eligible guided help use only the authorized learning context. Never send future assessment material.
- Student code reaches the main model only from the backend.
- R47. Store student, type, version, accepted and withdrawn timestamps on backend. Current terms, privacy acknowledgement and research consent required for adults in pilot. Withdrawal of any required item stops pilot activity. AI training independent and optional, no training authorized by this change. Recheck before pilot activity and external dispatch. Require fresh acknowledgement for a changed required version. Preserve history, disclose actual providers, minimize personal information, exclude code from team logs and apply the approved deletion or anonymization procedure after the project. Document privacy and retention decisions for managed Judge0 CE, Gemini and Modal before use. Apply the [study consent and data rules](evaluation-plan.md#consent-and-data), including advisor-approved retention and withdrawal, immediate dispatch cancellation and suppression of in-flight results. Consent alone never authorizes training without an approved data policy.
- Gemini's free tier may be reviewed by people and used to improve Google's products ([028](028-tutor-chat-design.md)). It may not pass the review in R47.
- Use managed Judge0 CE through a provider-independent backend interface. [Trial sizing and supplier comparison](judge0-trial.md) precede owner approval and selection. No public CE for students.

## Added details

P1–P8 were added while writing and approved on 2026-12-14. Decision 038 updated P3, P4, P6, P7 and P8.

| # | Detail | Why |
| --- | --- | --- |
| P1 | R26's date change is a backend command run by the team, not a button on the website | A public button could let anyone move dates |
| P2 | Exclude private guided and assessment problems from public totals and recommendations | Only authorized practice routes expose assignments |
| P3 | Hint, chat and lesson requests for a skill with an open assessment return 409 | Enforces R18 on the server, not only in the UI |
| P4 | The student picks "discuss" or "my code" in the chat; no automatic routing. Both share one visible history | Simpler to build and to explain than a classifier |
| P5 | Today's Practice shows at most 3 items | Keeps the list short |
| P6 | One test-out per skill; a void one does not count | Stops students guessing through test-out problems |
| P7 | V2 is behind a `PRACTICE_LOOP` setting, off by default. With it off, preserve V1 and stored progress. Keep pilot consent management accessible | V1 keeps working while V2 is built |
| P8 | Every delivered AI reply within the lab counts as help, whatever the mode or model | One rule students can understand |

## Ownership

Not agreed yet (decision 042). Owners in `PLAN.md` and Linear are provisional.

## Open decisions

Provider selection and approvals, the exact study API and data design, rehearsal-based session duration, retention and withdrawal handling, and the scoring approvals remain pending. The team split and stretch sorting content remain open. See the [evaluation plan](evaluation-plan.md) for approval owners and timing.

## Risks

Rehearse provider capacity on development cases before the held-out evaluation. Sequence provider approval, private task access and consent, code-help clearance and the follow-up window before recruitment. Keep required Range Sum work ahead of sorting.
