"""Opt-in: the Range Sum API through the real Next.js proxy (GRA-36). Synthetic pack, accounts and judge.

Build lab-tutor-fe, then run with FRONTEND_DIR=<path to lab-tutor-fe>.
"""
import json
import os
import socket
import subprocess
import threading
import time
from uuid import uuid4

import httpx
import pytest
import uvicorn
from sqlalchemy import text

from app import worker
from app.api.password_auth import hasher
from app.core.config import get_settings
from app.main import app
from app.models.auth import User
from app.practice_content import CODES, load_pack
from app.repositories import judging
from app.seed_first_lab import seed_first_lab
from tests.conftest import ORIGIN
from tests.test_practice_content import SyntheticJudge

pytestmark = pytest.mark.skipif(not os.environ.get("FRONTEND_DIR"), reason="set FRONTEND_DIR to a built lab-tutor-fe")

PASSWORD = "synthetic-password"
EXPECTED_SENTINEL = "HIDDEN-EXPECTED-7f3a91"


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture
def pack(db, tmp_path):
    seed_first_lab(db)
    db.commit()

    def question(name):
        return {"prompt": f"{name} question", "answer": f"KEY-{name}", "explanation": f"{name} explanation"}

    (tmp_path / "range-sum.json").write_text(json.dumps({
        "checks": [question("first"), question("second")],
        "lessons": [{**question("lesson"), "title": "Boundaries", "objective": "Goal", "example": "Demo", "body": "Body"}],
        "labels": ["right end", "left end"],
        "probes": [{"values": [70001, 80002, 90003], "left": 0, "right": 2}],
    }))
    for language in ("c", "cpp"):
        for program in ["reference", *(f"{code}-{n}" for code in CODES for n in (1, 2))]:
            (tmp_path / f"{program}.{language}").write_text(program)
    load_pack(db, tmp_path, SyntheticJudge())
    db.execute(text("""
        INSERT INTO hidden_tests (problem_id, position, input, expected_output)
        SELECT lab.problem_id, 20001, :input, :expected FROM practice_skill_problems lab WHERE lab.role = 'lab'
    """), {"input": "2\n60007 60008\n1\n0 1\n", "expected": EXPECTED_SENTINEL})
    for name in ("student_c", "student_cpp"):
        db.add(User(username=name, password_hash=hasher.hash(PASSWORD), email=f"{name}@example.com",
                    email_verified_at=text("now()"), display_name=name))
    db.commit()


