# Lab Tutor defense rehearsal

## What the demo establishes

Lab Tutor separates code evaluation from tutoring. FastAPI authenticates the student, checks the published problem and queues an attempt in PostgreSQL. The worker sends code and the appropriate inputs to isolated Judge0. It compares outputs on the backend. The browser polls the owner's attempt, then requests progress and recommendations. See the [architecture diagram](architecture.md) and [study plan](evaluation-plan.md).

A Run uses visible examples. An accepted full Submit marks a problem solved. A failed submission can change the recommendation order. Students request prepared hints one level at a time. The initial recommendation uses topic and difficulty and includes a reason.

## Five-minute demonstration

1. Open a seeded Arrays problem using an authorized test account. Show the problem statement, visible examples and the current progress page. Use synthetic code throughout.
2. Submit a program with an error. Point out the verdict and, for a compile error, the cleaned compiler message. Open Progress and read the recommendation reason.
3. Request the first hint. Explain which observation it asks the student to make. Run a corrected program and check that the problem is still unsolved.
4. Submit the corrected program. Show the aggregate hidden result and confirm the solved problem drops out of recommendations. Keep private tests, logs and service credentials off screen.
5. Explain the evidence boundary. The API rehearsal uses a simulated judge. Live compiler behavior, browser integration and provider approval require separate evidence.

### Local backup

Prepare a disposable PostgreSQL database following the README test setup. Run this command before the defense and save the terminal result locally.

```sh
python -m pytest -v tests/test_api_progress.py -k worker_verdict
```

Each of the eight cases crosses C or C++ with compiler error, runtime error, time limit or wrong answer. The test follows authenticated queue admission, worker processing, polling, visible Run and successful Submit. It verifies progress and recommendation changes without calling an external judge. If the live service is unavailable, present the captured result and identify it as simulated.

## Evidence to collect for the report

The planned comparison uses direct base prompting (A), the selected adapter with tutoring context (B) and the same tutoring context with base weights (C). B minus A measures the combined change. B minus C isolates the adapter effect under matched conditions. The design has 50 held-out bugs, four profiles and three repeats per arm. That gives 1,800 planned sessions, each capped at five scored submissions after separate bug verification.

Report denominators, incomplete sessions, uncertainty for both contrasts, human adjudication of flagged and sampled replies, and blinded teaching ratings. Keep pilot observations separate from simulated outcomes. No scored results are available from this rehearsal. Record the release decision and any deferred pilot explicitly. Student code help requires a recorded go.

## Training metadata review

Run `python -m scripts.check_training_manifest <private-registry.json>` on an external registry with three keys.

- `splits` follows the [rehearsal manifest](urmf-rehearsal.md). Supply all reserved problem IDs before final review. If held-out metadata is omitted, overlap checks cover only the supplied splits.
- `pilot_problem_ids` contains two distinct reserved IDs.
- `records` contains one metadata object per training example. Each needs unique `id`, canonical `problem_id`, `language` of `cpp`, `origin` of `project` or `licensed`, `source_ref`, `rights_ref`, `privacy_review` and `quality_review` set to `approved`, `student_data` set to false and a lowercase 64-hex `content_digest` from the private preparation workflow.

The checker compares declarations and exact digests. Reviewers must inspect source permissions, privacy, execution quality and near-duplicates separately. Keep records and source programs outside the public repository.

## Private model service

The optional Modal entry point in `model_service/modal_tutor.py` uses the Modal SDK and a private volume named `lab-tutor-selected`. It expects a pinned selection report and adapter files. The `lab-tutor-inference` secret supplies `HF_TOKEN`, `SELECTION_SHA256` and distinct `TUTOR_TOKEN` and `BASE_TOKEN`. Only the research runner should hold the base token. The service accepts a bearer-authenticated POST at the root with a single prompt and returns the reply and selection digest. It limits requests to 65,536 bytes and 1,888 input tokens.

Run `python -m pytest tests/test_inference.py` locally for the HTTP contract and selection checks. These use temporary fixtures and a simulated generator. Before live use, verify the selected revision and weights, GPU compatibility, provider data handling, latency and capacity. Hosting and model choice remain open.
