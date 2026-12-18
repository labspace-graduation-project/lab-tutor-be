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
