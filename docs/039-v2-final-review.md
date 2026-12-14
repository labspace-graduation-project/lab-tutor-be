# 039 - V2 final review changes

- Date: 2026-12-14
- Type: Decision

## Summary

The project owner gave further V2 decisions after [038](038-v2-review-outcomes.md), before merging. The full rules are in [v2-requirements.md](v2-requirements.md). [GRA-32](https://linear.app/graduate-project-ai-tutor/issue/GRA-32)

## Context

038 left some choices open, derived statuses from V1 records, and did not say what a passed review means for a misconception it did not clear.

The decisions are:

1. V2 does not backfill V1 activity. V1 has been used only for development and testing, with no real students.
2. A passed review that leaves a detected misconception uncleared gives a provisional "Solved without in-app hints" and one follow-up review in 3 days (R48). A failed follow-up returns the skill to Practising.
3. Misconceptions have four states, with every core one listed (R37). An authored priority order picks the current one.
4. Clearing needs the accepted submission itself to be Not detected.
5. Test-out has a button on Progress, and may use more than two problems when two cannot cover every core misconception. No skill is a prerequisite of another.
6. The stretch skills are First Occurrence, then Check Non-decreasing.
7. "Break your own code" moves out of V2.
8. Guided practice ranks as a skill in progress in Today's Practice.
9. Check answers are trimmed, spaces collapsed, then matched exactly. Status evidence is a summary without source code.
10. Pem owns content and Yoshi reviews it.
11. A hint or delivered AI reply on a lab still starts the skill.

### What this supersedes

| Earlier | Superseded part |
| --- | --- |
| [037](037-v2-practice-loop.md) | Break your own code is no longer an optional V2 feature; the stretch skills are not sorting algorithms |
| [038](038-v2-review-outcomes.md), decision 11 | Content is no longer shared equally: Pem owns it and Yoshi reviews |
| 038, V1 activity rule (R43) | No backfill |

### Level 2 hints (record 024)

Record 024, on the unmerged branch `docs/level-2-finetune-decision`, decided to fix weak Qwen level 2 hints by fine-tuning, not by relaxing the validator. It fits the V2 design as follows:

- **Stands:** the validator stays unchanged, and the training data rules apply.
- **Replaced for V2:** its bar of 5 of 6 level 2 scenarios. Enabling Qwen needs R44: at least 20 held-out examples per level, 90% at each level and human review.
- **Fallback:** a rejected Qwen reply serves a prepared hint, so level 3 is never blocked.
- **Schedule:** any fine-tune must finish before 2027-01-10, or C++ uses prepared hints.

Before that branch is merged, fix its reference to a "record 025" for hint history: 025 on `develop` is task tracking.

## Outcome / Next steps

- Requirements, API, schema, architecture and plan are updated. Nothing is built.
- Earlier records are left unchanged.
- Open decisions are listed in [v2-requirements.md](v2-requirements.md#open-decisions).
