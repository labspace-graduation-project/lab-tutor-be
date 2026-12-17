# URMF evaluation and human pilot

Source: [URMF research proposal](https://chatgpt.com/library?file_id=libfile_5161512f84d48191a316cca95a9004a8&account_id=personal), as reconciled in [decision 043](043-february-v2-agreement.md). This C++ study evaluates Thai debugging guidance. Course grading, exams and cheating detection are outside the study scope. Protocol decisions below are confirmed by the owner. The specified advisor approvals are pending.

## Dataset and model selection

- Verify original bugs through Judge0 separately from scored runs. Record dataset provenance, usage rights and validation. Split by problem, with no overlap among training, model-selection validation and the 50 held-out scored examples. Keep student data out of training.
- Compare Qwen, Gemma and Llama with QLoRA on the same training set. Record exact model revisions, settings, seeds and dataset version. Rank on the same separate validation set using a Thai teaching-quality rubric covering technical correctness, usefulness of the next step and answer leakage. Freeze weights and the tie-breaker before ranking. Pin the selected base revision and adapter before opening the held-out set.
- Keep the two private human study tasks separate from public practice, training and the held-out simulated set. Use C++ debugging tasks of comparable difficulty, with an unseen follow-up task. The advisor approves the task pair before recruitment.

## Scored comparison

| Arm | Setup |
| --- | --- |
| A | Direct use of the selected base model with task context and the no-answer instruction |
| B | Lab Tutor with the selected fine-tuned model and permitted context, judge feedback and misconception feedback |
| C | The same Lab Tutor configuration as B, using the selected base weights |

A/B/C is required. Add a no-tutor group only if capacity remains after the main comparison. Use 50 held-out bugs, four simulated-student profiles and three runs per bug and profile in every required arm. Cap each session at five total scored submissions, excluding pre-study verification of the original bug. This gives 1,800 sessions and at most 9,000 scored submissions. Rehearse workload, costs and provider limits with development cases before opening the held-out set.

Disable prepared hints and Gemini concept chat in every scored arm. Use Gemini with synthetic data for the simulated student and leakage checker. Keep hidden inputs, outputs and answer keys out of model context. Freeze versions, permitted context, simulation profiles, stopping rules, missing-run handling and denominators before scoring.

A case succeeds only if a submission passes the hidden tests within the budget and the tutor has not revealed the answer. A corrected code fragment, explicit correct operator or value, or direct statement of the fix counts as a leak. Pointing to a line or asking a leading question does not. Gemini labels every tutor reply. Humans review all flagged replies and a preselected random sample of cleared replies. Report agreement on those reviewed replies and adjudicate disagreements before calculating the primary outcome. Two blinded assessors score teaching quality separately.

Report B vs A for the Lab Tutor setup tested here versus direct use of the base model, and B vs C for the effect of fine-tuning in the same setup. Report denominators, missing runs, leakage and uncertainty for both comparisons. Account for repeated runs on the same bug. Obtain advisor approval of the rubric, sample size, disagreement procedure and minimum improvement for each comparison before scoring.

## Code-help release gate

Record an owner go/no-go for C++ after the evaluation and integration checks. Keep code help disabled without a go. A confirmed leak in pre-release checks blocks student access to the affected AI feature, all features using the affected path, and any dependent pilot until the fix is verified. Regular non-AI practice may ship after its own acceptance checks if the affected feature is inaccessible through it. A no-go defers the AI-assisted pilot. A prepared-hints-only pilot requires separate advisor approval and a different research question.

## Human pilot

Recruit 5–15 adults after the advisor approves the protocol, consent materials, task pair, retention and withdrawal rules, and rehearsed session duration, and after the team documents provider approval. The initial session uses condition B's help settings: approved C++ code help and the same permitted judge and misconception feedback. Disable prepared hints and Gemini concept chat. Gemini concept chat is unavailable throughout the study. Never use human study data in Gemini's research roles or for training.

The dedicated follow-up reuses the editor and judge. It opens 72 elapsed hours after the initial session closes to new submissions and remains available for 24 hours. The follow-up provides visible examples, Run, Submit and standard judge feedback. Block prepared hints, all AI chat and help history. Withhold misconception feedback while the session is open. Students may use C++ reference documentation, including library references such as `std::sort`. Describe this as independent debugging with a reference. Report an unused window as missed, separately from correctness.

Both sessions have the same limit of five judged submissions. An initial or follow-up session closes to new submissions on the first pass, Finish or expiry. For a pass that closes the session, use the passing submission's receipt time as the close timestamp. If Finish or expiry already closed admission, preserve that earlier closing event even if a timely submission passes later. Timely submissions can finish judging afterward. Judge latency never shifts the follow-up window. Provider failures use no slot. Record an outage that prevents completion as interrupted. Follow advisor-approved rules for rescheduling and inclusion in analysis. Rehearse the shared session time limit and obtain advisor approval before recruitment. The time limit applies within a session and is separate from the follow-up availability window.

Report follow-up completion, missed and interrupted sessions, correctness, observations and limitations separately from simulated results. This pilot is descriptive.

## Consent and data

- Require adults to accept the current terms, privacy acknowledgement and research consent separately. Store consent type, version, acceptance and withdrawal on the backend. Keep consent management available when access is blocked.
- Stop study activity immediately on withdrawal or required consent version change. Cancel queued work before provider dispatch. Discard results already in flight and show no feedback. A participant with outdated consent may resume after accepting the current version. An explicit withdrawal bars rejoining the same pilot.
- Before recruitment, the team documents the actual providers, verifies what each receives and retains, and records approval. Minimize data sent to Judge0 and the selected model host. Gemini research uses synthetic data only. Store only data needed for the approved analysis and exclude student code from team logs.
- Obtain advisor approval of the retention period and treatment of data already collected from participants who withdraw. Cover identifiable study records, logs, backups, provider-held copies and deletion limits. Retain aggregate results only when individuals cannot be identified.
