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

The backend therefore waits up to 60 seconds and the page 75. Requests wait in line, so two participants at once can pass that limit. Five requests sent through `app/integrations/code_help.py` to the running service returned the same lines as the earlier batch measurement. 

### Private judge on the same computer

`scripts/local_judge.sh` starts Judge0 CE 1.13.1 in a Linux system with Docker, on 127.0.0.1:2358. On Windows run `wsl -d judge0 -- bash -s < scripts/local_judge.sh` in Git Bash and keep that window open. The first start downloads about 3.5 GB and uses 15 GB of disk. Closing the window removes the containers and all submissions with them. Judge0 writes submitted code to its log, so the script turns logs off; remove `--log-driver none` for a moment to debug a failed start.

Set `JUDGE0_BASE_URL=http://127.0.0.1:2358`, `JUDGE0_C_LANGUAGE_ID=50`, `JUDGE0_CPP_LANGUAGE_ID=54` and `JUDGE0_API_KEY` to the `AUTHN_TOKEN` line of `/opt/lab-judge/judge0.conf` in that Linux system. The backend accepts this address only when the site is local too. C++ is GCC 9.2 with C++17; public Judge0 may use a newer compiler, so check every study program here.

Checked on 2026-12-27 with `tests/test_live_judge0.py`: correct, wrong, crashing, endless and invalid programs, C17 and C++17, and that programs cannot use too much memory, start many processes, open a connection, read the judge's passwords or print without end. Judge0's containers run privileged, so keep nothing else in that Linux system.

### One start file

Running a round with a person: [study-day guide](study-day.md).

`scripts/study_laptop.py` starts the model, the judge, a separate PostgreSQL 18 database, the API and the website in that order, then prints the address and the sign-in of a new made-up participant with two made-up tasks. Without `--study` it is for practice only: demo notices, made-up tasks and a made-up participant. With `--study` it runs [the real study](study-day.md#the-real-study) and refuses to start unless every approved file is in place. Everything listens on 127.0.0.1. The window saves a [backup](#backup-and-restore) by itself. It waits until 5 GB of memory is free, keeps the computer awake, and refuses to start twice.

It needs the backend's own Python packages, a website folder built with `NEXT_PUBLIC_API_BASE_URL=/` and `NEXT_PUBLIC_EMAIL_AUTH=off`, and the folders listed by `--help`. Build it in PowerShell: Git Bash turns `/` into a Windows folder, the pages still open, but nobody can sign in. Sign in once after every build. On the team laptop, `study-laptop\Start practice study.cmd` next to the repositories passes them. That folder has its own checkouts of both repositories, so update and rebuild it after a merge. The database and logs are in its `data` folder, with every practice sign-in in `practice-sign-in.txt`: the follow-up round needs the same participant and opens three days after the first round closed. The database password there protects against other Windows accounts only if they cannot read that folder.

Checked on 2026-12-27: ready after 50 to 98 seconds, a round with a hint, a restart with the data kept, a refused second start, Ctrl+C, and that killing the start program ends every part.

### Backup and restore

`--backup` names an existing folder, best on a USB drive that is used for nothing else. The window writes `practice-backup.dump`, or `study-backup.dump` for the real study, there when it starts, every 10 minutes, and when Ctrl+C stops it. No round starts if that first backup fails. A later failure prints `BACKUP FAILED` and keeps the older file. Closing the window with X skips the last backup, so stop with Ctrl+C.

- There is one file, and each backup replaces it only after the new file is complete and readable. Deleted data therefore leaves the backup with the next successful one. There are no older versions, so a mistaken deletion is copied too.
- The file is **not encrypted** and holds accounts, consents, results and hints, and code waiting to be checked. Sign-in sessions and email codes are left out. Keep the drive locked away, and never use a synced folder: it would send participant data to another company and keep old versions.
- A backup on the same drive as the data does not help when that drive breaks. The window warns about this. Use it for practice only.

To restore, move a broken `data\database` folder away and start normally. The window finds the backup, asks for the word `RESTORE`, and builds the database again. Everyone signs in again. A withdrawal or removal after the time of the backup is lost, so repeat those before the next round. On a new computer the repositories, the model and the judge must be set up first.

Checked on 2026-12-27 and 2026-12-28 with practice data: all 57 tables came back identical except the sign-in sessions left out on purpose, an old practice user signed in and saw the old round, a row written just before Ctrl+C was in the last backup, data deleted on withdrawal was gone from the next backup, and a missing folder, a half-written backup and an unconfirmed restore were refused. Not checked: a real USB drive, pulling it out during a round, and a different computer.

### Full rehearsal

On 2026-12-27 a synthetic participant completed one round in a real browser against the production website build, the API, PostgreSQL, this judge and the real model. A synthetic task was imported through the judge, the buggy starter failed, the first hint arrived after 15.7 seconds and named the faulty line, all three steps showed, and withdrawal removed the attempt. With everything running at least 4.6 GB of 15.8 GB memory stayed free, but loading the model left only 1.1 to 2.1 GB for a moment. Start the model first and close other programs. For a local site build the website with `NEXT_PUBLIC_API_BASE_URL=/` and start it with `FASTAPI_ORIGIN` set to the API.

On 2026-12-27 eight made-up participants then did both rounds one after another, one with a full 30-minute first round. On 2026-12-28 a round up to the third hint worked with the keyboard only in the normal code editor, unsent code came back after the browser was closed, and the start window reported a judge that died.

A full 30-minute second round passed on 2026-12-28: it ended by itself at 30.01 minutes and offered no help. The real-study mode was tried the same day with made-up approval files: refusals, a new account, a round with a hint, a lost database restored with the same person going on, and practice mode refused on that data.

Not covered: a real 72-hour wait, a screen reader, and stopping a participant from opening other files on this computer.

## Staging after selection

Use a private Modal volume named lab-tutor-selected containing selection.json and the selected adapter/ directory at its root. The lab-tutor-inference secret needs HF_TOKEN, distinct random TUTOR_TOKEN and BASE_TOKEN credentials, and SELECTION_SHA256 computed on the exact selection.json bytes. The service checks the selection and both adapter hashes before loading. Use model_service/modal_tutor.py with the Modal CLI after provider and compute authorization. Run `python -m pytest tests/test_modal_tutor.py` to check the HTTP contract, token separation and pinned files with a simulated generator. GPU inference and deployment remain unverified.

FastAPI uses CODE_HELP_URL (HTTPS Modal endpoint, or the local address above), CODE_HELP_TOKEN (TUTOR_TOKEN) and CODE_HELP_SELECTION (selection digest). Keep BASE_TOKEN confined to research. In isolated staging with synthetic requests, test PRACTICE_LOOP enabled, discussion off and the code-help flag enabled. Keep production disabled pending a recorded go. The API accepts mode code on the existing chat endpoint. On the first hint, FastAPI sends the public statement, failing visible input and up to 20 prepared, redacted C++ lines. The student credential permits a line number and selection digest only. FastAPI builds the three Thai steps and serves later levels from the saved record. Verify privacy against real provider traces before release.

The human study remains gated by the conditions in [the evaluation plan](evaluation-plan.md). No participant activity was started.
