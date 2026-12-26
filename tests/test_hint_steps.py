import pytest

from app.integrations.code_help import validate
from app.integrations.hint_steps import CONCEPTS, build_steps, prepare

SOURCE = """#include <iostream>
using namespace std;

int main() {
    int n, total = 0; // the answer is n
    std::cin >> n;
    for (int i = 0; i < n; i++)
    {
        total += i;
    }
    cout << "}" << total;
    return 0;
}
"""


def test_prepare_keeps_editor_line_numbers():
    assert prepare(SOURCE) == [
        (5, "int n, total = 0;"), (6, "cin >> n;"), (7, "for (int i = 0; i < n; i++){"),
        (9, "total += i;"), (10, "}"), (11, 'cout << "}" << total;'),
    ]
    assert prepare(SOURCE.replace("\n", "\r\n")) == prepare(SOURCE)
    assert prepare("int main()\n{\nint a;cin>>a;\ncout<<a;}") == [(3, "int a;cin>>a;"), (4, "cout<<a;")]
    assert prepare("int main(){int a=1;cout<<a;}") == [(1, "int a=1;cout<<a;")]


@pytest.mark.parametrize("source", [
    "", "cout<<1;", "int main(){", "int main(){}", "int main(){return 0;}",
    "int f(){return 1;}\nint main(){\ncout<<f();\n}",
    "#define N 5\nint main(){\ncout<<N;\n}",
    "int total;\nint main(){\ncout<<total;\n}",
    "int main(){\ncout<<1;\n}\nint f(){return 1;}",
    "int main(){\n" + "cout<<1;\n" * 10 + "}",
])
def test_prepare_refuses_programs_that_were_not_measured(source):
    assert prepare(source) is None


def test_steps_point_to_the_editor_line_and_pass_the_reply_check():
    lines = prepare(SOURCE)
    concepts = ["formula", "formula", "loop", "update", None, "output"]
    for index, concept in enumerate(concepts):
        if concept is None:
            with pytest.raises(ValueError):
                build_steps(lines, index)
            continue
        steps = build_steps(lines, index)
        assert len(steps) == 3 and steps[0] == CONCEPTS[concept][0]
        assert f"บรรทัด {lines[index][0]} " in steps[1] and "บรรทัด" not in steps[0]
        for step in steps:
            validate(step)
    assert "ตัวแปร total" in build_steps(lines, 3)[2]


@pytest.mark.parametrize("index", [-1, 6])
def test_steps_refuse_a_line_outside_the_program(index):
    with pytest.raises(ValueError):
        build_steps(prepare(SOURCE), index)


@pytest.mark.parametrize("line", [
    "answer = answer + x;", "int set=0;", "} else {", "else total--;", "if(a[i]>2)total+=a[i];",
    "for(int i=0;i<3;i++)cin>>a[i];", "while(n>0){", "bool ok=a<b;", "x=a%b;", "s.push_back(3);", 'cout<<"; = {";',
])
def test_every_kind_of_line_gives_three_allowed_texts(line):
    for step in build_steps([(1, "for(;;){"), (2, line)], 1):
        validate(step)
    assert "answer" not in build_steps([(1, line)], 0)[2]


def test_line_without_code_is_refused():
    with pytest.raises(ValueError):
        build_steps([(1, "auto f=[](int x){"), (2, "return x;"), (3, "};")], 2)
