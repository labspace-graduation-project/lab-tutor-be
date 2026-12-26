"""Rehearse GRA-48 removal with synthetic accounts, comparing every row in the database."""
import json
import sys
from collections import Counter

import pytest
from sqlalchemy import text

from scripts import remove_participant
from scripts.remove_participant import HANDLED, Refused, linked_tables, remove

# One row or more per account in every table that can hold participant data.
SEED = """
INSERT INTO judging_attempts (id, user_id, problem_id, kind, language, source_code, status, deadline_at)
    VALUES (:attempt, :uid, :pid, 'submission', 'cpp', :mark, 'queued', now() + interval '1 hour');
INSERT INTO hint_requests (user_id, problem_id, level) VALUES (:uid, :pid, 1);
INSERT INTO tutoring_sessions (id, user_id, subject_id) VALUES (:chat, :uid, (SELECT min(id) FROM subjects));
INSERT INTO tutoring_messages (session_id, request_id, role, kind, content)
    VALUES (:chat, :key, 'student', 'concept', :mark);
INSERT INTO practice_chat_modes VALUES (:chat, :key, 'code');
INSERT INTO code_hint_usage (user_id, unit_id, quota_slot, tutor_message_id)
    SELECT :uid, :unit, 1, id FROM tutoring_messages WHERE session_id = :chat;
INSERT INTO practice_attempts (id, user_id, unit_id, revision_no, client_request_id, mode, submission_payload, deadline_at)
    VALUES (:attempt, :uid, :unit, 1, :key, 'submission', jsonb_build_object('source', CAST(:mark AS text)), now());
INSERT INTO attempt_check_results (attempt_id, checker_id, unit_id, revision_no, mode)
    SELECT :attempt, id, :unit, 1, 'submission' FROM activity_checkers WHERE unit_id = :unit LIMIT 1;
INSERT INTO learner_unit_progress (user_id, unit_id, completed_at, completion_attempt_id)
    VALUES (:uid, :unit, now(), :attempt);
INSERT INTO learner_skill_progress (user_id, skill_id, mastery_score, skill_level_id, policy_version)
    VALUES (:uid, :topic_skill, 1, (SELECT min(id) FROM skill_levels), '1');
INSERT INTO learner_point_awards (user_id, milestone_key, points) VALUES (:uid, 'first', 1);
INSERT INTO learner_badges (user_id, badge_id, awarded_rule_version, evidence) VALUES (:uid, :badge, 1, '{}');
INSERT INTO practice_check_answers (user_id, item_id, request_id, answer, correct) VALUES (:uid, :item, :key, :mark, true);
INSERT INTO practice_lesson_completions (user_id, lesson_id, request_id, exercise_correct)
    VALUES (:uid, :lesson, :key, true);
INSERT INTO practice_activity_requests (user_id, request_id, activity, body_digest, result)
    VALUES (:uid, :key, 'check', repeat('a', 64), '{}');
INSERT INTO practice_mistake_detections (attempt_id, mistake_type_id, user_id, state)
    VALUES (:attempt, :mistake, :uid, 'detected');
INSERT INTO practice_assessments (id, user_id, skill_id, kind, state, due_at, qualifying_attempt_id)
    VALUES (:chat, :uid, :skill, 'review', 'scheduled', now(), :attempt);
INSERT INTO practice_assessment_problems (assessment_id, problem_id, user_id) VALUES (:chat, :pid, :uid);
INSERT INTO practice_assessment_attempts VALUES (:attempt, :chat);
INSERT INTO practice_guided_practice (user_id, skill_id, problem_id, accepted_attempt_id)
    VALUES (:uid, :skill, :pid, :attempt);
INSERT INTO practice_skill_status (user_id, skill_id, status) VALUES (:uid, :skill, 'practising');
INSERT INTO practice_skill_events (user_id, skill_id, to_status, evidence_kind, evidence_attempt_id)
    VALUES (:uid, :skill, 'practising', 'submission', :attempt);
INSERT INTO practice_consents (user_id, consent_type, version, accepted_at, acceptance_request_id)
    VALUES (:uid, 'research', '1', now(), :key);
INSERT INTO email_auth_tokens (token_hash, user_id, email, purpose, expires_at)
    VALUES (md5(:mark || 'reset'), :uid, :mark || '@example.com', 'reset_password', now()),
           (md5(:mark || 'sign-up'), NULL, upper(:mark) || '@example.com', 'verify_email', now());
INSERT INTO audit_events (actor_kind, actor_user_id, entity_type, action, changed_fields)
    VALUES ('user', :uid, 'tutor_model_call', 'create', '[]')
"""
STUDY = """
INSERT INTO practice_study_sessions (user_id, phase, task_id, adult_verified_at)
    VALUES (:uid, 'initial', gen_random_uuid(), now());
INSERT INTO practice_consent_receipts (user_id, request_id, action, consent_id)
    SELECT :uid, :key, 'accept', id FROM practice_consents WHERE user_id = :uid
"""
CHILDREN = {"tutoring_messages", "practice_chat_modes", "attempt_check_results", "practice_assessment_attempts"}


