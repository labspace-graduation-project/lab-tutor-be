"""Load the first Thai-language Arrays unit into a local development database."""

from dataclasses import dataclass
from secrets import randbelow

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.session import get_engine
from app.models.catalog import Course, Problem, Topic, VisibleExample
from app.models.judging import HiddenTest
from app.models.tutor import ProblemHint


COURSE_TITLE = "โครงสร้างข้อมูลและอัลกอริทึม"
ARRAY_INPUT = "บรรทัดแรกมีจำนวนเต็ม n บรรทัดที่สองมีจำนวนเต็ม n ตัวคั่นด้วยช่องว่าง"
ARRAY_LIMITS = "1 ≤ n ≤ 1000 และจำนวนเต็มแต่ละตัวอยู่ระหว่าง −10⁹ ถึง 10⁹"
STARTER_TASK = "Read the remaining input and print the answer."
C_STARTER = """#include <stdio.h>

int main(void) {
    int n;
    if (scanf("%d", &n) != 1) {
        return 0;
    }
    /* Read the remaining input and print the answer. */
    return 0;
}
"""
CPP_STARTER = """#include <iostream>

int main() {
    int n;
    if (!(std::cin >> n)) {
        return 0;
    }
    // Read the remaining input and print the answer.
    return 0;
}
"""


Case = tuple[str, str]


@dataclass(frozen=True)
class ArrayProblem:
    title: str
    instructions: str
    visible: tuple[Case, ...]
    hidden: tuple[Case, ...]
    hints: tuple[str, str, str]
    difficulty: str = "easy"
    extra_limits: str = ""
    starter_task: str = STARTER_TASK


def case(values: tuple[int, ...], answer: int | str, extra_input: str = "") -> Case:
    return f"{len(values)}\n{' '.join(map(str, values))}\n{extra_input}", f"{answer}\n"


