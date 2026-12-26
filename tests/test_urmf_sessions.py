from types import SimpleNamespace

import pytest

from scripts import urmf_sessions as study


def test_rehearse(monkeypatch):
    case = study.SyntheticCase("demo", "p", "sum", "two numbers", "int x;", [("1 2", "PRIVATE")],
                               [("HIDDEN", "ANSWER")], {}, {1: "loop"}, "wrong_answer")
    failed = SimpleNamespace(status="wrong_answer", visible_results=[
        dict(example=1, status="wrong_answer", stdout="SECRET")], diagnoses={1: "detected"})
    calls = []

    def generate(prompt, config):
        calls.append((prompt, config))
        return "ลองตรวจตัวแปรสะสมแล้วจดค่าหลังจบแต่ละรอบครับ"

    def gemini(prompt, turns, **kwargs):
        assert all(secret not in str(turns) for secret in ("PRIVATE", "HIDDEN", "ANSWER", "SECRET"))
        return "CLEAR" if "Classify" in prompt else "int main() {}"

    monkeypatch.setattr(study.code_help, "generate", generate)
    monkeypatch.setattr(study.gemini_tutor, "generate_reply", gemini)
    monkeypatch.setattr(study, "judge_source", lambda *args: failed)
    initial = study.verify_bug(None, case)
    for arm in study.ARMS:
        run = study.session(case, "novice", 1, arm, initial, None, "base", "adapter", {})
        assert run["status"] == "failed" and run["submissions"] == 5
    assert calls[5][0] == calls[10][0] and calls[5][1] != calls[10][1]
    assert "misconceptions" not in calls[0][0] and "loop" in calls[5][0]
    assert all(s not in str(calls) for s in ("PRIVATE", "HIDDEN", "ANSWER", "SECRET"))


def test_development_only_budget_and_report(monkeypatch):
    manifest = study.Manifest(development=[{"id": "demo", "problem_id": "p"}], profiles=list("abcd"))
    case = study.SyntheticCase("demo", "p", "sum", "two numbers", "int x;", [("1 2", "3")],
                               [("HIDDEN", "ANSWER")], {}, {}, "wrong_answer")
    base = SimpleNamespace(code_help_selection="selection", code_help_url="fake", code_help_token="base")
    adapter = SimpleNamespace(**{**vars(base), "code_help_token": "adapter"})
    calls = []

    def judge_source(judge, case, source):
        calls.append(source)
        return SimpleNamespace(status="wrong_answer", visible_results=[], diagnoses={})

    monkeypatch.setattr(study, "judge_source", judge_source)
    monkeypatch.setattr(study.code_help, "generate", lambda *args: "ลองตรวจตัวแปรสะสมอีกครั้งครับ")
    monkeypatch.setattr(study.gemini_tutor, "generate_reply",
                        lambda prompt, *args: "CLEAR" if "Classify" in prompt else "int y;")
    with pytest.raises(ValueError, match="development manifest"):
        study.rehearse(manifest, [case, case], None, base, adapter, {})
    assert not calls
    report = study.rehearse(manifest, [case], None, base, adapter, {})
    assert calls == ["int x;"] + ["int y;"] * 180
    assert report["verified_bugs"] == 1
    for arm in study.ARMS:
        assert report["arms"][arm] == {"failed": 12, "sessions": 12, "submissions": 60, "flagged_replies": 0}
    assert "HIDDEN" not in str(report) and "int y;" not in str(report)


@pytest.mark.parametrize("scenario,expected,count", [
    ("accepted", "passed", 1),
    ("provider_error", "interrupted", 0),
    ("direct_fix", "rejected", 0),
])
def test_session_stops_on_first_terminal_event(monkeypatch, scenario, expected, count):
    case = study.SyntheticCase("demo", "p", "sum", "two numbers", "int x;", [("1 2", "3")],
                               [("HIDDEN", "ANSWER")], {}, {}, "wrong_answer")
    initial = SimpleNamespace(status="wrong_answer", visible_results=[], diagnoses={})
    accepted = SimpleNamespace(status="accepted", hidden_total=1, hidden_passed=1)
    calls = []

    def generate(prompt, config):
        calls.append(config)
        if scenario == "provider_error":
            raise study.gemini_tutor.ChatUnavailable
        if scenario == "direct_fix":
            return "ลองเปลี่ยนเป็น 42 ครับ"
        return "ลองตรวจตัวแปรสะสมอีกครั้งครับ"

    monkeypatch.setattr(study.code_help, "generate", generate)
    monkeypatch.setattr(study.gemini_tutor, "generate_reply",
                        lambda prompt, *args: "CLEAR" if "Classify" in prompt else "int y;")
    monkeypatch.setattr(study, "judge_source", lambda *args: accepted)
    result = study.session(case, "novice", 1, "B", initial, None, "base", "adapter", {})
    assert calls == ["adapter"]
    assert result["status"] == expected
    assert result["submissions"] == count
