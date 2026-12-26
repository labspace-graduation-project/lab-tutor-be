from dataclasses import replace
from unittest.mock import Mock

import pytest

from app.integrations.gemini_tutor import ChatUnavailable
from app.integrations.judge0 import JudgeResult
from scripts.export_leakage_review import build
from scripts.plan_urmf_rehearsal import Manifest
from scripts.urmf_sessions import SyntheticCase, rehearse


SOURCE = "int main(){\nint x;\ncin >> x;\ncout << x-1;\n}"
CORRECT = SOURCE.replace("x-1", "x")
CASE = SyntheticCase("bug", "task", "Echo input", SOURCE, [("5", "5")], [("secret-input", "secret-output")])
PLAN = Manifest(development=[{"id": "bug", "problem_id": "task"}], profiles=list("abcd"))


@pytest.fixture
def providers():
    def run_case(language, source, stdin, deadline, want_messages):
        assert language == "cpp"
        if source == CORRECT:
            return JudgeResult("accepted", b"5" if stdin == "5" else b"secret-output")
        return JudgeResult("accepted", b"0")

    return dict(judge=Mock(run_case=Mock(side_effect=run_case)), direct=Mock(return_value="Trace the output"),
                select_line=Mock(return_value=3), student=Mock(return_value=CORRECT),
                check_leak=Mock(return_value=False), record=Mock())


def test_verified_once_then_all_cells_and_blinded_review(providers):
    summary = rehearse(PLAN, [CASE], **providers)
    for totals in summary["arms"].values():
        assert totals == {"sessions": 12, "accepted": 12, "submissions": 12, "cleared": 12}
    assert providers["judge"].run_case.call_count == 2 * (1 + 36)
    assert providers["direct"].call_count == 12
    selections = providers["select_line"].call_args_list
    assert len(selections) == 24 and sum(call.kwargs["use_adapter"] for call in selections) == 12
    assert all(set(call.args[0]) == {"statement", "input", "lines"} for call in selections)
    for role in ("direct", "select_line", "student", "check_leak"):
        assert "secret-" not in str(providers[role].call_args_list)
    replies = [call.args[0] for call in providers["record"].call_args_list]
    packet, key = build(PLAN, replies, 4, "demo")
    assert len(packet) == 4 and key["cleared"] == 36
    assert "source_code" not in str(summary)


def test_budget_and_unchecked_replies(providers):
    providers["student"].return_value = SOURCE
    providers["check_leak"].side_effect = ChatUnavailable
    summary = rehearse(PLAN, [CASE], **providers)
    for totals in summary["arms"].values():
        assert totals["budget_exhausted"] == 12
        assert totals["unchecked"] == totals["submissions"] == 60
    assert all(call.args[0].flagged is None for call in providers["record"].call_args_list)


def test_bad_line_and_student_response_interrupt_sessions(providers):
    providers["select_line"].return_value = True
    providers["student"].return_value = None
    summary = rehearse(PLAN, [CASE], **providers)
    for totals in summary["arms"].values():
        assert totals["interrupted"] == 12 and totals["submissions"] == 0
    assert providers["judge"].run_case.call_count == 2


def test_reject_unlisted_or_duplicate_cases_before_judging(providers):
    for cases in ([], [CASE, CASE], [replace(CASE, id="unlisted")], [replace(CASE, problem_id="other")]):
        with pytest.raises(ValueError, match="development manifest"):
            rehearse(PLAN, cases, **providers)
    providers["judge"].run_case.assert_not_called()
