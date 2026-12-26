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

For a synthetic development run, call `scripts.urmf_sessions.rehearse(manifest, cases, judge, base, adapter, gemini)` from a private runner. Pass a validated Manifest, matching SyntheticCase objects, an isolated judge, two settings objects for one model selection with distinct credentials, and Gemini keyword arguments for simulation and leakage checks. Use synthetic data only. The four profile strings enter the simulation prompt. Supply descriptive profiles for meaningful rehearsals. Keep provider credentials outside the manifest.

The runner verifies each initial bug separately, then reports session outcomes, submission counts and flagged reply counts by arm. B and C use identical prompt construction and checks. Rejected replies and interrupted runs are counted separately. Test the runner offline with `python -m pytest tests/test_urmf_sessions.py`. Live verification, frozen profile prompts, human leakage review and approval of the scored protocol remain open in [GRA-11](https://linear.app/graduate-project-ai-tutor/issue/GRA-11).
