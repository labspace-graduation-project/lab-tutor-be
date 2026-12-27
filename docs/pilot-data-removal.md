# Pilot data removal (GRA-48)

Status: **draft, rehearsed on synthetic data only.** Do not use it on real accounts until the decisions below are approved.

## What the backend stores about a person

| Data | Tables | On removal |
| --- | --- | --- |
| Account: Google ID, name, email, username, password hash | `users` | Always deleted |
| Study attempts and hints | `practice_study_attempts`, `practice_study_hints` | Deleted with the judging attempts. Preview and apply report separate counts for the attempt links and saved hint records, including partially revealed steps |
| Sign-in | `browser_sessions`, `email_auth_tokens` | Deleted by account, plus codes sent to the address before any account existed. Another account that shares the address keeps its own codes |
| Code and results | `judging_attempts`, `practice_attempts`, `attempt_check_results`, `practice_mistake_detections` | Deleted. Source is held in `judging_attempts` only until a worker takes the attempt or it expires |
| Hints and chat | `hint_requests`, `code_hint_usage`, `tutoring_sessions`, `tutoring_messages`, `practice_chat_modes` | Deleted. Messages hold the student's own words |
| Learning record | `learner_*`, other `practice_*` activity and assessment tables | Deleted |
| Study timing and adult verification | `practice_study_sessions` ([PR #50](https://github.com/labspace-graduation-project/lab-tutor-be/pull/50)) | Deleted |
| Consent and withdrawal | `practice_consents`, `practice_consent_receipts` (PR #50) | Deleted, or moved to a blank account, see decision 1 |
| Model call counter | `audit_events` | Row kept, account link removed. It holds no message or code |

`login_rate_counters` holds a hash of the client address with no account link. A row expires after a minute and the next sign-in attempt clears expired rows. It is left alone. Course content, problems, tests and settings are not personal data and stay.

## Procedure

1. Confirm the request and the account ID through the team's approved channel. Never put a name or email in a command, ticket or log.
2. For a study participant, record withdrawal first so queued work stops.
3. Preview. This runs the removal, prints row counts and rolls back.

   ```sh
   python -m scripts.remove_participant <user-id> --consents delete
   ```

4. Compare the counts with what is expected, then repeat with `--apply`. **This cannot be undone.**
5. Run the preview again. It must report `Account not found`. With `retain`, record the `consent_account` number that `--apply` printed.
6. Handle backups and provider copies as decided below. Record the date, account ID, choice and row counts.

`--consents` has no default because it is an open decision. `delete` removes everything. `retain` moves consent rows to a new blank account that cannot sign in, then deletes the original. That is pseudonymous, not anonymous.

**Requests already in progress:** the original account ID is always deleted, so a late sign-in, submission, chat message or reset request cannot write to it. A password reset that already holds its link finishes first, then removal continues. If the database reports a deadlock, nothing was changed. Run the command again.

The command refuses to run if any table linked to accounts is missing from its list, so a later migration cannot add data that is silently left behind.

## Rehearsal, 2026-12-26

```sh
TEST_DATABASE_URL=<disposable PostgreSQL> python -m pytest tests/test_remove_participant.py
```

The test gives a participant and an unrelated control account rows in every table above, then compares every row of every table before and after. On PostgreSQL 18:

- **Removed:** all participant rows, and with `retain` all except the consent rows, now on a blank account.
- **Retained:** course content, settings, and both audit rows, with the participant's link cleared.
- **Untouched:** every control row.
- Preview changed nothing, and its counts matched the applied run. Output contained no name or email.

Tests also cover a reset request in progress before and after it takes its link, two accounts sharing one email, and a late write to a removed account. Hosted databases, backups and providers were not touched.

## Decisions still needed

| # | Decision | Why it matters | Who |
| --- | --- | --- | --- |
| 1 | Delete or retain consent records, and for how long | They are proof of consent but keep a pseudonymous record | Advisor |
| 2 | Retention period for study records, and what happens to data already collected when someone withdraws | Withdrawal deletes study results at once (owner decision on 2026-12-27, advisor approval pending). Nothing else is deleted automatically | Advisor |
| 3 | How to stop a removed participant from rejoining | Withdrawal is stored on the account. After removal, the same person can sign in as a new account. A separate list would itself be personal data | Advisor and team |
| 4 | Backup and restore-history lifetime | The study laptop keeps [one unencrypted backup file](code-help-verification.md#backup-and-restore), so removal and withdrawal leave it with the next successful backup, normally within 10 minutes while the study window is open. After a removal, start the window once and check `Backup saved`. If the drive is missing or the backup fails, the person stays in the old file. A restore brings back anyone removed after that backup, so note removals (account ID and date) until the next one succeeds. Still open: who keeps the drive, and when the file is destroyed | Advisor and team |
| 5 | **Judge copies** | Judge0 receives source code and inputs. The backend never asks Judge0 to delete a submission and does not keep its token, so one person's code cannot be found there later. Either the provider guarantees a short automatic deletion, or the worker must delete each submission after reading it | Team and provider |
| 6 | Model host copies | The code-help service receives code with comments and names removed. Its logs and retention are unverified | Team and provider |
| 7 | Email and hosting logs | The email provider sees addresses, and hosting logs may hold client addresses | Team and provider |

GRA-48 stays open until these are approved and a removal is verified on staging with synthetic accounts.
