import pytest
from sqlalchemy import text

from tests.test_api_auth import PASSWORD, register, sent_codes  # noqa: F401  (fixture reuse)

NEW_PASSWORD = "an entirely new passphrase"


@pytest.fixture
def reset_links(monkeypatch):
    sent = []
    monkeypatch.setattr("app.api.password_auth.send_password_reset", lambda settings, to, token: sent.append((to, token)))
    return sent


@pytest.fixture
def account(client, sent_codes):  # noqa: F811
    register(client, sent_codes)
    client.cookies.clear()


def forgot(client, username="student_1"):
    return client.post("/api/v1/auth/password/forgot", json={"username": username})


def test_forgot_response_is_identical_for_known_and_unknown_usernames(client, account, reset_links):
    known, unknown = forgot(client), forgot(client, "nobody_here")
    assert known.status_code == unknown.status_code == 202
    assert known.text == unknown.text
    assert [to for to, _ in reset_links] == ["s@example.com"]  # only the real account got mail


def test_forgot_cooldown_sends_one_email_but_same_response(client, account, reset_links):
    assert forgot(client).status_code == forgot(client).status_code == 202
    assert len(reset_links) == 1


def test_reset_changes_password_revokes_sessions_and_is_single_use(client, account, reset_links):
    login = client.post("/api/v1/auth/login", json={"username": "student_1", "password": PASSWORD})
    old_cookie = login.cookies[ "lab_tutor_session" ]
    forgot(client)
    token = reset_links[0][1]
    done = client.post("/api/v1/auth/password/reset", json={"token": token, "password": NEW_PASSWORD})
    assert done.status_code == 204
    assert client.get("/api/v1/me", cookies={"lab_tutor_session": old_cookie}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"username": "student_1", "password": PASSWORD}).status_code == 401
    assert client.post("/api/v1/auth/login", json={"username": "student_1", "password": NEW_PASSWORD}).status_code == 200
    again = client.post("/api/v1/auth/password/reset", json={"token": token, "password": NEW_PASSWORD + "2"})
    assert again.status_code == 422


def test_reset_rejects_unknown_expired_and_registration_tokens(client, account, reset_links, sent_codes, db):  # noqa: F811
    bad = client.post("/api/v1/auth/password/reset", json={"token": "A" * 43, "password": NEW_PASSWORD})
    assert bad.status_code == 422
    forgot(client)
    db.execute(text("UPDATE email_auth_tokens SET expires_at = now() - interval '1 second' WHERE purpose = 'reset_password'"))
    db.commit()
    expired = client.post("/api/v1/auth/password/reset", json={"token": reset_links[0][1], "password": NEW_PASSWORD})
    assert expired.status_code == 422
    # A registration code must not work as a reset token.
    client.post("/api/v1/auth/register/email", json={"email": "other@example.com"})
    wrong_purpose = client.post("/api/v1/auth/password/reset", json={"token": sent_codes[-1][1], "password": NEW_PASSWORD})
    assert wrong_purpose.status_code == 422


def test_reset_fails_when_account_email_changed_after_the_link_was_sent(client, account, reset_links, db):
    forgot(client)
    db.execute(text("UPDATE users SET email = 'changed@example.com'"))
    db.commit()
    res = client.post("/api/v1/auth/password/reset", json={"token": reset_links[0][1], "password": NEW_PASSWORD})
    assert res.status_code == 422


def test_reset_enforces_password_policy_and_origin(client, account, reset_links):
    forgot(client)
    token = reset_links[0][1]
    assert client.post("/api/v1/auth/password/reset", json={"token": token, "password": "short"}).status_code == 422
    evil = client.post("/api/v1/auth/password/reset", json={"token": token, "password": NEW_PASSWORD}, headers={"Origin": "http://evil.example"})
    assert evil.status_code == 403
    # Rejected attempts must not burn the token.
    assert client.post("/api/v1/auth/password/reset", json={"token": token, "password": NEW_PASSWORD}).status_code == 204


def test_only_the_token_hash_is_stored(client, account, reset_links, db):
    forgot(client)
    stored = db.execute(text("SELECT token_hash FROM email_auth_tokens WHERE purpose = 'reset_password'")).scalar_one()
    assert stored != reset_links[0][1] and len(stored) == 64
