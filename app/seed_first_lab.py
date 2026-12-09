"""Load the first Thai-language lab into a local development database."""

from secrets import randbelow

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.session import get_engine
from app.models.catalog import Course, Problem, Topic, VisibleExample
from app.models.judging import HiddenTest
from app.models.tutor import ProblemHint


COURSE_TITLE = "โครงสร้างข้อมูลและอัลกอริทึม"
PROBLEM_TITLE = "หาค่าสูงสุดในอาร์เรย์"
VISIBLE_CASES = ([3, 8, 2, 11, 4], [-7, -2, -9])
HINTS = (
    "ถ้าตัวเลขทุกตัวเป็นลบ การเริ่มจากศูนย์จะให้คำตอบที่ถูกต้องหรือไม่?",
    "ลองใช้สมาชิกตัวแรกเป็นค่าสูงสุดที่พบ แล้วพิจารณาสมาชิกที่เหลือทีละตัว",
    "หลังอ่านสมาชิกแต่ละตัว ค่าที่เก็บไว้ควรเป็นค่าสูงสุดของส่วนที่อ่านแล้ว ลองตรวจแนวคิดนี้กับข้อมูลที่มีสมาชิกเพียงตัวเดียว",
)
C_STARTER = """#include <stdio.h>

int main(void) {
    int n;
    if (scanf("%d", &n) != 1) {
        return 0;
    }
    /* Read n integers and print the maximum. */
    return 0;
}
"""
CPP_STARTER = """#include <iostream>

int main() {
    int n;
    if (!(std::cin >> n)) {
        return 0;
    }
    // Read n integers and print the maximum.
    return 0;
}
"""


def seed_first_lab(db: Session) -> int | None:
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

    existing = db.scalars(
        select(Problem.id).where(Problem.course_id == course.id, Problem.title == PROBLEM_TITLE)
    ).one_or_none()
    if existing is not None:
        return None

    topic = db.scalars(
        select(Topic).where(Topic.course_id == course.id, Topic.name == "อาร์เรย์")
    ).one_or_none()
    if topic is None:
        topic = Topic(course_id=course.id, name="อาร์เรย์")
        db.add(topic)
        db.flush()

    problem = Problem(
        course_id=course.id,
        topic_id=topic.id,
        title=PROBLEM_TITLE,
        statement=(
            "บรรทัดแรกมีจำนวนเต็ม n บรรทัดที่สองมีจำนวนเต็ม n ตัวคั่นด้วยช่องว่าง "
            "ให้พิมพ์จำนวนเต็มที่มีค่ามากที่สุดหนึ่งค่า"
        ),
        constraints="1 ≤ n ≤ 1000 และจำนวนเต็มแต่ละตัวอยู่ระหว่าง −10⁹ ถึง 10⁹",
        difficulty="easy",
        starter_code_c=C_STARTER,
        starter_code_cpp=CPP_STARTER,
        published=True,
    )
    db.add(problem)
    db.flush()

    negative = -1 - randbelow(999_999_999)
    peak = 1 + randbelow(999_999_999)
    hidden_cases = ([negative], [negative, negative - 1], [0, negative, peak, peak])
    for model, cases in ((VisibleExample, VISIBLE_CASES), (HiddenTest, hidden_cases)):
        for position, values in enumerate(cases, start=1):
            db.add(model(
                problem_id=problem.id,
                position=position,
                input=f"{len(values)}\n{' '.join(map(str, values))}\n",
                expected_output=f"{max(values)}\n",
            ))
    db.add_all(ProblemHint(problem_id=problem.id, level=level, hint=hint) for level, hint in enumerate(HINTS, 1))
    return problem.id


def main() -> None:
    engine = get_engine()
    url = engine.url
    if url.host not in {"localhost", "127.0.0.1", "::1"} or url.query:
        raise SystemExit("Use a direct local PostgreSQL URL for this development import.")
    with Session(engine) as db, db.begin():
        problem_id = seed_first_lab(db)
    if problem_id is None:
        print("The first lab already exists. Existing content was preserved.")
    else:
        print(f"Imported the first development lab (problem {problem_id}).")


if __name__ == "__main__":
    main()
