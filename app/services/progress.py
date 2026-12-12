from app.repositories.progress import ProblemActivity


DIFFICULTY_ORDER = {"easy": 0, "medium": 1, "hard": 2}
DIFFICULTY_LABELS = {"easy": "ง่าย", "medium": "ปานกลาง", "hard": "ยาก"}


def recommend(problems: list[ProblemActivity]) -> list[tuple[ProblemActivity, str]]:
    unsolved = [problem for problem in problems if problem.last_accepted is None]
    latest_failure = max(
        (problem for problem in unsolved if problem.last_failed is not None),
        key=lambda problem: problem.last_failed,
        default=None,
    )
    latest_success = max(
        (problem for problem in problems if problem.last_accepted is not None),
        key=lambda problem: problem.last_accepted,
        default=None,
    )
    ordered = sorted(unsolved, key=lambda problem: DIFFICULTY_ORDER[problem.difficulty])

    if latest_failure is not None:
        rank = DIFFICULTY_ORDER[latest_failure.difficulty]
        review = [
            (problem, f"ฝึกหัวข้อ{problem.topic}ด้วยโจทย์ระดับเดียวกันหรือง่ายกว่า หลังจากส่งคำตอบไม่ผ่าน")
            for problem in ordered
            if problem.topic_id == latest_failure.topic_id and problem.problem_id != latest_failure.problem_id
            and DIFFICULTY_ORDER[problem.difficulty] <= rank
        ]
        first_choices = review + [(latest_failure, f"กลับไปลองข้อ {latest_failure.title} อีกครั้ง หลังจากส่งครั้งล่าสุดยังไม่ผ่าน")]
    elif latest_success is not None:
        next_rank = min(DIFFICULTY_ORDER[latest_success.difficulty] + 1, 2)
        related = [problem for problem in ordered if problem.topic_id == latest_success.topic_id]
        related.sort(key=lambda problem: abs(DIFFICULTY_ORDER[problem.difficulty] - next_rank))
        first_choices = [(problem, f"ต่อยอดจากข้อที่ทำผ่านล่าสุดในหัวข้อ{problem.topic}") for problem in related]
    else:
        first_choices = []

    chosen = {problem.problem_id for problem, _ in first_choices}
    remaining = [
        (problem, f"ลองโจทย์ระดับ{DIFFICULTY_LABELS[problem.difficulty]}ที่ยังทำไม่ผ่านในหัวข้อ{problem.topic}")
        for problem in ordered if problem.problem_id not in chosen
    ]
    return (first_choices + remaining)[:3]
