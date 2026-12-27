# C++ code help verification · 2026-12-20

**No-go for students and any dependent pilot.** CODE_HELP_GO defaults to false. Keep TUTOR_CHAT off for February. Regular practice and the three prepared hints remain separate.

## Earlier free-text prototype evidence

The focused code-help suite passed 18 tests on disposable PostgreSQL 18. New regressions reject a plain-Thai arithmetic replacement and a pasted C++ member call. Both fixtures were replayed after authenticated Full Submit. The endpoint withheld each rejected reply from history, kept reply quota available, and saved only the safe retry. Provider replies were simulated.

The FastAPI code-help suite passed 14 tests on disposable PostgreSQL 18. The new authenticated Full Submit regression replays the exact saved Llama rehearsal reply through the real provider response parser and reply validator with a simulated HTTP provider. The API returns the standard 503, hides the rejected text from history, preserves the reply quota, and saves and charges only the safe retry. The same assertions cover a direct Thai replacement instruction, empty output, malformed JSON, wrong selection and timeout. The test inspects the outgoing prompt for allowlisted evidence and synthetic privacy markers. Live provider verification remains pending.

27 focused tests passed with temporary PostgreSQL 18 and synthetic inputs. The suites were test_code_help, test_api_chat, test_api_practice and test_urmf_rehearsal, plus private study tests. The FastAPI test creates an authenticated full submission, supplies a simulated compiler failure and checks the prompt, owner and exact-source matching, disabled modes, malformed or revealing replies, service failure, retry and quota. The initial validation test caught direct Thai swap advice. The updated filter rejects that fixture. Provider responses and judge outcomes were simulated. Pattern checks alone cannot establish semantic safety.

The frontend typecheck and ESLint on the changed files passed. Verify the signed-in browser flow after live selection. Confirm the approved provider's input, retention, failure behavior, timing and rate limits before access. Block any affected feature on a confirmed leak and verify the fix before reopening.

## Offline accuracy of the Qwen adapter

Measured on one laptop GPU with programs written by Claude agents, not reviewed by people. These figures cover choosing the faulty line, not hint quality.

| Test | Exact faulty line |
| --- | --- |
| Locked test, at most nine lines, prompt with line execution counts | 355 of 480. The untuned model found 333 (p = 0.024) |
| Prompt used by this service, without counts | 160 of 200, the same as with counts |
| 14 to 20 lines, prompt used by this service | 30 of 40. The minimum set beforehand was 26 |

The last result raised the limit from nine to 20 lines. Forty programs give a rough estimate only. Measure Llama or Gemma the same way before either replaces Qwen, because the limit was measured with Qwen alone. The Modal service itself has not run on a GPU. The local service below has.

## Running on one computer

The study can run entirely on the laptop, with one participant at a time in front of it. Nothing is reachable from another computer. Install the packages listed for the image in `model_service/modal_tutor.py` (FastAPI and Modal are not needed), then:

1. Put `selection.json` and `adapter/` in one folder outside the repositories.
2. Set `TUTOR_TOKEN` to a new random value and `SELECTION_SHA256` to the digest of `selection.json`. If the base model is already on this computer, also set `HF_HUB_CACHE` to its `hub` folder and `HF_HUB_OFFLINE=1`, so nothing is downloaded. Run `python -m model_service.local_tutor <folder>` and wait for `Ready`, about 30 seconds.
3. Give the backend `CODE_HELP_URL=http://127.0.0.1:8001`, the same token as `CODE_HELP_TOKEN` and the digest as `CODE_HELP_SELECTION`. The backend accepts this address only when `FRONTEND_ORIGIN` is also a local HTTP address.

Measured on 2026-12-27 on an RTX 3050 Laptop GPU with 4 GB, one request at a time, website prompt, programs already used in development:

| Programs | Median | Slowest |
| --- | --- | --- |
| 12 with at most nine lines | 25 s | 41 s |
| 12 with 14 to 20 lines | 41 s | 42 s |

The backend therefore waits up to 60 seconds and the page 75. Requests wait in line, so two participants at once can pass that limit. Five requests sent through `app/integrations/code_help.py` to the running service returned the same lines as the earlier batch measurement. The whole site has not been run against it yet, and a study still needs a private judge.

## Staging after selection

Use a private Modal volume named lab-tutor-selected containing selection.json and the selected adapter/ directory at its root. The lab-tutor-inference secret needs HF_TOKEN, distinct random TUTOR_TOKEN and BASE_TOKEN credentials, and SELECTION_SHA256 computed on the exact selection.json bytes. The service checks the selection and both adapter hashes before loading. Use model_service/modal_tutor.py with the Modal CLI after provider and compute authorization. Run `python -m pytest tests/test_modal_tutor.py` to check the HTTP contract, token separation and pinned files with a simulated generator. GPU inference and deployment remain unverified.

FastAPI uses CODE_HELP_URL (HTTPS Modal endpoint, or the local address above), CODE_HELP_TOKEN (TUTOR_TOKEN) and CODE_HELP_SELECTION (selection digest). Keep BASE_TOKEN confined to research. In isolated staging with synthetic requests, test PRACTICE_LOOP enabled, discussion off and the code-help flag enabled. Keep production disabled pending a recorded go. The API accepts mode code on the existing chat endpoint. On the first hint, FastAPI sends the public statement, failing visible input and up to 20 prepared, redacted C++ lines. The student credential permits a line number and selection digest only. FastAPI builds the three Thai steps and serves later levels from the saved record. Verify privacy against real provider traces before release.

The human study remains gated by the conditions in [the evaluation plan](evaluation-plan.md). No participant activity was started.
