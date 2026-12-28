"""Start everything for a study round on this Windows computer. Ctrl+C saves a last backup and stops it all.

Without --study it is PRACTICE ONLY: demo notices, two made-up tasks and a new made-up participant each time.
With --study <folder> it runs the real study, and refuses to start unless every approved file is in place.
See docs/code-help-verification.md, "One start file".
"""
import argparse
import ctypes
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import webbrowser
from hashlib import sha256
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

BACKEND = Path(__file__).resolve().parents[1]
MODEL, JUDGE, DATABASE, API, SITE = 8001, 2358, 55434, 8100, 3100
HOST = "127.0.0.1"
BACKUP_MINUTES = 10
PRACTICE, REAL = "practice_", "person_"  # start of every username
FREE_GB = 5  # loading the model took up to 5.6 GB for a moment

GOOD = """#include <iostream>
using namespace std;
int main() {
    int n;
    cin >> n;
    int sum = 0;
    for (int i = 0; i < n; i++) {
        int x;
        cin >> x;
        if (x > 0) sum += x;
    }
    cout << sum << endl;
}
"""
TASKS = {"งานซ้อม 1: ผลรวมจำนวนบวก": ("x > 0", "x < 0"), "งานซ้อม 2: ผลรวมจำนวนบวก": ("int i = 0", "int i = 1")}


class MemoryStatus(ctypes.Structure):
    _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
        (name, ctypes.c_ulonglong) for name in ("total", "free", "a", "b", "c", "d", "e")]


def free_gb():
    status = MemoryStatus(size=ctypes.sizeof(MemoryStatus))
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
    return status.free / 2**30


def port_open(port):
    with socket.socket() as sock:
        sock.settimeout(1)
        return sock.connect_ex((HOST, port)) == 0


def answers(url):
    try:
        with urlopen(url, timeout=2):
            return True
    except HTTPError as error:
        return error.code < 500  # the judge answers 401 without its key
    except (URLError, OSError):
        return False


def add_participant(db, prefix, tasks):
    """Create an account without a name or email and assign both rounds. Returns the sign-in details."""
    from sqlalchemy import text

    from app.api.password_auth import hasher
    from app.models.auth import User
    from scripts.study_session import assign

    name, password = f"{prefix}{secrets.token_hex(3)}", secrets.token_hex(8)
    user = User(username=name, password_hash=hasher.hash(password), email=f"{name}@lab-tutor.invalid",
                email_verified_at=text("now()"), display_name=name)
    db.add(user)
    db.flush()
    assign(db, user.id, *tasks)
    db.commit()
    return name, password


def reset_password(db, name):
    """Give a participant a new password and end their open sign-ins. Returns None for an unknown name."""
    from sqlalchemy import text

    from app.api.password_auth import hasher

    password = secrets.token_hex(8)
    uid = db.scalar(text("""
        UPDATE users SET password_hash = :hash WHERE username = :name
            AND id IN (SELECT user_id FROM practice_study_sessions) RETURNING id
    """), {"hash": hasher.hash(password), "name": name})
    if uid is None:
        db.rollback()
        return None
    db.execute(text("DELETE FROM browser_sessions WHERE user_id = :uid"), {"uid": uid})
    db.commit()
    return name, password


def real_participant(db, tasks):
    """Ask who takes part today. Returns new sign-in details, or None to go on with an existing account."""
    def card(person):  # shown at once: if a later step fails, an account with an unknown name would be left behind
        print(f"\n  Username:  {person[0]}\n  Password:  {person[1]}\n"
              "  Write both on this person's card now. The password is not saved anywhere.\n", flush=True)
        return person

    while True:
        answer = input("\nWho takes part now?\n  Enter  someone who already has an account\n  NEW    a new person\n"
                       "  RESET  someone who lost the password\n> ").strip().upper()
        if not answer:
            return None
        if answer == "NEW":
            if input("Did the team check that this person is an adult? Type ADULT: ").strip().upper() == "ADULT":
                return card(add_participant(db, REAL, tasks))
            print("No account was made.")
        elif answer == "RESET":
            if found := reset_password(db, input("Username: ").strip()):
                return card(found)
            print("No participant has this username.")


