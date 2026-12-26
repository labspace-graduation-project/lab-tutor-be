from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import text

from app.core.config import StudyRehearsal, get_settings
from app.repositories.study import follow_up_window


URL = "/api/v1/me/consents"
INITIAL = "/api/v1/study/initial"
FOLLOW = "/api/v1/study/follow_up"


@pytest.fixture
def participant(client, db, make_user, monkeypatch):
    config = StudyRehearsal(terms="1", privacy="1", research="1", minutes=15)
    monkeypatch.setattr(get_settings(), "study_rehearsal", config)
    monkeypatch.setattr(get_settings(), "practice_loop", True)
    client.cookies.set("lab_tutor_session", make_user("participant"))
    db.execute(text("""
        INSERT INTO practice_study_sessions (user_id, phase, task_id, adult_verified_at)
        SELECT id, phase, gen_random_uuid(), now()
        FROM users CROSS JOIN unnest(ARRAY['initial', 'follow_up']) AS phase
    """))
    db.commit()
    return config


def grant(client, kind, version="1"):
    return client.post(URL, json={"type": kind, "version": version, "request_id": str(uuid4())})


def test_consent_ownership_and_retries(client, participant, make_user):
    assert client.post(INITIAL + "/start").status_code == 403
    assert grant(client, "terms", "old").status_code == 409
    body = {"type": "terms", "version": "1", "request_id": str(uuid4())}
    assert client.post(URL, json=body, headers={"Origin": "https://other.invalid"}).status_code == 403
    first = client.post(URL, json=body).json()
    assert client.post(URL, json=body).json() == first
    assert grant(client, "terms").json() == first
    assert client.post(URL, json={**body, "type": "research"}).status_code == 409
    assert set(first["history"][0]) == {"id", "type", "version", "accepted_at", "withdrawn_at"}
    client.cookies.set("lab_tutor_session", make_user("other"))
    assert client.get(URL).json()["history"] == []
    assert grant(client, "privacy").status_code == 403
    assert client.post(f"{URL}/{first['history'][0]['id']}/withdraw",
                       json={"request_id": str(uuid4())}).status_code == 404


def test_duplicate_grant_retry_after_withdrawal_cannot_create_consent(client, participant):
    original = grant(client, "research").json()
    duplicate = {"type": "research", "version": "1", "request_id": str(uuid4())}
    assert client.post(URL, json=duplicate).json() == original
    path = f"{URL}/{original['history'][0]['id']}/withdraw"
    withdrawn = client.post(path, json={"request_id": str(uuid4())}).json()
    retry = {"request_id": str(uuid4())}
    assert client.post(path, json=retry).json() == withdrawn
    assert client.post(URL, json=duplicate).json() == withdrawn
    assert client.post(URL, json={**duplicate, "type": "terms"}).status_code == 409
    fresh = grant(client, "research").json()
    assert len(fresh["history"]) == 2 and not fresh["pilot_allowed"]
    assert client.post(f"{URL}/{fresh['history'][-1]['id']}/withdraw", json=retry).status_code == 409


def test_session_admission_refresh_and_permanent_exit(client, participant, monkeypatch):
    for kind in participant.versions:
        assert grant(client, kind).status_code == 200
    assert client.get(URL).json()["pilot_allowed"]
    assert client.post(FOLLOW + "/start").status_code == 409
    opened = client.post(INITIAL + "/start").json()
    assert opened["state"] == "open" and opened["language"] == "cpp"
    assert client.post(INITIAL + "/start").json() == opened
    monkeypatch.setattr(participant, "research", "2")
    assert client.get(INITIAL).status_code == 403
    refreshed = grant(client, "research", "2").json()
    assert client.get(INITIAL).json() == opened
    monkeypatch.setattr(get_settings(), "practice_loop", False)
    endpoint = f"{URL}/{refreshed['history'][-1]['id']}/withdraw"
    body = {"request_id": str(uuid4())}
    withdrawn = client.post(endpoint, json=body).json()
    assert withdrawn["history"][-1]["withdrawn_at"]
    assert client.post(endpoint, json=body).json() == withdrawn
    monkeypatch.setattr(get_settings(), "practice_loop", True)
    assert not grant(client, "research", "2").json()["pilot_allowed"]
    assert client.get(INITIAL).status_code == 403


def test_follow_up_uses_finish_time(client, participant, db):
    for kind in participant.versions:
        grant(client, kind)
    client.post(INITIAL + "/start")
    finished = client.post(INITIAL + "/finish").json()
    assert finished["state"] == "finish"
    assert client.post(INITIAL + "/start").json() == finished
    assert client.get(FOLLOW).json()["state"] == "locked"
    db.execute(text("""
        UPDATE practice_study_sessions SET started_at=started_at-interval '95 hours',
            deadline_at=deadline_at-interval '95 hours', closed_at=closed_at-interval '95 hours'
        WHERE phase='initial'
    """))
    db.commit()
    assert client.post(FOLLOW + "/start").json()["state"] == "open"


def test_follow_up_uses_elapsed_hours_after_expiry():
    close = datetime.now(timezone.utc)
    initial = SimpleNamespace(started_at=close - timedelta(minutes=15), deadline_at=close,
                              closed_at=None, close_reason=None)
    assert follow_up_window(initial, close) == (close + timedelta(hours=72), close + timedelta(hours=96))


def test_expired_session_and_missed_window_do_not_restart(client, participant, db):
    for kind in participant.versions:
        grant(client, kind)
    db.execute(text("""
        UPDATE practice_study_sessions SET started_at=now()-interval '97 hours',
            deadline_at=now()-interval '96 hours' WHERE phase='initial'
    """))
    db.commit()
    expired = client.post(INITIAL + "/start").json()
    assert expired["state"] == "expired"
    assert expired["closed_at"] == expired["deadline_at"]
    assert client.get(FOLLOW).json() == {"state": "missed"}
    assert client.post(FOLLOW + "/start").status_code == 409


def test_rehearsal_disabled_and_invalid_grants(client, make_user):
    assert client.get(URL).status_code == 401
    client.cookies.set("lab_tutor_session", make_user("guest"))
    assert client.get(INITIAL).status_code == 404
    assert grant(client, "terms").status_code == 403
    assert grant(client, "ai_training").status_code == 422
    assert grant(client, "privacy", "x" * 1025).status_code == 413
    assert client.get(URL).json() == {"versions": {}, "providers": [], "pilot_allowed": False, "history": []}
