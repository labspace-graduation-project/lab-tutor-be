import time

import pytest

from app.integrations.google import GoogleIdentity, InvalidGoogleCredential

COOKIE = "lab_tutor_session"
PASSWORD = "correct horse battery"
CREDENTIAL = "aaa.bbb.ccc"


@pytest.fixture
def sent_codes(monkeypatch):
    """Capture recovery codes instead of sending SMTP mail."""
    codes = []
    monkeypatch.setattr("app.api.password_auth.send_verification", lambda settings, to, code: codes.append((to, code)))
    return codes


@pytest.fixture
def google(monkeypatch):
    """Control what the Google verifier returns: google.identity = GoogleIdentity(...) or None."""

    class Fake:
        identity = GoogleIdentity("sub-1", "g@example.com", "G User", int(time.time()))

    def verify(credential, client_id):
        if Fake.identity is None:
            raise InvalidGoogleCredential
        return Fake.identity

    monkeypatch.setattr("app.api.auth.verify_google_credential", verify)
    return Fake


def register(client, sent_codes, email="s@example.com", username="Student_1"):
    assert client.post("/api/v1/auth/register/email", json={"email": email}).status_code == 202
    code = sent_codes[-1][1]
    return client.post(
        "/api/v1/auth/register", json={"username": username, "password": PASSWORD, "email_token": code}
    )


def test_google_login_creates_session_profile_and_logout_revokes_it(client, google):
    res = client.post("/api/v1/auth/google", json={"credential": CREDENTIAL})
    assert res.status_code == 200 and res.json()["email"] == "g@example.com"
    cookie = res.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "path=/api/v1" in cookie
    assert client.get("/api/v1/me").status_code == 200
    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/me").status_code == 401


def test_google_login_rejects_bad_credential_and_wrong_origin(client, google):
    google.identity = None
    assert client.post("/api/v1/auth/google", json={"credential": CREDENTIAL}).status_code == 401
    google.identity = GoogleIdentity("s", "e@example.com", None, 0)
    assert client.post("/api/v1/auth/google", json={"credential": CREDENTIAL}, headers={"Origin": "http://evil.example"}).status_code == 403
    assert client.post("/api/v1/auth/google", json={"credential": "not-a-jwt"}).status_code == 422
    assert client.post("/api/v1/auth/google", content="{}", headers={"Content-Type": "text/plain"}).status_code == 415


def test_me_rejects_missing_expired_and_inactive_sessions(client, make_user, db):
    from sqlalchemy import text

    assert client.get("/api/v1/me").status_code == 401
    token = make_user("a")
    assert client.get("/api/v1/me", cookies={COOKIE: token}).status_code == 200
    db.execute(text("UPDATE browser_sessions SET expires_at = now() - interval '1 second'"))
    db.commit()
    assert client.get("/api/v1/me", cookies={COOKIE: token}).status_code == 401
    db.execute(text("UPDATE browser_sessions SET expires_at = now() + interval '1 hour'; UPDATE users SET active = false"))
    db.commit()
    assert client.get("/api/v1/me", cookies={COOKIE: token}).status_code == 401


def test_register_then_login_with_case_insensitive_username(client, sent_codes):
    res = register(client, sent_codes)
    assert res.status_code == 201 and res.json()["username"] == "student_1"
    client.cookies.clear()
    ok = client.post("/api/v1/auth/login", json={"username": "STUDENT_1", "password": PASSWORD})
    assert ok.status_code == 200 and client.get("/api/v1/me").status_code == 200


def test_login_failures_are_generic(client, sent_codes):
    register(client, sent_codes)
    client.cookies.clear()
    wrong = client.post("/api/v1/auth/login", json={"username": "student_1", "password": "x" * 15})
    unknown = client.post("/api/v1/auth/login", json={"username": "nobody", "password": PASSWORD})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_registration_code_is_single_use_and_username_must_be_free(client, sent_codes):
    first = register(client, sent_codes)
    code = sent_codes[-1][1]
    reuse = client.post("/api/v1/auth/register", json={"username": "other_1", "password": PASSWORD, "email_token": code})
    assert first.status_code == 201 and reuse.status_code == 422
    client.cookies.clear()
    taken = register(client, sent_codes, email="t@example.com")
    assert taken.status_code == 409


def test_recovery_code_cooldown_and_invalid_code(client, sent_codes):
    assert client.post("/api/v1/auth/register/email", json={"email": "s@example.com"}).status_code == 202
    again = client.post("/api/v1/auth/register/email", json={"email": "S@example.com"})
    assert again.status_code == 429 and again.headers["retry-after"] == "90"
    bad = client.post("/api/v1/auth/register", json={"username": "abc", "password": PASSWORD, "email_token": "A" * 43})
    assert bad.status_code == 422


def test_password_validation(client, sent_codes):
    client.post("/api/v1/auth/register/email", json={"email": "s@example.com"})
    code = sent_codes[-1][1]
    short = client.post("/api/v1/auth/register", json={"username": "abc", "password": "short", "email_token": code})
    bad_name = client.post("/api/v1/auth/register", json={"username": "a b", "password": PASSWORD, "email_token": code})
    assert short.status_code == bad_name.status_code == 422


def test_google_user_can_set_up_password_once(client, google, sent_codes):
    client.post("/api/v1/auth/google", json={"credential": CREDENTIAL})
    user_id = client.get("/api/v1/me").json()["id"]
    assert client.post("/api/v1/auth/password/setup/email", json={"email": "r@example.com"}).status_code == 202
    body = {"username": "gstudent", "password": PASSWORD, "email_token": sent_codes[-1][1], "credential": CREDENTIAL}

    google.identity = GoogleIdentity("someone-else", "x@example.com", None, int(time.time()))
    assert client.post("/api/v1/auth/password/setup", json=body).status_code == 401
    google.identity = GoogleIdentity("sub-1", "g@example.com", None, int(time.time()) - 600)
    assert client.post("/api/v1/auth/password/setup", json=body).status_code == 401  # stale token

    google.identity = GoogleIdentity("sub-1", "g@example.com", None, int(time.time()))
    done = client.post("/api/v1/auth/password/setup", json=body)
    assert done.status_code == 200 and done.json()["id"] == user_id
    assert client.post("/api/v1/auth/password/setup/email", json={"email": "r2@example.com"}).status_code == 409


def test_password_setup_requires_signed_in_google_account(client, sent_codes):
    assert client.post("/api/v1/auth/password/setup/email", json={"email": "r@example.com"}).status_code == 401


def test_auth_requests_are_rate_limited_per_client(client):
    codes = [client.post("/api/v1/auth/login", json={"username": "nobody", "password": PASSWORD}).status_code for _ in range(16)]
    assert codes[:15] == [401] * 15 and codes[15] == 429
