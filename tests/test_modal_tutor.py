import importlib
import json
import sys
from unittest.mock import MagicMock

import pytest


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
    for change in ({"lines": []}, {"lines": ["a;"] * 10}, {"lines": ["}", "{"]}, {"lines": ["a;\nb;"]}, {"lines": "a;"},
                   {"lines": [1]}, {"input": None}, {"statement": 3}, {"source": "x"}):
        assert read({**GOOD, **change}) is None
    assert read([1]) is None and service.read_request(b"{", False) is None and service.read_request(b"\xff", False) is None


def test_prompt_and_choices(service):
    assert service.question(GOOD).endswith("หาผลรวม\nInput: 2 3\n1: int a,b;cin>>a>>b;\n2: if(a){\n3: }\n4: cout<<a-b;")
    assert service.choices(GOOD["lines"]) == [1, 2, 4]
    assert service.before_answer("a differs.\n**Faulty line**: 4") == "a differs.\nFaulty line: "
    assert service.before_answer("cut off") == "cut off\nFaulty line: "
