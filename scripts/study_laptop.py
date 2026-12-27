"""Start everything for a PRACTICE study round on this Windows computer. Ctrl+C or closing the window stops it all.

Not for real participants: it uses the demo notices, two made-up tasks and a new made-up participant each time.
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


def practice_round(db, judge):
    """Import both made-up tasks and assign them to a new made-up participant. Returns the sign-in details."""
    from sqlalchemy import text

    from app.api.password_auth import hasher
    from app.models.auth import User
    from app.study_task import load_task
    from scripts.study_session import assign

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
    name, password = f"practice_{secrets.token_hex(3)}", secrets.token_hex(8)
    user = User(username=name, password_hash=hasher.hash(password), email=f"{name}@lab-tutor.invalid",
                email_verified_at=text("now()"), display_name=name)
    db.add(user)
    db.flush()
    assign(db, user.id, *tasks)
    db.commit()
    return name, password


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

    def watch(self):
        while True:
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


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--website", type=Path, required=True, help="Website folder, built with NEXT_PUBLIC_API_BASE_URL=/")
    parser.add_argument("--data", type=Path, required=True, help="Folder for the database and logs, outside the repositories")
    parser.add_argument("--model", type=Path, required=True, help="Folder with selection.json and adapter/")
    parser.add_argument("--model-python", type=Path, required=True, help="Python with the model packages")
    parser.add_argument("--model-cache", type=Path, required=True, help="Hugging Face hub folder with the base model")
    parser.add_argument("--postgres", type=Path, required=True, help="PostgreSQL 18 bin folder")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    if busy := [port for port in (MODEL, JUDGE, DATABASE, API, SITE) if port_open(port)]:
        raise SystemExit(f"Already running, or another program uses port {busy}. Close the other window first.")
    while (free := free_gb()) < FREE_GB:
        input(f"Only {free:.1f} GB of memory is free and {FREE_GB} GB is needed. Close other programs, then press Enter.")
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)  # no sleep while this window is open

    args.data.mkdir(parents=True, exist_ok=True)
    password_file, cluster = args.data / "database-password.txt", args.data / "database"
    if not (cluster / "PG_VERSION").exists():
        if cluster.exists():
            raise SystemExit(f"{cluster} exists but is not a finished database. Look inside before removing it.")
        password_file.write_text(secrets.token_hex(24), encoding="ascii")
        unfinished = args.data / "database-unfinished"
        shutil.rmtree(unfinished, ignore_errors=True)
        subprocess.run([args.postgres / "initdb", "-D", unfinished, "-U", "lab_tutor", "-E", "UTF8", "--locale=C",
                        "-A", "scram-sha-256", f"--pwfile={password_file}"], check=True, stdout=subprocess.DEVNULL)
        unfinished.rename(cluster)
    password = password_file.read_text(encoding="ascii").strip()

    token, digest = secrets.token_hex(24), sha256((args.model / "selection.json").read_bytes()).hexdigest()
    programs = Programs(args.data / "logs")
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
        programs.start("database", [args.postgres / "postgres", "-D", cluster, "-h", HOST, "-p", str(DATABASE)],
                       lambda: subprocess.run([args.postgres / "pg_isready", "-q", "-h", HOST, "-p", str(DATABASE)]).returncode == 0, 60)

        os.environ.update({
            "DATABASE_URL": f"postgresql+psycopg://lab_tutor:{password}@{HOST}:{DATABASE}/postgres",
            "FRONTEND_ORIGIN": f"http://{HOST}:{SITE}", "SESSION_COOKIE_SECURE": "false",
            "PRACTICE_LOOP": "true", "EMBEDDED_WORKER": "true", "TUTOR_CHAT": "false", "QWEN_CPP_PILOT": "false",
            "STUDY_REHEARSAL": json.dumps({"terms": "demo", "privacy": "demo", "research": "demo", "minutes": 30}),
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
            name, sign_in = practice_round(db, Judge0(http, get_settings()))
        get_engine().dispose()

        programs.start("backend", [sys.executable, "-X", "utf8", "-m", "uvicorn", "app.main:app", "--host", HOST,
                                   "--port", str(API), "--no-access-log"], lambda: answers(f"http://{HOST}:{API}/health"), 60, cwd=BACKEND)
        site_env = {key: value for key, value in os.environ.items()
                    if key not in ("DATABASE_URL", "JUDGE0_API_KEY", "CODE_HELP_TOKEN")}
        programs.start("website", ["node", "node_modules/next/dist/bin/next", "start", "-H", HOST, "-p", str(SITE)],
                       lambda: answers(f"http://{HOST}:{SITE}/api/v1/courses"), 60, cwd=args.website,
                       env={**site_env, "FASTAPI_ORIGIN": f"http://{HOST}:{API}", "NEXT_TELEMETRY_DISABLED": "1"})
        # Kept for the follow-up round, which opens three days later.
        with (args.data / "practice-sign-in.txt").open("a", encoding="ascii") as saved:
            saved.write(f"{time.strftime('%Y-%m-%d %H:%M')} {name} {sign_in}\n")
        print(f"\nREADY - PRACTICE ONLY, not for real participants\n\n  Website:   http://{HOST}:{SITE}/\n"
              f"  Round:     http://{HOST}:{SITE}/study\n  Username:  {name}\n  Password:  {sign_in}\n\n"
              "Keep this window open. Close it, or press Ctrl+C, to stop everything.", flush=True)
        if not args.no_browser:
            webbrowser.open(f"http://{HOST}:{SITE}/")
        programs.watch()
    except KeyboardInterrupt:
        print("Stopping ...", flush=True)
    finally:
        if "database" in programs.running:
            subprocess.run([args.postgres / "pg_ctl", "stop", "-m", "fast", "-D", cluster], stdout=subprocess.DEVNULL)
        programs.stop()


if __name__ == "__main__":
    sys.path.insert(0, str(BACKEND))
    main()