def snapshot(db):
    names = db.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")).all()
    return {name: Counter(db.scalars(text(f'SELECT to_jsonb(t)::text FROM "{name}" t'))) for name in names}


@pytest.fixture
def people(db, make_user, problem_id):
    from uuid import uuid4

    def one(sql, **values):
        return db.scalar(text(sql), values)

    shared = {"pid": problem_id, "unit": problem_id}
    shared["badge"] = one("""INSERT INTO badges (slug, title, description, rule_kind, rule_version, criteria)
        VALUES ('gra48', 'b', 'b', 'manual', 1, '{}') RETURNING id""")
    shared["topic_skill"] = one("""INSERT INTO skills (subject_id, slug, name)
        SELECT min(id), 'gra48', 's' FROM subjects RETURNING id""")
    shared["skill"] = one("""INSERT INTO practice_skills (course_id, slug, name, position)
        SELECT course_id, 'range-sum', 'Range Sum', 1 FROM problems WHERE id = :pid RETURNING id""", pid=problem_id)
    shared["item"] = one("""INSERT INTO practice_check_items (skill_id, position, kind, prompt, answer, explanation)
        VALUES (:s, 1, 'trace', 'p', 'a', 'e') RETURNING id""", s=shared["skill"])
    shared["mistake"] = one("""INSERT INTO practice_mistake_types (skill_id, code, label, priority)
        VALUES (:s, 'c', 'l', 1) RETURNING id""", s=shared["skill"])
    shared["lesson"] = one("""INSERT INTO practice_lessons
        (skill_id, position, title, objective, body, exercise_prompt, exercise_answer, explanation)
        VALUES (:s, 1, 't', 'o', 'b', 'p', 'a', 'e') RETURNING id""", s=shared["skill"])
    script = SEED + (";" + STUDY if "practice_study_sessions" in linked_tables(db) else "")
    ids = {}
    for name in ("participant", "control"):
        make_user(name)
        ids[name] = one("SELECT id FROM users WHERE display_name = :name", name=name)
        values = {**shared, "uid": ids[name], "mark": name, "attempt": uuid4(), "chat": uuid4(), "key": uuid4()}
        for statement in script.split(";"):
            assert db.execute(text(statement), values).rowcount, statement
    db.commit()
    yield ids
    db.rollback()
    db.execute(text("DELETE FROM learner_badges"))
    db.execute(text("DELETE FROM badges WHERE slug = 'gra48'"))
    db.commit()


@pytest.mark.parametrize("consents", ["delete", "retain"])
def test_only_the_participant_changes(db, people, consents):
    uid = people["participant"]
    before = snapshot(db)
    kept_tables = {name for name in before if name.startswith("practice_consent")}
    counts = remove(db, uid, consents)
    db.commit()
    after = snapshot(db)

    changed = set()
    for name in before:
        gone, new = before[name] - after[name], after[name] - before[name]
        if gone or new:
            changed.add(name)
        rows = [json.loads(row) for row in gone]
        # Child rows have no account column, so the seed gave each account exactly one.
        assert len(rows) == 1 if name in CHILDREN else True, name
        assert not any("control" in row.lower() for row in gone), name
        for row in rows:
            owner = row["id"] if name == "users" else row.get("user_id", row.get("actor_user_id"))
            assert owner == uid or name in CHILDREN or (name == "email_auth_tokens" and owner is None), name
        assert not new or name == "audit_events" or (name == "users" and consents == "retain"), name
    assert "participant" not in str(after).lower()
    assert sum(after["audit_events"].values()) == 2
    expected = linked_tables(db) | CHILDREN | {"users"}
    assert changed == (expected if consents == "delete" else expected - kept_tables)
    assert all(counts.values())

    left = db.execute(text("SELECT * FROM users WHERE id = :uid"), {"uid": uid}).mappings().one_or_none()
    if consents == "delete":
        assert left is None
    else:
        assert left["google_subject"].startswith("removed:") and not left["active"]
        assert not any(left[key] for key in ("email", "display_name", "username", "password_hash", "email_verified_at"))


def test_every_account_table_has_a_decision(db, people):
    assert linked_tables(db) <= HANDLED
    db.execute(text("CREATE TABLE gra48_new (user_id integer REFERENCES users(id))"))
    with pytest.raises(Refused, match="gra48_new"):
        remove(db, people["participant"], "delete")
    db.rollback()


def test_command_previews_before_it_applies(db, people, monkeypatch, capsys):
    before = snapshot(db)
    db.rollback()
    command = ["remove_participant", str(people["participant"]), "--consents", "delete"]
    monkeypatch.setattr(sys, "argv", command)
    remove_participant.main()
    preview = json.loads(capsys.readouterr().out)
    assert not preview["applied"] and snapshot(db) == before
    db.rollback()
    monkeypatch.setattr(sys, "argv", [*command, "--apply"])
    remove_participant.main()
    result = capsys.readouterr().out
    assert json.loads(result) == {"applied": True, "rows": preview["rows"]}
    assert "@" not in result and "participant" not in result
    with pytest.raises(SystemExit):
        remove_participant.main()
