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
    assert prepare('int main(){\nstd::cout<<"std::x"; std::cin>>a;\n}') == [(2, 'cout<<"std::x"; cin>>a;')]
    assert prepare("int main(){int a=1;cout<<a;}") == [(1, "int a=1;cout<<a;")]


@pytest.mark.parametrize("source", [
    "", "cout<<1;", "int main(){", "int main(){}", "int main(){return 0;}",
    "int f(){return 1;}\nint main(){\ncout<<f();\n}",
    "#define N 5\nint main(){\ncout<<N;\n}",
    "int total;\nint main(){\ncout<<total;\n}",
    "int main(){\ncout<<1;\n}\nint f(){return 1;}",
    "int main(){\n" + "cout<<1;\n" * 10 + "}",
    "int main(){\nint a=1;\n// note \\\na = 7;\ncout<<a;\n}",
    'int main(){\nint a=1;\ncout<<R"(")"<<a; // it"s private\n}',
    "int main(){\nint a=1'000; // it's private\ncout<<a;\n}",
    "int main(){\nint a=0xA'B; // it's private\ncout<<a;\n}",
    "int main(){\nint a=1;\n#if 0\na=2;\n#endif\ncout<<a;\n}",
    "int main(){\n#define N 5\ncout<<N;\n}", "int main(){\n%:define N 3\ncout<<N;\n}",
    "int main(){\rint a;\rcout<<a;\r}",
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


@pytest.mark.parametrize("lines, concept", [
    (["formula = a + b;"], "formula"), (["force = m + a;"], "formula"), (["iffy = a + b;"], "formula"),
    (["for(int i=1;i<=n;i++)", "s = i;"], "update"), (["for(int i=1;i<=n;i++)", "s += i;"], "update"),
    (["for(int i=1;i<=n;i++)", "if(i>2)", "s += i;"], "update"), (["do{", "s += n;"], "update"),
    (["for(int i=1;i<=n;i++)", "{ s += i;"], "update"), (["for(int i=1;i<=n;i++)", "s += i;", "s += n;"], "formula"),
    (["while(n>0);", "s += n;"], "formula"), (["for(int i=1;i<=n;i++)cin>>s;", "s += n;"], "formula"), (["if(n>0)", "s += n;"], "formula"),
])
def test_concept_follows_words_and_loops(lines, concept):
    assert build_steps(list(enumerate(lines, 1)), len(lines) - 1)[0] == CONCEPTS[concept][0]


def test_ordinary_text_is_not_mistaken_for_unclear_code():
    assert prepare('int main(){\nchar c=\'0\'; // it\'s fine\ncout<<"ERROR(\\n"<<c;\n}')


def test_very_long_names_stay_within_the_reply_limit():
    for step in build_steps([(1, "a" * 5800 + " = 1;")], 0):
        validate(step)


def test_line_without_code_is_refused():
    with pytest.raises(ValueError):
        build_steps([(1, "auto f=[](int x){"), (2, "return x;"), (3, "};")], 2)
