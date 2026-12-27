import hashlib
import importlib
import json
import sys
from threading import Thread
from unittest.mock import MagicMock

import pytest
import requests
from fastapi.testclient import TestClient


@pytest.fixture
def service(monkeypatch):
    monkeypatch.setitem(sys.modules, "modal", MagicMock())
    sys.modules.pop("model_service.modal_tutor", None)
    yield importlib.import_module("model_service.modal_tutor")
    sys.modules.pop("model_service.modal_tutor", None)


GOOD = {"statement": "หาผลรวม", "input": "2 3", "lines": ["int a,b;cin>>a>>b;", "if(a){", "}", "cout<<a-b;"]}


def test_request_contract(service):
    read = lambda value, research=False: service.read_request(json.dumps(value).encode(), research)
    assert read(GOOD) == GOOD and read(GOOD, True) == GOOD
    assert read({"prompt": "x"}, True) == {"prompt": "x"} and read({"prompt": "x"}) is None
    for change in ({"lines": []}, {"lines": ["a;"] * 21}, {"lines": ["}", "{"]}, {"lines": ["a;\nb;"]}, {"lines": "a;"},
                   {"lines": [1]}, {"input": None}, {"statement": 3}, {"source": "x"}):
        assert read({**GOOD, **change}) is None
    assert read({**GOOD, "lines": ["a;"] * 20})
    assert read([1]) is None and service.read_request(b"{", False) is None and service.read_request(b"\xff", False) is None


def test_prompt_and_choices(service):
    assert service.question(GOOD).endswith("หาผลรวม\nInput: 2 3\n1: int a,b;cin>>a>>b;\n2: if(a){\n3: }\n4: cout<<a-b;")
    assert service.choices(GOOD["lines"]) == [1, 2, 4]
    assert service.before_answer("a differs.\n**Faulty line**: 4") == "a differs.\nFaulty line: "
    assert service.before_answer("cut off") == "cut off\nFaulty line: "


def test_line_choice_covers_two_digits(service):
    digits, stop = list(range(10)), 10

    def after(**scores):
        table = {key[1:]: [value.get(token, -9.0) for token in range(11)] for key, value in scores.items()}
        return MagicMock(side_effect=lambda text: table[text])

    # Up to nine lines, one look decides and braces are never chosen.
    look = after(_={3: 0.0, 2: -1.0})
    assert service.best_line(["a;", "b;", "}"], digits, stop, look) == 2
    look.assert_called_once_with("")
    lines = ["a;"] * 20
    one = {1: -0.1, 7: -2.0}
    assert service.best_line(lines, digits, stop, after(_=one, _1={4: -0.1, stop: -3.0}, _2={})) == 14
    assert service.best_line(lines, digits, stop, after(_=one, _1={4: -3.0, stop: -0.1}, _2={})) == 1
    assert service.best_line(lines, digits, stop, after(_={2: -0.1}, _1={}, _2={0: -0.1, stop: -3.0})) == 20
    # Line 21 does not exist, however likely the model finds it.
    assert service.best_line(lines, digits, stop, after(_={2: -0.1}, _1={}, _2={1: 0.0, stop: -3.0})) == 2


def test_local_server_follows_the_same_contract(service):
    sys.modules.pop("model_service.local_tutor", None)
    local = importlib.import_module("model_service.local_tutor")
    generate = MagicMock(return_value=4)
    with pytest.raises(RuntimeError):
        local.create_server(0, generate, "digest", " ")
    server = local.create_server(0, generate, "digest", "student")
    assert server.server_address[0] == "127.0.0.1"
    Thread(target=server.serve_forever, daemon=True).start()

    def send(token="student", **body):
        return requests.post(f"http://127.0.0.1:{server.server_port}/", timeout=5,
                             headers={"Authorization": "Bearer " + token}, **body)

    try:
        assert send("other", json=GOOD).status_code == 401
        assert send(json={"prompt": "test"}).status_code == 422
        assert send(data=iter([b"{}"])).status_code == 411
        generate.assert_not_called()
        assert send(json=GOOD).json() == {"line": 4, "selection": "digest"}
        generate.assert_called_once_with(GOOD, False)
        generate.side_effect = RuntimeError("private-canary")
        response = send(json=GOOD)
        assert response.status_code == 503 and "private-canary" not in response.text
        generate.side_effect = service.TooLong
        assert send(json=GOOD).status_code == 413
    finally:
        server.shutdown()
        server.server_close()


def test_selection_and_adapter_integrity(service, tmp_path):
    adapter = tmp_path / "adapter"
    adapter.mkdir()
    files = {}
    for name in ("adapter_model.safetensors", "adapter_config.json"):
        (adapter / name).write_bytes(b"fixture")
        files[f"adapter/{name}"] = hashlib.sha256(b"fixture").hexdigest()
    report = {"selected": {"files": files}}
    raw = json.dumps(report).encode()
    (tmp_path / "selection.json").write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    assert service.verified_selection(tmp_path, digest) == (digest, report)
    with pytest.raises(RuntimeError, match="Unpinned"):
        service.verified_selection(tmp_path, "wrong")
    (adapter / "adapter_config.json").write_bytes(b"changed")
    with pytest.raises(RuntimeError, match="Adapter mismatch"):
        service.verified_selection(tmp_path, digest)


def test_service_separates_research_and_line_selection(service):
    generate = MagicMock(return_value=4)
    with pytest.raises(RuntimeError):
        service.create_api(generate, "digest", "same", "same")
    with TestClient(service.create_api(generate, "digest", "student", "research")) as client:
        assert client.post("/", json=GOOD).status_code == 401
        client.headers["Authorization"] = "Bearer student"
        assert client.post("/", json={"prompt": "test"}).status_code == 422
        assert client.post("/", content=b"x" * 65537).status_code == 413
        generate.assert_not_called()
        assert client.post("/", json=GOOD).json() == {"line": 4, "selection": "digest"}
        generate.assert_called_once_with(GOOD, False)
        for bad in (True, 3, 100, "model trace"):
            generate.return_value = bad
            assert client.post("/", json=GOOD).status_code == 503
        client.headers["Authorization"] = "Bearer research"
        generate.return_value = "synthetic"
        assert client.post("/", json={"prompt": "test"}).json() == {"reply": "synthetic", "selection": "digest"}
        generate.assert_called_with({"prompt": "test"}, True)
        generate.side_effect = RuntimeError("private-canary")
        response = client.post("/", json=GOOD)
        assert response.status_code == 503 and "private-canary" not in response.text
