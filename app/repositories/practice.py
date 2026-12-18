import json
import re

from sqlalchemy import text

from app.repositories.platform_catalog import PUBLISHED_PROBLEM_IDS


LAB_SKILLS = """
    FROM practice_skills AS skill
    JOIN practice_skill_problems AS lab ON lab.skill_id = skill.id AND lab.role = 'lab'
    JOIN problems AS problem ON problem.id = lab.problem_id AND problem.course_id = skill.course_id
    WHERE lab.problem_id IN (
""" + PUBLISHED_PROBLEM_IDS.element.text + ")"


def list_skills(db, course_id):
    query = text("""
        SELECT skill.id, skill.slug, skill.name, skill.position, lab.problem_id AS lab_problem_id
    """ + LAB_SKILLS + " AND skill.course_id = :course_id ORDER BY skill.position")
    return db.execute(query, {"course_id": course_id}).mappings().all()


def is_public_skill(db, skill_id):
    query = text("SELECT 1 " + LAB_SKILLS + " AND skill.id = :skill_id")
    return db.scalar(query, {"skill_id": skill_id}) is not None


def check_items(db, skill_id):
    return db.execute(text("""
        SELECT id, kind, prompt, code FROM practice_check_items
        WHERE skill_id = :skill_id ORDER BY position
    """), {"skill_id": skill_id}).mappings().all()


def lessons(db, skill_id, mistake):
    return db.execute(text("""
        SELECT lesson.id, lesson.position, lesson.title, lesson.objective, lesson.body,
               jsonb_build_object('prompt', lesson.exercise_prompt) AS exercise
        FROM practice_lessons AS lesson
        LEFT JOIN practice_mistake_types AS mistake ON mistake.id = lesson.mistake_type_id
        WHERE lesson.skill_id = :skill_id AND mistake.code IS NOT DISTINCT FROM :mistake
        ORDER BY lesson.position
    """), {"skill_id": skill_id, "mistake": mistake}).mappings().all()


def activity_request(db, user_id, key):
    # Serialize writes for this student so concurrent keys cannot beat the rate or first-answer rules.
    db.execute(text("SELECT 1 FROM users WHERE id = :user_id FOR NO KEY UPDATE"), {"user_id": user_id})
    return db.execute(text("""
        SELECT body_digest, result FROM practice_activity_requests
        WHERE user_id = :user_id AND request_id = :key
    """), {"user_id": user_id, "key": key}).mappings().one_or_none()


def recent_count(db, user_id, activity):
    return db.scalar(text("""
        SELECT count(*) FROM practice_activity_requests
        WHERE user_id = :user_id AND activity = :activity
          AND created_at > statement_timestamp() - interval '1 minute'
    """), {"user_id": user_id, "activity": activity})


def save_request(db, user_id, key, activity, digest, result):
    db.execute(text("""
        INSERT INTO practice_activity_requests (user_id, request_id, activity, body_digest, result)
        VALUES (:user_id, :key, :activity, :digest, CAST(:result AS jsonb))
    """), {
        "user_id": user_id, "key": key, "activity": activity,
        "digest": digest, "result": json.dumps(result, ensure_ascii=False),
    })


def normalize_answer(value: str) -> str:
    return re.sub(r" +", " ", value.strip())


def answer_check(db, skill_id, user_id, key, item_id, answer):
    item = db.execute(text("""
        SELECT answer, explanation FROM practice_check_items
        WHERE id = :item_id AND skill_id = :skill_id
    """), {"item_id": item_id, "skill_id": skill_id}).mappings().one_or_none()
    if item is None:
        return None

    params = {"item_id": item_id, "user_id": user_id}
    correct = db.scalar(text("""
        SELECT correct FROM practice_check_answers
        WHERE user_id = :user_id AND item_id = :item_id ORDER BY id LIMIT 1
    """), params)
    if correct is None:
        answer = normalize_answer(answer)
        correct = answer == normalize_answer(item["answer"])
        db.execute(text("""
            INSERT INTO practice_check_answers (user_id, item_id, request_id, answer, correct)
            VALUES (:user_id, :item_id, :key, :answer, :correct)
        """), {**params, "key": key, "answer": answer, "correct": correct})

    grades = db.scalars(text("""
        SELECT first_answer.correct FROM practice_check_items AS item
        LEFT JOIN LATERAL (
            SELECT correct FROM practice_check_answers
            WHERE user_id = :user_id AND item_id = item.id ORDER BY id LIMIT 1
        ) AS first_answer ON true
        WHERE item.skill_id = :skill_id
    """), {"user_id": user_id, "skill_id": skill_id}).all()
    recommendation = None if None in grades else ("lab" if all(grades) else "lesson")
    return {"correct": correct, "explanation": item["explanation"], "recommend": recommendation}


def complete_lesson(db, skill_id, user_id, key, lesson_id, answer):
    lesson = db.execute(text("""
        SELECT exercise_answer, explanation FROM practice_lessons
        WHERE id = :lesson_id AND skill_id = :skill_id
    """), {"lesson_id": lesson_id, "skill_id": skill_id}).mappings().one_or_none()
    if lesson is None:
        return None
    correct = normalize_answer(answer) == normalize_answer(lesson["exercise_answer"])
    db.execute(text("""
        INSERT INTO practice_lesson_completions (user_id, lesson_id, request_id, exercise_correct)
        VALUES (:user_id, :lesson_id, :key, :correct)
    """), {"user_id": user_id, "lesson_id": lesson_id, "key": key, "correct": correct})
    return {"correct": correct, "explanation": lesson["explanation"]}