def array_problems() -> tuple[ArrayProblem, ...]:
    negative = -1 - randbelow(999_999_999)
    peak = 1 + randbelow(999_999_999)
    large = 900_000_000 + randbelow(100_000_001)
    # One case per lab at the n = 1000 limit, so a too-small fixed array fails.
    full = tuple(range(-500, 500))
    return (
        ArrayProblem(
            title="หาค่าสูงสุดในอาร์เรย์",
            instructions="ให้พิมพ์จำนวนเต็มที่มีค่ามากที่สุดหนึ่งค่า",
            visible=(case((3, 8, 2, 11, 4), 11), case((-7, -2, -9), -2)),
            hidden=(
                case((negative,), negative),
                case((negative, negative - 1), negative),
                case((0, negative, peak, peak), peak),
                case(full, full[-1]),
            ),
            hints=(
                "ถ้าตัวเลขทุกตัวเป็นลบ การเริ่มจากศูนย์จะให้คำตอบที่ถูกต้องหรือไม่?",
                "ลองใช้สมาชิกตัวแรกเป็นค่าสูงสุดที่พบ แล้วพิจารณาสมาชิกที่เหลือทีละตัว",
                "หลังอ่านสมาชิกแต่ละตัว ค่าที่เก็บไว้ควรเป็นค่าสูงสุดของส่วนที่อ่านแล้ว ลองตรวจแนวคิดนี้กับข้อมูลที่มีสมาชิกเพียงตัวเดียว",
            ),
            starter_task="Read n integers and print the maximum.",
        ),
        ArrayProblem(
            title="ค้นหาตำแหน่งแรกของค่า",
            instructions=(
                "บรรทัดที่สามมีจำนวนเต็มเป้าหมาย x ให้พิมพ์ดัชนีแรกที่พบ x โดยเริ่มนับจาก 0 "
                "ถ้าไม่พบให้พิมพ์ -1"
            ),
            extra_limits=" และ −10⁹ ≤ x ≤ 10⁹",
            visible=(case((4, 7, 7, 2), 1, "7\n"), case((-3, 0, 8), -1, "4\n")),
            hidden=(
                case((negative,), 0, f"{negative}\n"),
                case((peak, negative, peak), 0, f"{peak}\n"),
                case((0, negative, 0, peak), 3, f"{peak}\n"),
                case(full, 999, f"{full[-1]}\n"),
            ),
            hints=(
                "ถ้าค่าเป้าหมายปรากฏหลายครั้ง โจทย์ต้องการดัชนีใด?",
                "เริ่มตรวจสมาชิกจากดัชนี 0 แล้วพิจารณาว่าเมื่อใดจึงหยุดค้นหาได้",
                "ลองไล่ตัวอย่างที่เจอเป้าหมายตรงสมาชิกแรกและตัวอย่างที่ไม่พบเลย",
            ),
        ),
        ArrayProblem(
            title="กลับลำดับอาร์เรย์",
            instructions="ให้พิมพ์สมาชิกจากตัวสุดท้ายไปตัวแรกในหนึ่งบรรทัด คั่นแต่ละค่าด้วยช่องว่างหนึ่งช่อง",
            visible=(case((1, 2, 3, 4), "4 3 2 1"), case((-2, 5, -2), "-2 5 -2")),
            hidden=(
                case((peak,), peak),
                case((negative, 0), f"0 {negative}"),
                case((negative, peak, peak, 0, 0), f"0 0 {peak} {peak} {negative}"),
                case(full, " ".join(map(str, reversed(full)))),
            ),
            hints=(
                "ถ้าดัชนีแรกคือ 0 ดัชนีของสมาชิกสุดท้ายคือเท่าไร?",
                "ลองเก็บสมาชิกที่อ่านไว้ แล้ววางแผนเดินผ่านอาร์เรย์ในทิศทางตรงข้าม",
                "ตรวจตำแหน่งที่ต้องพิมพ์ช่องว่าง โดยลองกับอาร์เรย์ที่มีสมาชิกเพียงตัวเดียว",
            ),
        ),
        ArrayProblem(
            title="ตรวจสอบว่าอาร์เรย์เรียงลำดับหรือไม่",
            instructions=(
                "ให้พิมพ์ YES หากทุกค่ามากกว่าหรือเท่ากับค่าก่อนหน้า ถ้ามีค่าที่น้อยกว่าค่าก่อนหน้าให้พิมพ์ NO "
                "อาร์เรย์ที่มีสมาชิกเพียงตัวเดียวให้พิมพ์ YES"
            ),
            visible=(case((-3, -3, 0, 5), "YES"), case((1, 4, 2), "NO")),
            hidden=(
                case((negative,), "YES"),
                case((peak, peak, peak), "YES"),
                case((negative, 0, peak, negative), "NO"),
                case((*full[:-1], full[0]), "NO"),
            ),
            hints=(
                "เมื่อสมาชิกสองตัวติดกันมีค่าเท่ากัน อาร์เรย์ยังผ่านเงื่อนไขหรือไม่?",
                "ตรวจทีละคู่ที่อยู่ติดกัน แล้วคิดว่าคู่แบบใดบอกได้ทันทีว่าอาร์เรย์ไม่เรียง",
                "ลองไล่ตัวอย่างที่คู่สุดท้ายผิดลำดับ และตัวอย่างที่มีสมาชิกเพียงตัวเดียว",
            ),
        ),
        ArrayProblem(
            title="หาผลรวมในช่วงของอาร์เรย์",
            instructions=(
                "บรรทัดที่สามมีจำนวนคำถาม q จากนั้นมี q บรรทัด แต่ละบรรทัดมีดัชนี l และ r โดยเริ่มนับจาก 0 "
                "ให้พิมพ์ผลรวมตั้งแต่ดัชนี l ถึง r รวมปลายทั้งสองข้าง โดยพิมพ์หนึ่งคำตอบต่อบรรทัด "
                "ใช้จำนวนเต็ม 64 บิตสำหรับผลรวม"
            ),
            extra_limits=" และ 1 ≤ q ≤ 1000, 0 ≤ l ≤ r < n",
            difficulty="medium",
            visible=(
                case((3, -2, 4, 1, 6), "5\n9\n6", "3\n0 2\n1 4\n4 4\n"),
                case((1_000_000_000,) * 3, 3_000_000_000, "1\n0 2\n"),
            ),
            hidden=(
                case((negative,), negative, "1\n0 0\n"),
                case((negative, peak, 0, negative), f"{peak + 2 * negative}\n{peak}\n{negative}", "3\n0 3\n1 2\n3 3\n"),
                case((-large,) * 3, f"{-3 * large}\n{-2 * large}", "2\n0 2\n1 2\n"),
                case((large,) * 1000, "\n".join([str(1000 * large)] * 1000), "1000\n" + "0 999\n" * 1000),
            ),
            hints=(
                "ถ้าต้องตอบหลายช่วง ผลรวมย่อยส่วนใดถูกคำนวณซ้ำ?",
                "ลองเก็บผลรวมสะสมตั้งแต่ต้นอาร์เรย์ โดยให้ผลรวมของส่วนที่ยังไม่มีสมาชิกเป็นศูนย์",
                "เปรียบเทียบผลรวมสะสมก่อนจุดเริ่มต้นกับผลรวมสะสมเมื่อรวมจุดสิ้นสุดแล้ว ลองตรวจช่วงที่เริ่มจากดัชนี 0",
            ),
        ),
    )


