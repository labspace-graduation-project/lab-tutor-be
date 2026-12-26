"""Rehearse GRA-48 removal with synthetic accounts, comparing every row in the database."""
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from secrets import token_urlsafe
from threading import Event
from time import sleep

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api import password_auth
from app.db.session import get_engine
from app.repositories import auth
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
STUDY_ACTIVITY = """
INSERT INTO practice_study_attempts (attempt_id, user_id, phase, consent_versions, request_id, request_digest)
    VALUES (:attempt, :uid, 'initial', '{"terms":"1","privacy":"1","research":"1"}', :key, repeat('a', 64));
INSERT INTO practice_study_hints (attempt_id, steps, revealed, selection)
    VALUES (:attempt, jsonb_build_array(CAST(:mark AS text), 'diagnosis', 'next'), 1, repeat('b', 64))
"""
CHILDREN = {"tutoring_messages", "practice_chat_modes", "attempt_check_results", "practice_assessment_attempts",
            "practice_study_hints"}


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
    script = ";".join((SEED, STUDY, STUDY_ACTIVITY))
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
    counts, kept = remove(db, uid, consents)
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
        if name in kept_tables and consents == "retain":
            moved = [json.loads(row) for row in new]
            assert moved == [{**row, "user_id": kept} for row in rows]
        else:
            assert not new or name == "audit_events" or (name == "users" and consents == "retain"), name
    assert "participant" not in str(after).lower()
    assert sum(after["audit_events"].values()) == 2
    assert changed == linked_tables(db) | CHILDREN | {"users", "practice_study_attempts"}
    control = db.scalar(text("SELECT id FROM judging_attempts WHERE user_id = :uid"), {"uid": people["control"]})
    for table in ("practice_study_attempts", "practice_study_hints"):
        assert counts[table] == 1
        assert db.scalars(text(f"SELECT attempt_id FROM {table}")).all() == [control]
    assert all(counts.values())

    assert db.scalar(text("SELECT count(*) FROM users WHERE id = :uid"), {"uid": uid}) == 0
    if consents == "delete":
        assert kept is None
    else:
        left = db.execute(text("SELECT * FROM users WHERE id = :uid"), {"uid": kept}).mappings().one()
        assert left["google_subject"].startswith("removed:") and not left["active"]
        assert not any(left[key] for key in ("email", "display_name", "username", "password_hash", "email_verified_at"))


def old_email_rows(db):
    db.rollback()
    return db.scalar(text("""
        SELECT (SELECT count(*) FROM users WHERE lower(email) = 'participant@example.com')
             + (SELECT count(*) FROM email_auth_tokens WHERE lower(email) = 'participant@example.com')
    """))


def apply_removal(uid, consents):
    with Session(get_engine()) as session, session.begin():
        return remove(session, uid, consents)


@pytest.fixture
def password_account(db, people):
    db.execute(text("""
        UPDATE users SET username = 'participant', password_hash = 'x', email_verified_at = now() WHERE id = :uid
    """), {"uid": people["participant"]})
    db.execute(text("DELETE FROM email_auth_tokens"))
    db.commit()
    return people["participant"]


@pytest.mark.parametrize("consents", ["delete", "retain"])
def test_reset_request_in_flight_cannot_restore_the_email(client, db, password_account, monkeypatch, consents):
    monkeypatch.setattr(password_auth, "send_password_reset", lambda *args: pytest.fail("Email sent"))
    start, reached, release = auth.start_password_reset, Event(), Event()

    def pause(*args):
        reached.set()  # the request has already read the old email
        assert release.wait(10)
        return start(*args)

    monkeypatch.setattr(auth, "start_password_reset", pause)
    with ThreadPoolExecutor(1) as pool:
        request = pool.submit(client.post, "/api/v1/auth/password/forgot", json={"username": "participant"})
        try:
            assert reached.wait(10)
            apply_removal(password_account, consents)
        finally:
            release.set()
        assert request.result(10).status_code == 202  # same answer as for an unknown username
    assert old_email_rows(db) == 0


@pytest.mark.parametrize("consents", ["delete", "retain"])
def test_removal_waits_for_a_reset_that_holds_its_link(client, db, password_account, monkeypatch, consents):
    code = token_urlsafe(32)
    db.execute(text("""
        INSERT INTO email_auth_tokens (token_hash, user_id, email, purpose, expires_at)
        VALUES (:hash, :uid, 'participant@example.com', 'reset_password', now() + interval '5 minutes')
    """), {"hash": password_auth.token_digest(code), "uid": password_account})
    db.commit()
    lock, reached, release = auth.lock_password_reset, Event(), Event()

    def pause(*args):
        row = lock(*args)
        reached.set()
        assert release.wait(10)
        return row

    monkeypatch.setattr(auth, "lock_password_reset", pause)
    with ThreadPoolExecutor(2) as pool:
        reset = pool.submit(client.post, "/api/v1/auth/password/reset",
                            json={"token": code, "password": "synthetic-password"})
        try:
            assert reached.wait(10)
            removal = pool.submit(apply_removal, password_account, consents)
            for _ in range(100):
                db.rollback()
                if db.scalar(text("SELECT count(*) FROM pg_stat_activity WHERE wait_event_type = 'Lock'"
                                  " AND datname = current_database()")):
                    break
                sleep(0.05)
            else:
                pytest.fail("Removal did not wait")
        finally:
            release.set()
        assert reset.result(10).status_code == 204
        assert removal.result(10)
    assert old_email_rows(db) == 0


@pytest.mark.parametrize("consents", ["delete", "retain"])
def test_other_accounts_keep_tokens_for_a_shared_email(db, people, consents):
    db.execute(text("UPDATE users SET email = 'Participant@example.com' WHERE id = :uid"), {"uid": people["control"]})
    db.execute(text("""
        INSERT INTO email_auth_tokens (token_hash, user_id, email, purpose, expires_at)
        VALUES ('shared', :uid, 'Participant@example.com', 'reset_password', now())
    """), {"uid": people["control"]})
    db.commit()
    apply_removal(people["participant"], consents)
    assert db.scalar(text("SELECT user_id FROM email_auth_tokens WHERE token_hash = 'shared'")) == people["control"]
    assert db.scalar(text("""
        SELECT count(*) FROM email_auth_tokens WHERE user_id IS NULL AND lower(email) = 'participant@example.com'
    """)) == 0


def test_late_write_from_an_open_request_is_rejected(db, people, problem_id):
    """Any request that read the account before removal must not add rows to it afterwards."""
    apply_removal(people["participant"], "retain")
    with pytest.raises(IntegrityError):
        db.execute(text("""
            INSERT INTO judging_attempts (id, user_id, problem_id, kind, language, source_code, status, deadline_at)
            VALUES (gen_random_uuid(), :uid, :pid, 'run', 'c', 'late', 'queued', now())
        """), {"uid": people["participant"], "pid": problem_id})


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
    assert preview["rows"]["practice_study_attempts"] == preview["rows"]["practice_study_hints"] == 1
    db.rollback()
    monkeypatch.setattr(sys, "argv", [*command, "--apply"])
    remove_participant.main()
    result = capsys.readouterr().out
    assert json.loads(result) == {"applied": True, "consent_account": None, "rows": preview["rows"]}
    assert "@" not in result and "participant" not in result
    with pytest.raises(SystemExit):
        remove_participant.main()
