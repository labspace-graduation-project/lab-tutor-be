# 037 - V2 practice loop and tutor roles

- Date: 2026-12-14
- Type: Decision

## Summary

The project owner approved V2: a practice loop that checks days later, without in-app hints, whether a student can still use a skill. It starts with Range Sum Queries in the V1 Arrays labs. Hints stay as three prewritten levels; Gemini handles discussion questions; Qwen helps with the student's code. The full rules are in [v2-requirements.md](v2-requirements.md). [GRA-32](https://linear.app/graduate-project-ai-tutor/issue/GRA-32)

## Context

V1.0.0 was released as a demo on 2026-12-13 ([036](036-v1-release.md)). The owner discussed V2 on 2026-12-14 and approved these points. The submission deadline is the end of February 2027.

| # | Decision |
| --- | --- |
| 1 | V2 has nine features: Today's Practice, skill checks, micro-lessons, the Thai AI tutor, delayed review, skill progress with evidence, a mistake profile, test-out, and optionally "break your own code". No confidence check, no class or instructor features. |
| 2 | Build Range Sum Queries first, then test-out, then about four Arrays skills. Badges, a course builder and other subjects come later. |
| 3 | Decisions about what a student sees are rule-based. A mistake is recorded only when two probes agree; otherwise "not sure". |
| 4 | Review after 3 days (a starting value). Test-out uses two unseen problems, at least one medium, with no hints. Nothing is locked. |
| 5 | Hints are the three prewritten levels. Free questions: Gemini for discussion, Qwen as a helper for the student's code. Qwen replaces Gemini only if it proves good enough. |
| 6 | C keeps prewritten hints and Gemini chat. Qwen supports C++ only until it is extended. |
| 7 | Students are judged on a managed Judge0, not public Judge0 CE. This confirms [023](023-first-release-decisions.md) and supersedes the self-hosted choice in [018](018-first-release-agreements.md). |
| 8 | The platform catalog tables from [017](017-platform-schema-v2-migration.md) are kept and not extended. New tables use the `practice_` prefix. |
| 9 | The product is called Lab Tutor; LabSpace is the GitHub organisation. |

Decision 5 changes V1 behaviour: the local Qwen C++ pilot answered hint requests ([013](013-local-qwen-cpp-pilot.md)). In V2 the hint panel serves only prewritten hints, and Qwen moves to the code helper in the chat. This follows the direction in [028](028-tutor-chat-design.md), where the owner chose prewritten hints plus chat on 2026-12-13.

The Range Sum lab counts positions from 0 and includes both ends, so the planned probes fit it. This was checked by running the reference solution and two wrong versions on both probes.

## Outcome / Next steps

- Requirements, API, database and architecture for V2 are in [v2-requirements.md](v2-requirements.md), [v2-api.md](v2-api.md), [practice-schema.dbml](practice-schema.dbml) and [architecture.md](architecture.md). All are marked planned.
- Eight details added while writing (P1–P8 in the requirements) were approved by the owner the same day.
- Also decided the same day: a student who fails every review problem gets the micro-lesson and a guided easy problem with help allowed (R22a).
- Milestones V2-A to V2-E and their issues are in [PLAN.md](../PLAN.md#v2-plan) and Linear.
- Still open: the other three skills (the owner proposes sorting algorithms), who builds which part (Yoshi is currently on AI and backend, with Pem), and the managed Judge0 provider. Qwen will be hosted on Modal (decided the same day).
