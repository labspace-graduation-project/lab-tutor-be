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

## C++ hint service

The model only picks the suspicious line. The backend writes the three Thai steps: concept, diagnosis and next step. See [`model_service/modal_tutor.py`](../model_service/modal_tutor.py) and `app/integrations/hint_steps.py`. The service has not been deployed, and student access stays off until a release decision is recorded. Present any code help demonstration as simulated.
