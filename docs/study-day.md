# Study day on the laptop

One page for the person running a round. Status: **practice only.** The start file always uses demo notices, made-up tasks and a made-up participant. Real participants need the approved consent texts, approved tasks, real accounts and the advisor's yes. None of these exist yet.

## The day before

- [ ] Back up to a USB drive used for nothing else. In `study-laptop\Start practice study.cmd`, set the `BACKUP` line to a folder on it. Check the drive letter each time.
- [ ] Run one full practice round, both the hint and the submit.
- [ ] Use a separate Windows account for the study, so participants cannot open the team's files. **Not set up yet.**
- [ ] Pause Windows updates. Turn off notifications.

## Before each person

- [ ] Laptop plugged in, on a hard table, vents free.
- [ ] Close games, other browsers and chat programs. 5 GB of memory must be free.
- [ ] Plug in the backup drive, then open `Start practice study.cmd`. Ready takes 1 to 2 minutes.
- [ ] Read the window: it must say `Backup saved` and `READY`, without `WARNING`.
- [ ] Use a normal browser window. A private window loses unsent code when it closes.
- [ ] Only one person at a time. A second hint request waits behind the first.

## During the round

Tell the participant:

- 30 minutes and 5 submissions. The clock does not stop.
- The first hint can take up to 1 minute. A submit usually takes 6 seconds, and up to 75 for a program that never ends.
- The AI can name the wrong line.
- They may stop at any time without giving a reason.

Do not help with the task. Leave the black window open and do not click the X.

## If something goes wrong

| What you see | What to do |
| --- | --- |
| The browser closed or froze | Open the page again and sign in. The round, the hints and the unsent code are still there. The clock kept running |
| The hint fails once | Wait a moment and press the button again |
| `BACKUP FAILED` | Check that the drive is plugged in. The round can go on. The next try comes within 10 minutes. Do not start the next person before `Backup saved` |
| `!!! ... STOPPED` | Outage. Press Ctrl+C, start again, then record it as below. Do not improvise and do not restart the person's clock |
| Laptop off or restarted | Same as above. The data is kept |
| `There is a backup but no database` | Stop and tell the team before typing `RESTORE`. See [Backup and restore](code-help-verification.md#backup-and-restore) |
| Very hot, or fan at full speed for long | Finish the round, then let it cool. The practice rounds stayed at or below 64°C |
| The person wants to quit | They press **ถอนความยินยอม** on the page. This deletes their results for good. Keep the window open until the next `Backup saved` |

**Record an outage.** Only when the outage stopped the person from finishing. With the start window open, run this in PowerShell from `study-laptop\backend`. Replace `NAME` with the participant's username, and use `follow_up` for the second round.

```powershell
$env:PGPASSWORD = (Get-Content ..\data\database-password.txt).Trim()
$env:DATABASE_URL = "postgresql+psycopg://lab_tutor:$env:PGPASSWORD@127.0.0.1:55434/postgres"
$id = & "C:\Program Files\PostgreSQL\18\bin\psql.exe" -h 127.0.0.1 -p 55434 -U lab_tutor -d postgres -Atc "SELECT id FROM users WHERE username = 'NAME'"
$python = "..\..\lab-tutor-be\.venv\Scripts\python.exe"
& $python -m scripts.study_session interrupt $id initial            # only checks
& $python -m scripts.study_session interrupt $id initial --apply    # saves
```

An interrupted first round never opens a second one. Then stop and tell the team. Totals for the report come from `& $python -m scripts.study_report`.

## After each person

- [ ] Check that the page says the round is over.
- [ ] Sign the person out on the front page of the website, before anyone else sits down.
- [ ] Write down when round two opens: 72 hours after the round closed. It stays open for 24 hours. The page shows the time.
- [ ] Press **Ctrl+C** in the black window and wait for `Backup saved`. This also deletes the judge's copies of the code.
- [ ] Remove the backup drive and lock it away. It is not encrypted.

## Round two

The same person signs in with the same account. There are no AI hints. C++ reference pages are allowed, other help is not. If they miss the 24 hours, the round counts as missed. Do not change the clock or the database.

## Never

- Never give out or photograph tasks, code or results.
- Never copy the `data` folder or the backup to a cloud folder, chat or email.
- Never delete the `data` folder without asking the team.
