"""Database guarantees for concurrent practice writers (GRA-33)."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError


@pytest.fixture
def student(db, make_user, problem_id):
    make_user("learner")
    db.execute(text("""
        INSERT INTO practice_skills (course_id, slug, name, position)
        SELECT course_id, 'range', 'Range', 1 FROM problems WHERE id=:pid
    """), {"pid": problem_id})
    return dict(uid=db.scalar(text("SELECT id FROM users")),
                skill=db.scalar(text("SELECT id FROM practice_skills")), pid=problem_id)


def rejected(db, sql, values):
    with pytest.raises(IntegrityError), db.begin_nested():
        db.execute(text(sql), values)


def test_consent_history(db, student):
    grant = """
        INSERT INTO practice_consents
            (user_id, consent_type, version, accepted_at, acceptance_request_id)
        VALUES (:uid, 'research', '1', now(), gen_random_uuid())
    """
    db.execute(text(grant), student)
    rejected(db, grant, student)
    db.execute(text("""
        UPDATE practice_consents SET withdrawn_at=now(), withdrawal_request_id=gen_random_uuid()
    """))
    db.execute(text(grant), student)
    assert db.scalar(text("SELECT count(*) FROM practice_consents")) == 2


def test_general_lesson_order(db, student):
    lesson = """
        INSERT INTO practice_lessons
            (skill_id, position, objective, title, body, exercise_prompt, exercise_answer, explanation)
        VALUES (:skill, :pos, 'goal', 'title', 'example', 'question', 'answer', 'why')
    """
    db.execute(text(lesson), dict(student, pos=1))
    rejected(db, lesson, dict(student, pos=1))
    db.execute(text(lesson), dict(student, pos=2))


def test_void_chain_and_unseen_problems(db, student):
    create = """
        INSERT INTO practice_assessments (id, user_id, skill_id, kind, state, due_at, replaces_id)
        VALUES (gen_random_uuid(), :uid, :skill, 'review', 'scheduled', now(), :previous)
        RETURNING id
    """
    disclose = """
        INSERT INTO practice_assessment_problems (assessment_id, problem_id, user_id, first_seen_at)
        VALUES (:aid, :pid, :uid, now())
    """
    original = db.scalar(text(create), dict(student, previous=None))
    rejected(db, create, dict(student, previous=None))
    db.execute(text(disclose), dict(student, aid=original))
    void = "UPDATE practice_assessments SET state='void' WHERE id=:aid"
    rejected(db, void, dict(aid=original))
    db.execute(text("""
        UPDATE practice_assessments SET state='void', void_reason='infrastructure' WHERE id=:aid
    """), dict(aid=original))
    replacement = db.scalar(text(create), dict(student, previous=original))
    rejected(db, disclose, dict(student, aid=replacement))
    db.execute(text("UPDATE practice_assessments SET state='failed' WHERE id=:aid"), dict(aid=replacement))
    rejected(db, create, dict(student, previous=original))
