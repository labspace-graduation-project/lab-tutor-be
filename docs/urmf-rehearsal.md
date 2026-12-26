# URMF development rehearsal

Use this offline planner to check split metadata and estimate Judge0 workload before freezing the research protocol. The planner reads IDs only. It does not need program text, tests, transcripts or provider credentials.

Create a local JSON file outside the repository:

```json
{
  "development": [{"id": "demo-bug-1", "problem_id": "demo-problem"}],
  "profiles": ["profile-1", "profile-2", "profile-3", "profile-4"],
  "training_problem_ids": [],
  "validation_problem_ids": [],
  "held_out": []
}
```

Run `python -m scripts.plan_urmf_rehearsal <manifest.json>`. Replace the illustrative IDs with the team's versioned IDs when available. Optional held-out metadata, once available, contains exactly 50 objects with the same ID fields as the development entries. The planner checks problem overlap between supplied splits and omits held-out IDs from the schedule. Use canonical source problem IDs for all variants.

The schedule crosses each development case with A, B and C, all four profiles and three repeats. Each session has a five-submission ceiling. Bug verification is outside that ceiling. The one-case example schedules 36 sessions and up to 180 submissions. An optional no-tutor arm is outside this rehearsal.

The output is a workload plan. Running development cases, finalizing profile prompts and leakage review, approving the scored protocol, and opening held-out material are separate work tracked in [GRA-11](https://linear.app/graduate-project-ai-tutor/issue/GRA-11).


## Synthetic development sessions

Run `python -m pytest tests/test_urmf_sessions.py` for the offline rehearsal. The fixture supplies fake providers and a simulated judge. It checks 36 sessions per bug and up to 180 scored submissions. It never runs a student program locally.

For a private synthetic driver, call `scripts.urmf_sessions.rehearse(manifest, cases, judge=..., direct=..., select_line=..., student=..., check_leak=..., record=...)`. Pass one `SyntheticCase` per development ID with public statement, C++ source, and visible and hidden test pairs. Use only approved synthetic cases. The judge verifies a visible wrong answer once before the scored sessions. The other callbacks receive no test answers or hidden inputs.

- `direct(prompt)` simulates the selected base model for arm A with the no-answer instruction.
- `select_line(payload, use_adapter=...)` returns a one-based line number. B uses the adapter and C uses base weights. Both use the same visible failure and prepared lines. This rehearsal uses only the first Thai hint per submission. The context and hint-level policy for scoring still need approval.
- `check_leak(statement=..., source_code=..., reply=...)` returns a boolean or None. `student(profile_id, example, statement=..., source_code=..., reply=...)` returns the next full program. Keep these roles separate. Report provider unavailability with `ChatUnavailable`.
- `record(reply)` receives a private [review record](leakage-review-export.md) before the next submission. Keep it outside the repository. The caller can collect these with `records.append` and pass them to the blinded export builder.

The summary counts accepted submissions, attempts that exhausted the budget, sessions lacking a visible failure and interruptions. Acceptance alone cannot establish success. Human leakage review, profile definitions, model selection, repetition settings and provider verification are required before scoring.