def refuse_other_data(real, participants, tasks=None):
    """Practice and real results never share a database, and everyone gets the same two tasks.

    `participants` holds (username, phase, task ID) for every assigned round.
    """
    if any(name.startswith(PRACTICE) == real for name, _, _ in participants):
        raise SystemExit("This data folder holds " + ("practice" if real else "REAL participant")
                         + " data. Use another folder. Nothing was changed.")
    if tasks and any(str(task) != str(tasks[phase == "follow_up"]) for _, phase, task in participants):
        raise SystemExit("Earlier participants had other tasks. Ask the advisor before going on.")


def practice_round(db, judge):
    """Import both made-up tasks and assign them to a new made-up participant. Returns the sign-in details."""
    from app.study_task import load_task

    tasks = []
    for title, (right, wrong) in TASKS.items():
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / "task.json").write_text(json.dumps({
                "title": title, "statement": "รับจำนวนเต็ม n และจำนวนเต็ม n ตัว ให้พิมพ์ผลรวมเฉพาะจำนวนที่มากกว่า 0",
                "constraints": "1 <= n <= 100",
                "visible_examples": [{"input": "4\n3 -1 5 -2\n", "expected_output": "8"}],
                "hidden_tests": [{"input": "3\n10 -4 7\n", "expected_output": "17"},
                                 {"input": "2\n5 6\n", "expected_output": "11"}],
            }), encoding="utf-8")
            (folder / "reference.cpp").write_text(GOOD, encoding="utf-8")
            (folder / "starter.cpp").write_text(GOOD.replace(right, wrong), encoding="utf-8")
            tasks.append(load_task(db, folder, judge))
    return add_participant(db, PRACTICE, tasks)


def closing_job():
    """A Windows job object. When this program ends for any reason, Windows also ends every program in the job."""
    kernel = ctypes.windll.kernel32
    kernel.CreateJobObjectW.restype = ctypes.c_void_p
    job = ctypes.c_void_p(kernel.CreateJobObjectW(None, None))
    limits = (ctypes.c_uint32 * 36)()  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION on 64-bit Windows
    limits[4] = 0x2000  # LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
        raise SystemExit("Windows refused the clean-up setting")
    return job


class Programs:
    def __init__(self, logs):
        self.logs, self.running, self.job = logs, {}, closing_job()
        logs.mkdir(parents=True, exist_ok=True)

    def start(self, name, command, ready, seconds, **options):
        print(f"Starting {name} ...", flush=True)
        with (self.logs / f"{name}.log").open("wb") as log:
            process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                                       **{"stdin": subprocess.DEVNULL, **options})
        self.running[name] = process
        if not ctypes.windll.kernel32.AssignProcessToJobObject(self.job, ctypes.c_void_p(int(process._handle))):
            raise SystemExit(f"Windows refused to group {name}")
        deadline = time.monotonic() + seconds
        while not ready():
            if process.poll() is not None or time.monotonic() > deadline:
                raise SystemExit(f"{name} did not start. Read {self.logs / (name + '.log')}")
            time.sleep(0.5)

    def watch(self, every, action):
        due = time.monotonic() + every
        while True:
            if time.monotonic() >= due:
                action()
                due = time.monotonic() + every
            for name, process in list(self.running.items()):
                if process.poll() is not None:
                    print(f"\n!!! {name} STOPPED. Close this window and start again. Log: {self.logs / (name + '.log')}", flush=True)
                    del self.running[name]
            time.sleep(2)

    def stop(self):
        for process in reversed(self.running.values()):
            process.terminate()
        for process in self.running.values():
            process.wait(20)


