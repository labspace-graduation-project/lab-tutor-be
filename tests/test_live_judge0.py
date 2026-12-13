"""Opt-in checks against a real Judge0. Run with LIVE_JUDGE0=1; uses synthetic code and cases only.

Defaults to the public Judge0 CE instance and language IDs from the README. Override with
LIVE_JUDGE0_URL, LIVE_JUDGE0_C_ID and LIVE_JUDGE0_CPP_ID. Never point this at student data.
"""
import os
from time import monotonic

import pytest
from requests import Session

from app.core.config import get_settings
from app.integrations.judge0 import Judge0
from app.services.judging import judge_cases
from app.worker import execute, take_work

pytestmark = pytest.mark.skipif(os.environ.get("LIVE_JUDGE0") != "1", reason="set LIVE_JUDGE0=1 to call a real Judge0")

ADD_C = """#include <stdio.h>
int main(){int a,b;scanf("%d %d",&a,&b);printf("%d",a+b);return 0;}"""
ADD_CPP = "#include <iostream>\nint main(){int a,b;std::cin>>a>>b;std::cout<<a+b<<std::endl;}"


@pytest.fixture(scope="module")
def judge():
    settings = get_settings().model_copy(update={
        "judge0_base_url": os.environ.get("LIVE_JUDGE0_URL", "https://ce.judge0.com"),
        "judge0_c_language_id": int(os.environ.get("LIVE_JUDGE0_C_ID", "103")),
        "judge0_cpp_language_id": int(os.environ.get("LIVE_JUDGE0_CPP_ID", "105")),
    })
    with Session() as http:
        yield Judge0(http, settings)


def run(judge, language, source, expected="3"):
    return judge_cases(judge, language, source, [("1 2", expected)], [])


def test_accepted_c_and_cpp(judge):
    assert run(judge, "c", ADD_C).status == "accepted"
    assert run(judge, "cpp", ADD_CPP).status == "accepted"


def test_wrong_answer(judge):
    assert run(judge, "c", ADD_C, expected="4").status == "wrong_answer"


def test_compile_error(judge):
    assert run(judge, "c", "int main( {").status == "compile_error"


def test_runtime_error(judge):
    assert run(judge, "c", "int main(){return 1;}").status == "runtime_error"
    assert run(judge, "c", "int main(){int *p=0;return *p;}").status == "runtime_error"


def test_infinite_loop_hits_the_time_limit(judge):
    started = monotonic()
    assert run(judge, "c", "int main(){for(;;){}}").status == "time_limit"
    assert monotonic() - started < 30


def test_unreachable_provider_is_a_judging_error_not_a_crash():
    settings = get_settings().model_copy(update={"judge0_base_url": "https://judge0.invalid"})
    with Session() as http:
        assert run(Judge0(http, settings), "c", ADD_C).status == "judging_error"


def test_full_submission_through_queue_and_worker_with_hidden_summary(judge, client, problem_id, make_user, db):
    from app.repositories import judging

    # The fixture problem's cases are "1 2" -> "3" (visible) and a hidden case that is not a sum, so
    # an honest adder passes the visible example and fails the hidden one.
    token = make_user("a")
    created = client.post(
        "/api/v1/submissions", json={"problem_id": problem_id, "language": "c", "source_code": ADD_C},
        cookies={"lab_tutor_session": token},
    )
    work = take_work()
    result = execute(judge, work)
    judging.finish_attempt(db, work.id, result.status, result.visible_results, result.hidden_total, result.hidden_passed)
    db.commit()
    body = client.get(created.headers["Location"], cookies={"lab_tutor_session": token}).json()
    assert body["status"] == "wrong_answer"
    assert body["visible_results"][0]["status"] == "accepted"
    assert body["hidden_summary"] == {"passed": 0, "total": 1}


def test_recommendations_follow_real_judged_submissions(judge, client, make_problem, make_user, db):
    from app.repositories import judging

    first, second = make_problem("First"), make_problem("Second")
    cookies = {"lab_tutor_session": make_user("a")}
    # Passes the fixture's hidden case too: its input is not two integers.
    solves_all = """#include <stdio.h>
int main(){int a,b;if(scanf("%d %d",&a,&b)==2)printf("%d",a+b);else printf("SECRET-OUT");return 0;}"""

    def submit(source):
        created = client.post(
            "/api/v1/submissions", json={"problem_id": first, "language": "c", "source_code": source}, cookies=cookies,
        )
        work = take_work()
        result = execute(judge, work)
        judging.finish_attempt(db, work.id, result.status, result.visible_results, result.hidden_total, result.hidden_passed)
        db.commit()
        return client.get(created.headers["Location"], cookies=cookies).json()["status"]

    def recommended():
        return {r["problem_id"]: r["reason"] for r in client.get("/api/v1/me/recommendations", cookies=cookies).json()}

    before = recommended()
    assert submit(ADD_C) == "wrong_answer"
    after_failure = recommended()
    assert after_failure[first] != before.get(first) and after_failure[first].startswith("กลับไปลองข้อ")
    assert submit(solves_all) == "accepted"
    after_solve = recommended()
    assert first not in after_solve and second in after_solve
    print("before:", before, "after failure:", after_failure, "after solve:", after_solve, sep="\n")