@pytest.fixture
def site(pack, monkeypatch):
    monkeypatch.setattr(get_settings(), "practice_loop", True)
    api_port, site_port = free_port(), free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=api_port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{site_port}"
    process = subprocess.Popen(
        ["node", "node_modules/next/dist/bin/next", "start", "--hostname", "127.0.0.1", "--port", str(site_port)],
        cwd=os.environ["FRONTEND_DIR"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        env={**os.environ, "FASTAPI_ORIGIN": f"http://127.0.0.1:{api_port}"},
    )
    try:
        for _ in range(60):
            try:
                if httpx.get(f"{url}/api/v1/courses").status_code == 200:
                    break
            except httpx.TransportError:
                pass
            time.sleep(0.5)
        else:
            pytest.fail("The website proxy did not start")
        yield url
    finally:
        process.terminate()
        process.wait(10)
        server.should_exit = True
        thread.join(10)


def count(db, table):
    db.rollback()
    return db.scalar(text(f"SELECT count(*) FROM {table}"))


def test_range_sum_through_the_proxy(site, db):
    seen = []

    def record(response):
        seen.append(response.read().decode())
        assert response.headers["cache-control"] == "private, no-store"

    def browser():
        return httpx.Client(base_url=f"{site}/api/v1", headers={"Origin": ORIGIN},
                            event_hooks={"response": [record]}, timeout=30)

    with browser() as guest:
        course = guest.get("/courses").json()[0]["id"]
        skill = guest.get(f"/courses/{course}/skills").json()[0]
        assert set(skill) == {"id", "slug", "name", "position", "lab_problem_id"}
        path = f"/skills/{skill['id']}"
        answer = {"item_id": 1, "answer": "x", "request_id": str(uuid4())}
        done = {"lesson_id": 1, "exercise_answer": "x", "request_id": str(uuid4())}
        for cookie in (None, "forged" * 8):
            if cookie:
                guest.cookies.set("lab_tutor_session", cookie)
            assert guest.get(f"{path}/check").status_code == 401
            assert guest.get(f"{path}/lesson").status_code == 401
            assert guest.post(f"{path}/check/answers", json=answer).status_code == 401
            assert guest.post(f"{path}/lesson/complete", json=done).status_code == 401
    records = ("practice_check_answers", "practice_lesson_completions", "practice_activity_requests")
    assert [count(db, table) for table in records] == [0, 0, 0]

    # The C student misses the first answer. The C++ student gets everything right.
    for language, first, recommend in (("c", "wrong", "lesson"), ("cpp", "KEY-first", "lab")):
        with browser() as student:
            login = student.post("/auth/login", json={"username": f"student_{language}", "password": PASSWORD})
            assert login.status_code == 200 and "httponly" in login.headers["set-cookie"].lower()
            lab = student.get(f"/problems/{skill['lab_problem_id']}").json()
            assert next(item["code"] for item in lab["starter_code"] if item["language"] == language)

            items = student.get(f"{path}/check").json()["items"]
            assert [set(item) for item in items] == [{"id", "kind", "prompt", "code"}] * 2
            body = {"item_id": items[0]["id"], "answer": first, "request_id": str(uuid4())}
            assert student.post(f"{path}/check/answers", json=body,
                                headers={"Origin": "https://other.invalid"}).status_code == 403
            graded = student.post(f"{path}/check/answers", json=body).json()
            assert graded == {"correct": language == "cpp", "explanation": "first explanation", "recommend": None}
            assert student.post(f"{path}/check/answers", json=body).json() == graded
            changed = {**body, "answer": "KEY-first"}
            if language == "c":
                assert student.post(f"{path}/check/answers", json=changed).status_code == 409
            # A later correct answer does not replace the first one.
            again = student.post(f"{path}/check/answers", json={**changed, "request_id": str(uuid4())}).json()
            assert again["correct"] is (language == "cpp")
            last = student.post(f"{path}/check/answers", json={
                "item_id": items[1]["id"], "answer": " KEY-second ", "request_id": str(uuid4())}).json()
            assert last["correct"] and last["recommend"] == recommend

            sent = student.post("/submissions", json={
                "problem_id": skill["lab_problem_id"], "language": language, "source_code": "left"})
            assert sent.status_code == 202
            work = worker.take_work()
            assert work.language == language
            result = worker.execute(SyntheticJudge(), work)
            judging.finish_attempt(db, work.id, result.status, result.visible_results,
                                   result.hidden_total, result.hidden_passed, result.diagnoses)
            db.commit()
            attempt = student.get(f"/submissions/{sent.json()['id']}").json()
            assert attempt["status"] == "wrong_answer"
            # The sentinel case was really judged, so a leak had its chance.
            cases = judging.marked_cases(db, skill["lab_problem_id"], True)[0]
            assert EXPECTED_SENTINEL in [expected for _, expected in cases]
            assert attempt["hidden_summary"]["total"] == len(cases)
            assert [item["code"] for item in attempt["diagnostics"]] == ["left_end_excluded"]
            assert attempt["diagnostics"][0]["lesson_available"]

            for query in ({}, {"mistake": "left_end_excluded"}):
                lessons = student.get(f"{path}/lesson", params=query).json()["lessons"]
                assert set(lessons[0]) == {"id", "position", "title", "objective", "body", "exercise"}
                assert lessons[0]["exercise"] == {"prompt": "lesson question"}
                body = {"lesson_id": lessons[0]["id"], "exercise_answer": "KEY-lesson", "request_id": str(uuid4())}
                finished = student.post(f"{path}/lesson/complete", json=body)
                assert finished.json() == {"correct": True, "explanation": "lesson explanation"}
                assert student.post(f"{path}/lesson/complete", json=body).json() == finished.json()

    # One saved answer per item and attempt key, two lessons per student, no duplicates from retries.
    assert count(db, "practice_check_answers") == 4
    assert count(db, "practice_lesson_completions") == 4
    private = db.scalars(text("""
        SELECT input FROM hidden_tests UNION SELECT code FROM practice_mistake_types WHERE code = 'right_end_excluded'
    """)).all()
    # The sentinel, then the probe's right answer and both diagnostic outputs.
    outputs = [EXPECTED_SENTINEL, "240006", "150003", "170005"]
    assert set(outputs) <= set(db.scalars(text("""
        SELECT expected_output FROM hidden_tests UNION SELECT output FROM practice_diagnostic_patterns
    """)))
    assert len(seen) > 40
    for body in seen:
        assert "KEY-" not in body and "exercise_answer" not in body
        assert not any(json.dumps(value)[1:-1] in body for value in private)
        assert not any(value in body for value in outputs)