class Database:
    """The study's own PostgreSQL cluster, and one backup file that the newest backup always replaces.

    Keeping a single file means data deleted on withdrawal also leaves the backup within minutes.
    """

    def __init__(self, tools, data, backup_file):
        self.tools, self.cluster, self.data = tools, data / "database", data
        self.backup_file = backup_file
        password_file = data / "database-password.txt"
        if not password_file.exists():
            password_file.write_text(secrets.token_hex(24), encoding="ascii")
        self.password_file, self.password = password_file, password_file.read_text(encoding="ascii").strip()
        self.target = ["-h", HOST, "-p", str(DATABASE), "-U", "lab_tutor", "-d", "postgres"]

    def run(self, tool, *arguments):
        """Run one PostgreSQL tool. The password never appears in a command line."""
        return subprocess.run([self.tools / tool, *arguments], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.PIPE, env={**os.environ, "PGPASSWORD": self.password})

    def ready(self):
        return self.run("pg_isready", "-q", *self.target).returncode == 0

    def start(self, programs, cluster=None):
        programs.start("database", [self.tools / "postgres", "-D", cluster or self.cluster, "-h", HOST, "-p", str(DATABASE)],
                       self.ready, 60,
                       creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)  # Ctrl+C must not end it before the last backup

    def stop(self, programs, cluster=None):
        process = programs.running.pop("database")
        if self.run("pg_ctl", "stop", "-m", "fast", "-D", cluster or self.cluster).returncode:
            process.terminate()
        process.wait(20)

    def create(self, programs, restore):
        """Build in a side folder, so a failed restore never looks like a finished database."""
        unfinished = self.data / "database-unfinished"
        shutil.rmtree(unfinished, ignore_errors=True)
        made = self.run("initdb", "-D", unfinished, "-U", "lab_tutor", "-E", "UTF8", "--locale=C",
                        "-A", "scram-sha-256", f"--pwfile={self.password_file}")
        if made.returncode:
            raise SystemExit("The database could not be created: " + made.stderr.decode(errors="replace"))
        if restore:
            self.start(programs, unfinished)
            restored = self.run("pg_restore", "--exit-on-error", "--single-transaction", *self.target, self.backup_file)
            self.stop(programs, unfinished)
            if restored.returncode:
                raise SystemExit("The backup could not be restored. It was not changed.")
        unfinished.rename(self.cluster)

    def participants(self):
        import psycopg

        with psycopg.connect(host=HOST, port=DATABASE, user="lab_tutor", password=self.password, dbname="postgres") as db:
            if db.execute("SELECT to_regclass('practice_study_sessions')").fetchone()[0] is None:
                return []
            return db.execute("""SELECT u.username, s.phase, s.task_id
                                 FROM practice_study_sessions s JOIN users u ON u.id = s.user_id""").fetchall()

    def backup(self):
        """Replace the backup only after the new file is complete and readable. Never stops a running round."""
        new = self.backup_file.with_suffix(".new")
        try:
            # Sign-in sessions and email codes are left out: after a restore people sign in again.
            saved = (self.run("pg_dump", "-Fc", "--exclude-table-data=browser_sessions", "--exclude-table-data=email_auth_tokens",
                              "-f", new, *self.target).returncode == 0
                     and self.run("pg_restore", "-f", os.devnull, new).returncode == 0)
            if saved:
                os.replace(new, self.backup_file)
        except OSError:
            saved = False
        finally:  # an unfinished copy would keep data that a withdrawal should remove
            try:
                new.unlink(missing_ok=True)
            except OSError:
                pass  # the drive is gone
        print(time.strftime("%H:%M"), "Backup saved" if saved else f"!!! BACKUP FAILED. Check {self.backup_file.parent}", flush=True)
        return saved


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--website", type=Path, required=True, help="Website folder, built with NEXT_PUBLIC_API_BASE_URL=/")
    parser.add_argument("--data", type=Path, required=True, help="Folder for the database and logs, outside the repositories")
    parser.add_argument("--backup", type=Path, required=True, help="Existing folder for the backup, best on another drive")
    parser.add_argument("--model", type=Path, required=True, help="Folder with selection.json and adapter/")
    parser.add_argument("--model-python", type=Path, required=True, help="Python with the model packages")
    parser.add_argument("--model-cache", type=Path, required=True, help="Hugging Face hub folder with the base model")
    parser.add_argument("--postgres", type=Path, required=True, help="PostgreSQL 18 bin folder")
    parser.add_argument("--study", type=Path, help="Folder with the approved files. Starts the REAL study")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    approval = None
    if args.study:
        from scripts.study_approval import check
        approval, problems = check(args.study, args.model)
        if args.backup.resolve().drive == args.data.resolve().drive:
            problems.append("The backup is on the same drive as the data. Use a USB drive")
        if problems:
            raise SystemExit("The real study cannot start:\n  " + "\n  ".join(problems))
    if busy := [port for port in (MODEL, JUDGE, DATABASE, API, SITE) if port_open(port)]:
        raise SystemExit(f"Already running, or another program uses port {busy}. Close the other window first.")
    while (free := free_gb()) < FREE_GB:
        input(f"Only {free:.1f} GB of memory is free and {FREE_GB} GB is needed. Close other programs, then press Enter.")
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)  # no sleep while this window is open

    args.data.mkdir(parents=True, exist_ok=True)
    if not args.backup.is_dir():
        raise SystemExit(f"The backup folder {args.backup} is missing. Plug in its drive or correct the folder.")
    if not args.study and args.backup.resolve().drive == args.data.resolve().drive:
        print("WARNING: the backup is on the same drive as the data. It is lost if this drive breaks.\n"
              "Practice only. Use a USB drive before any real round.\n", flush=True)
    database = Database(args.postgres, args.data,
                        args.backup / ("study-backup.dump" if args.study else "practice-backup.dump"))
    restore = False
    if not (database.cluster / "PG_VERSION").exists():
        if database.cluster.exists():
            raise SystemExit(f"{database.cluster} exists but is not a finished database. Look inside before removing it.")
        if database.backup_file.exists():
            # Starting empty here would replace the only backup with an empty one.
            restore = input("There is a backup but no database. Type RESTORE to bring the data back: ").strip() == "RESTORE"
            if not restore:
                raise SystemExit("Nothing was changed. To start empty, first move the backup file away.")

    token, digest = secrets.token_hex(24), sha256((args.model / "selection.json").read_bytes()).hexdigest()
    programs, ready = Programs(args.data / "logs"), False
    try:
        # The model goes first, because loading it needs the most memory.
        programs.start("model", [args.model_python, "-X", "utf8", "-m", "model_service.local_tutor", args.model],
                       lambda: port_open(MODEL), 180, cwd=BACKEND,
                       env={**os.environ, "TUTOR_TOKEN": token, "SELECTION_SHA256": digest,
                            "HF_HUB_OFFLINE": "1", "HF_HUB_CACHE": str(args.model_cache)})
        with (BACKEND / "scripts/local_judge.sh").open("rb") as script:
            programs.start("judge", ["wsl.exe", "-d", "judge0", "--", "bash", "-s"],
                           lambda: answers(f"http://{HOST}:{JUDGE}/languages/54"), 120, stdin=script)
        conf = subprocess.run(["wsl.exe", "-d", "judge0", "--", "cat", "/opt/lab-judge/judge0.conf"],
                              check=True, capture_output=True, stdin=subprocess.DEVNULL).stdout.decode()
        judge_key = next(line.split("=", 1)[1] for line in conf.splitlines() if line.startswith("AUTHN_TOKEN="))
        new = not database.cluster.exists()
        if new:
            database.create(programs, restore)
        database.start(programs)
        refuse_other_data(bool(args.study), database.participants())  # before this data can replace a backup
        if not new and not database.backup():  # before any migration
            raise SystemExit("No round starts without a working backup.")

        os.environ.update({
            "DATABASE_URL": f"postgresql+psycopg://lab_tutor:{database.password}@{HOST}:{DATABASE}/postgres",
            "FRONTEND_ORIGIN": f"http://{HOST}:{SITE}", "SESSION_COOKIE_SECURE": "false",
            "PRACTICE_LOOP": "true", "EMBEDDED_WORKER": "true", "TUTOR_CHAT": "false", "QWEN_CPP_PILOT": "false",
            "STUDY_REHEARSAL": json.dumps(
                {**{kind: notice.version for kind, notice in approval.notices}, "minutes": approval.minutes,
                 "folder": str((args.study / "notices").resolve())} if approval else
                {"terms": "demo", "privacy": "demo", "research": "demo", "minutes": 30}),
            "JUDGE0_BASE_URL": f"http://{HOST}:{JUDGE}", "JUDGE0_API_KEY": judge_key, "JUDGE0_AUTH_MODE": "judge0",
            "JUDGE0_C_LANGUAGE_ID": "50", "JUDGE0_CPP_LANGUAGE_ID": "54", "JUDGE0_DEMO_ONLY": "false",
            "CODE_HELP_GO": "true", "CODE_HELP_URL": f"http://{HOST}:{MODEL}",
            "CODE_HELP_TOKEN": token, "CODE_HELP_SELECTION": digest,
        })
        with (programs.logs / "setup.log").open("wb") as log:
            for command in (["alembic", "upgrade", "head"], ["app.seed_first_lab"]):
                subprocess.run([sys.executable, "-X", "utf8", "-m", *command], cwd=BACKEND, check=True, stdout=log, stderr=log)
        from requests import Session as HTTP
        from sqlalchemy.orm import Session

        from app.core.config import get_settings
        from app.db.session import get_engine
        from app.integrations.judge0 import Judge0
        with HTTP() as http, Session(get_engine()) as db:
            judge = Judge0(http, get_settings())
            if approval:
                from app.study_task import load_task
                tasks = [load_task(db, args.study / task.folder, judge)
                         for task in (approval.initial_task, approval.follow_up_task)]
                refuse_other_data(True, database.participants(), tasks)
                person = real_participant(db, tasks)
            else:
                person = practice_round(db, judge)
        get_engine().dispose()

        programs.start("backend", [sys.executable, "-X", "utf8", "-m", "uvicorn", "app.main:app", "--host", HOST,
                                   "--port", str(API), "--no-access-log"], lambda: answers(f"http://{HOST}:{API}/health"), 60, cwd=BACKEND)
        site_env = {key: value for key, value in os.environ.items()
                    if key not in ("DATABASE_URL", "JUDGE0_API_KEY", "CODE_HELP_TOKEN")}
        programs.start("website", ["node", "node_modules/next/dist/bin/next", "start", "-H", HOST, "-p", str(SITE)],
                       lambda: answers(f"http://{HOST}:{SITE}/api/v1/courses"), 60, cwd=args.website,
                       env={**site_env, "FASTAPI_ORIGIN": f"http://{HOST}:{API}", "NEXT_TELEMETRY_DISABLED": "1"})
        if not approval:  # kept for the follow-up round, which opens three days later
            with (args.data / "practice-sign-in.txt").open("a", encoding="ascii") as saved:
                saved.write(f"{time.strftime('%Y-%m-%d %H:%M')} {person[0]} {person[1]}\n")
        if (new or approval and person) and not database.backup():
            raise SystemExit("No round starts without a working backup.")
        ready = True
        heading = "REAL STUDY" if approval else "PRACTICE ONLY, not for real participants"
        sign_in = "" if approval else f"  Username:  {person[0]}\n  Password:  {person[1]}\n"
        print(f"\nREADY - {heading}\n\n  Website:   http://{HOST}:{SITE}/\n"
              f"  Round:     http://{HOST}:{SITE}/study\n{sign_in}\n"
              "Keep this window open. Press Ctrl+C to save a last backup and stop everything.", flush=True)
        if not args.no_browser:
            webbrowser.open(f"http://{HOST}:{SITE}/")
        programs.watch(BACKUP_MINUTES * 60, database.backup)
    except KeyboardInterrupt:
        print("Stopping ...", flush=True)
    finally:
        if "database" in programs.running:
            if ready:
                database.backup()
            database.stop(programs)
        programs.stop()


if __name__ == "__main__":
    sys.path.insert(0, str(BACKEND))
    main()
