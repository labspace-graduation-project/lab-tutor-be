import json
import logging
from threading import Event
from unittest.mock import MagicMock

import pytest
from requests import Timeout
from sqlalchemy.exc import SQLAlchemyError

from app import worker
from app.integrations.judge0 import encode


SOURCE = "int main(){ /* student_source_canary */ return 0; }"


@pytest.mark.parametrize("language", ["c", "cpp"])
@pytest.mark.parametrize("failure", [None, "timeout", "database"])
def test_judging_logs_exclude_student_data(
    client, problem_id, make_user, monkeypatch, caplog, capsys, language, failure
):
    token = make_user("log-test")
    cookies = {"lab_tutor_session": token}
    caplog.set_level(logging.INFO)
    # Exercise SQL parameter hiding even when statement logging is enabled.
    caplog.set_level(logging.INFO, logger="sqlalchemy.engine")
    created = client.post(
        "/api/v1/submissions", cookies=cookies,
        json={"problem_id": problem_id, "language": language, "source_code": SOURCE},
    )
    assert created.status_code == 202
    inputs = []

    def judge_request(self, method, url, **kwargs):
        if method == "POST":
            payload = kwargs["json"]
            assert payload["source_code"] == encode(SOURCE)
            inputs.append(payload["stdin"])
            if failure == "timeout":
                raise Timeout(SOURCE)
            data = {"token": "synthetic"}
        else:
            data = {"status": {"id": 3}, "stdout": encode("3")}
        response = MagicMock(status_code=200)
        response.__enter__.return_value = response
        response.iter_content.return_value = [json.dumps(data).encode()]
        return response

    def fail_write(*args, **kwargs):
        raise SQLAlchemyError(SOURCE)

    monkeypatch.setattr(worker.HTTPSession, "request", judge_request)
    if failure == "database":
        monkeypatch.setattr(worker.judging, "finish_attempt", fail_write)
        monkeypatch.setattr(worker, "sleep", lambda seconds: None)

    # Stop after claiming this submission, without polling an empty queue.
    stop = Event()
    take_work = worker.take_work

    def claim_once():
        stop.set()
        return take_work()

    monkeypatch.setattr(worker, "take_work", claim_once)
    monkeypatch.setattr(worker, "wake", Event())
    worker.wake.set()
    worker.main(stop)
    if failure == "database":
        assert "Judging worker database operation failed" in caplog.text
    else:
        result = client.get(created.headers["Location"], cookies=cookies)
        assert result.json()["status"] == ("judging_error" if failure else "wrong_answer")
    expected = ["1 2"] if failure == "timeout" else ["1 2", "SECRET-IN"]
    assert inputs == [encode(value) for value in expected]

    assert any(record.name.startswith("sqlalchemy.engine") for record in caplog.records)
    captured = capsys.readouterr()
    logs = caplog.text + captured.out + captured.err
    for private in ("student_source_canary", encode(SOURCE), "SECRET-IN", "SECRET-OUT", encode("SECRET-IN"), token):
        assert private not in logs
