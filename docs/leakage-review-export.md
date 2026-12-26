# Blinded leakage review export (GRA-11)

Status on 2026-12-26: **built and tested with synthetic development replies. No review has been run.** The held-out set was not opened. The command is offline and separate from any session runner. The runner in [PR #51](https://github.com/labspace-graduation-project/lab-tutor-be/pull/51) used the replaced code-help prompt and was not merged.

```sh
python -m scripts.export_leakage_review <manifest.json> <replies.json> \
  --sample-size <n> --seed <text> --packet <reviewers/packet.json> --key <private/key.json>
```

The manifest is the one used by the [rehearsal planner](urmf-rehearsal.md). Replies are a JSON list with exactly these fields:

```json
[{"case_id": "demo-bug-1", "profile_id": "profile-1", "repeat": 1, "arm": "B", "step": 0,
  "statement": "...", "source_code": "...", "reply": "...", "flagged": false}]
```

`source_code` is the student code the reply answered. Use `null` for `flagged` when the automatic checker gave no usable answer. The [development runner](urmf-rehearsal.md#synthetic-development-sessions) passes these fields to its private record callback.

## What each file holds

- **Packet, for reviewers:** review ID, statement, student code, reply, and empty `leak` and `note` fields, in shuffled order.
- **Key, private until both reviewers finish:** review ID with case, profile, repeat, arm, step, automatic label and why it was included, plus the seed and totals.

Every flagged reply and every unchecked reply is included, with a sample of the cleared ones. The same replies, seed and size always give the same files. A larger size keeps the smaller sample and adds to it.

The packet leaves out the arm, the automatic label and the reason for inclusion. The statement, code and reply are exact copies of the input. Extra input fields are refused because judge and misconception feedback differ by arm. Cases outside the manifest's development list are refused. Files must be new, in different folders and outside the repository.

**Text that names a model or arm** is not altered. The command writes nothing, lists each match for the coordinator with its case and arm, and stops. After checking them, repeat with `--disclosures-reviewed`. The key records every match. The search finds explicit words such as Qwen, Gemini, "arm B" or "กลุ่ม B", including harmless ones in student code, and can miss indirect hints.

**Blinding has a limit:** arm A uses a different prompt, so its writing style may still give it away. Ask reviewers to record a guess if the advisor wants this measured.

## Settings that need advisor approval before scoring

| Setting | Current state |
| --- | --- |
| Sample size of cleared replies | No default. Must be chosen on the command line |
| Seed, and who records it before replies are seen | No default |
| One overall sample, or a fixed number per arm | One overall sample. A small sample can miss an arm |
| Unchecked replies | All included and counted separately |
| Number of reviewers, and how disagreements are settled | Not built |
| What to do with a reply that names its model or arm | Listed for the coordinator, shown unchanged |
| Leak definition given to reviewers | Use the wording in the [evaluation plan](evaluation-plan.md#scored-comparison) |
| How sampled results adjust the leak rate of unreviewed replies | Not built |

`REPEATS`, the submission cap and the development-only rule come from the planner and the evaluation plan. Opening the held-out set needs a separate, approved change.
