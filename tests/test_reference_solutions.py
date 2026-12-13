"""Each launch problem has a C++ reference solution that passes its own seeded cases."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from app.seed_first_lab import array_problems
from app.services.judging import normalize_output

SOLUTIONS = Path(__file__).parent.parent / "solutions" / "arrays"
NAMES = ("array_maximum", "first_occurrence", "reverse_array", "check_nondecreasing", "range_sum_queries")
COMPILER = shutil.which("g++")


@pytest.mark.skipif(COMPILER is None, reason="g++ is not installed")
@pytest.mark.parametrize("number", range(len(NAMES)), ids=NAMES)
def test_reference_solution_passes_every_case(number, tmp_path):
    problem = array_problems()[number]
    source = SOLUTIONS / f"{number + 1}_{NAMES[number]}.cpp"
    program = tmp_path / "solution.exe"
    static = ["-static"] if os.name == "nt" else []  # MinGW runtime DLLs may not be on PATH.
    subprocess.run([COMPILER, "-std=c++17", "-Wall", *static, str(source), "-o", str(program)], check=True)

    for stdin, expected in (*problem.visible, *problem.hidden):
        result = subprocess.run([str(program)], input=stdin.encode(), capture_output=True, timeout=5, check=True)
        assert normalize_output(result.stdout) == normalize_output(expected.encode()), stdin


def test_there_is_one_name_per_seeded_problem():
    assert len(NAMES) == len(array_problems())