def seed_first_lab(db: Session) -> int:
    # Serialize repeat imports before looking up the course and problem.
    db.execute(text("SELECT pg_advisory_xact_lock(429541303)"))
    course = db.scalars(select(Course).where(Course.title == COURSE_TITLE)).one_or_none()
    if course is None:
        course = Course(
            title=COURSE_TITLE,
            description="ฝึกแก้โจทย์โครงสร้างข้อมูลและอัลกอริทึมด้วยภาษา C และ C++",
            published=True,
        )
        db.add(course)
        db.flush()
    elif not course.published:
        raise ValueError("The matching course is a draft. Review it before importing into it.")

    topic = db.scalars(
        select(Topic).where(Topic.course_id == course.id, Topic.name == "อาร์เรย์")
    ).one_or_none()
    if topic is None:
        topic = Topic(course_id=course.id, name="อาร์เรย์")
        db.add(topic)
        db.flush()

    imported = 0
    for position, spec in enumerate(array_problems()):
        existing = db.scalars(
            select(Problem.id).where(Problem.course_id == course.id, Problem.title == spec.title)
        ).one_or_none()
        if existing is not None:
            # Add cases a newer seed introduced. Cases already there are never changed.
            have = set(db.scalars(select(HiddenTest.position).where(HiddenTest.problem_id == existing)))
            db.add_all(
                HiddenTest(problem_id=existing, position=position_, input=stdin, expected_output=expected_output)
                for position_, (stdin, expected_output) in enumerate(spec.hidden, start=1)
                if position_ not in have
            )
            continue

        problem = Problem(
            course_id=course.id,
            topic_id=topic.id,
            title=spec.title,
            statement=f"{ARRAY_INPUT} {spec.instructions}",
            constraints=f"{ARRAY_LIMITS}{spec.extra_limits}",
            difficulty=spec.difficulty,
            starter_code_c=C_STARTER.replace(STARTER_TASK, spec.starter_task),
            starter_code_cpp=CPP_STARTER.replace(STARTER_TASK, spec.starter_task),
            position=position,
            published=True,
        )
        db.add(problem)
        db.flush()
        for model, cases in ((VisibleExample, spec.visible), (HiddenTest, spec.hidden)):
            for case_position, (stdin, expected_output) in enumerate(cases, start=1):
                db.add(model(
                    problem_id=problem.id,
                    position=case_position,
                    input=stdin,
                    expected_output=expected_output,
                ))
        db.add_all(
            ProblemHint(problem_id=problem.id, level=level, hint=hint)
            for level, hint in enumerate(spec.hints, start=1)
        )
        imported += 1
    db.flush()
    db.execute(text("SELECT platform_import_missing_dsa_catalog()"))
    return imported


def main() -> None:
    engine = get_engine()
    url = engine.url
    if url.host not in {"localhost", "127.0.0.1", "::1"} or url.query:
        raise SystemExit("Use a direct local PostgreSQL URL for this development import.")
    with Session(engine) as db, db.begin():
        imported = seed_first_lab(db)
    print(f"Imported {imported} Arrays problems. Existing content was preserved.")


if __name__ == "__main__":
    main()
