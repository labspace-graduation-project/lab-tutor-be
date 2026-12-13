# 025 - Mandatory task tracking in PLAN.md and Linear

- Date: 2026-12-13
- Type: Decision

## Summary

Every project task requires a matching Linear issue and an up-to-date entry in `PLAN.md`. Synchronizing both records is part of the Definition of Done.

## Context

The project uses `PLAN.md` for its implementation checklist and Linear for issue tracking. Maintaining both records as work progresses makes scope, dependencies, verification, and blockers visible to contributors and future agent sessions.

## Outcome / Next steps

Follow the [mandatory task tracking workflow](../AGENTS.md#mandatory-task-tracking) before, during, and after every task. Review the plan and Linear, look for an existing issue before creating one, and set the matching issue to In Progress before implementation. Record test and review results in both records and mark the task Done only after all acceptance criteria are verified. If Linear is unavailable, record pending updates in the plan, report the failure, and reconcile the records when access returns.

This decision is tracked in [GRA-28](https://linear.app/graduate-project-ai-tutor/issue/GRA-28/require-planmd-and-linear-synchronization-for-every-task).
