import hashlib
import json

import pytest
from fastapi.testclient import TestClient

from model_service.inference import create_api, verified_selection


def test_selection_and_adapter_integrity(tmp_path):
    (tmp_path / "adapter").mkdir()
    files = {}
    for name in ("adapter/adapter_model.safetensors", "adapter/adapter_config.json"):
        (tmp_path / name).write_bytes(b"fixture")
        files[name] = hashlib.sha256(b"fixture").hexdigest()
    report = {"selected": {"files": files}}
    raw = json.dumps(report).encode()
    (tmp_path / "selection.json").write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    assert verified_selection(tmp_path, digest) == report
    with pytest.raises(RuntimeError, match="Unpinned"):
        verified_selection(tmp_path, "wrong")
    (tmp_path / "adapter/adapter_config.json").write_bytes(b"changed")
    with pytest.raises(RuntimeError, match="Adapter mismatch"):
        verified_selection(tmp_path, digest)


def test_service_access_and_failures():
    calls = []

    def generate(prompt, base):
        calls.append(base)
        if prompt == "fail":
            raise RuntimeError("private-canary")
        return "synthetic"

    with pytest.raises(RuntimeError):
        create_api(generate, "selection", "same", "same")
    with TestClient(create_api(generate, "selection", "tutor", "base")) as client:
        assert client.post("/", json={"prompt": "test"}).status_code == 401
        client.headers["Authorization"] = "Bearer tutor"
        for payload in ({"prompt": "x", "base": True}, {"prompt": " "}, {"prompt": None}):
            assert client.post("/", json=payload).status_code == 422
        assert client.post("/", content=b"x" * 65537).status_code == 413
        assert calls == []
        assert client.post("/", json={"prompt": "test"}).json() == {"reply": "synthetic", "selection": "selection"}
        client.headers["Authorization"] = "Bearer base"
        assert client.post("/", json={"prompt": "test"}).status_code == 200
        assert calls == [False, True]
        failure = client.post("/", json={"prompt": "fail"})
        assert failure.status_code == 503 and "private-canary" not in failure.text
