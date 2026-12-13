from app.integrations.judge0 import JudgeResult, JudgeUnavailable
from app.services.judging import judge_cases, normalize_output


class FakeJudge:
    """Returns scripted results in order; records the stdin of each call."""

    def __init__(self, *results):
        self.results = list(results)
        self.inputs = []

    def run_case(self, language, source, stdin, deadline, want_messages=True):
        self.inputs.append(stdin)
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


def ok(out):
    return JudgeResult("accepted", out.encode())


def test_normalize_output_ignores_crlf_and_trailing_whitespace():
    assert normalize_output(b"1\r\n2\r\n\r\n") == b"1\n2"


def test_run_without_hidden_cases_reports_no_hidden_summary():
    outcome = judge_cases(FakeJudge(ok("3\n")), "c", "src", [("1 2", "3")], [])
    assert outcome.status == "accepted"
    assert outcome.hidden_total is None
    assert outcome.visible_results == [{"example": 1, "status": "accepted", "stdout": "3\n"}]


def test_wrong_answer_on_hidden_counts_passes_without_leaking_cases():
    judge = FakeJudge(ok("3"), ok("5"), ok("wrong"))
    outcome = judge_cases(judge, "cpp", "src", [("a", "3")], [("b", "5"), ("c", "7")])
    assert outcome.status == "wrong_answer"
    assert (outcome.hidden_total, outcome.hidden_passed) == (2, 1)
    assert len(outcome.visible_results) == 1  # hidden stdout is never returned


def test_first_failure_sets_verdict_and_later_cases_still_run():
    judge = FakeJudge(JudgeResult("compile_error"), ok("x"))
    outcome = judge_cases(judge, "c", "src", [("a", "x"), ("b", "x")], [])
    assert outcome.status == "compile_error"
    assert len(judge.inputs) == 2


def test_provider_failure_becomes_judging_error():
    assert judge_cases(FakeJudge(JudgeUnavailable()), "c", "s", [("a", "b")], []).status == "judging_error"
    assert judge_cases(FakeJudge(JudgeResult("judging_error")), "c", "s", [("a", "b")], []).status == "judging_error"


def test_invalid_case_sets_are_rejected_before_any_judge_call():
    judge = FakeJudge()
    assert judge_cases(judge, "c", "s", [], [("a", "b")]).status == "judging_error"
    assert judge_cases(judge, "c", "s", [("a", "b")] * 21, []).status == "judging_error"
    assert judge_cases(judge, "c", "s", [("a" * 65537, "b")], []).status == "judging_error"
    assert judge.inputs == []


def test_visible_stdout_is_truncated_to_4kib():
    outcome = judge_cases(FakeJudge(ok("x" * 5000)), "c", "s", [("a", "x" * 5000)], [])
    assert len(outcome.visible_results[0]["stdout"]) == 4096


def test_compile_messages_are_kept_once_without_server_paths_or_colours():
    noisy = b"/box/tmp/main.c:1:5: \x1b[31merror:\x1b[0m expected ';' // a/b\n"
    judge = FakeJudge(JudgeResult("compile_error", compile_output=noisy), JudgeResult("compile_error", compile_output=noisy))
    outcome = judge_cases(judge, "c", "x", [("1", "1"), ("2", "2")], [])
    assert outcome.visible_results[0]["compile_output"] == "main.c:1:5: error: expected ';' // a/b"
    assert "compile_output" not in outcome.visible_results[1]


def test_compile_messages_are_length_limited():
    judge = FakeJudge(JudgeResult("compile_error", compile_output=b"e" * 9000))
    assert len(judge_cases(judge, "c", "x", [("1", "1")], []).visible_results[0]["compile_output"]) == 4000


def test_compile_messages_hide_paths_with_spaces_but_keep_the_student_code():
    noisy = (
        b"/var/local/judge files/box 1/main.c:1:5: error: expected ';'\n"
        b"    1 | int m = n /a + b/ 2;\n"
    )
    judge = FakeJudge(JudgeResult("compile_error", compile_output=noisy))
    outcome = judge_cases(judge, "c", "x", [("1", "1")], [])
    assert outcome.visible_results[0]["compile_output"] == "main.c:1:5: error: expected ';'\n    1 | int m = n /a + b/ 2;"
