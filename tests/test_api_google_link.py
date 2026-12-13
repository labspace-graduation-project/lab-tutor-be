import time

from app.integrations.google import GoogleIdentity
from tests.test_api_auth import CREDENTIAL, google, register, sent_codes  # noqa: F401

LINK = "/api/v1/auth/google/link"


def identity(sub="sub-1", age=0):
    return GoogleIdentity(sub, "g@example.com", "G", int(time.time()) - age)


def password_user(client, sent_codes):  # noqa: F811
    res = register(client, sent_codes)
    assert res.status_code == 201
    return res.json()["id"]


def test_link_requires_sign_in(client, google):  # noqa: F811
    assert client.post(LINK, json={"credential": CREDENTIAL}).status_code == 401


def test_password_user_links_google_and_google_sign_in_reaches_same_account(client, google, sent_codes):  # noqa: F811
    user_id = password_user(client, sent_codes)
    google.identity = identity()
    assert client.get("/api/v1/me").json()["google_linked"] is False
    linked = client.post(LINK, json={"credential": CREDENTIAL}).json()
    assert linked["id"] == user_id and linked["google_linked"] is True
    assert "google_subject" not in linked
    assert client.get("/api/v1/me").json()["google_linked"] is True
    client.cookies.clear()
    via_google = client.post("/api/v1/auth/google", json={"credential": CREDENTIAL})
    assert via_google.json()["id"] == user_id and via_google.json()["username"] == "student_1"
    client.cookies.clear()
    assert client.post("/api/v1/auth/login", json={"username": "student_1", "password": "correct horse battery"}).status_code == 200


def test_stale_google_credential_is_rejected(client, google, sent_codes):  # noqa: F811
    password_user(client, sent_codes)
    google.identity = identity(age=600)
    assert client.post(LINK, json={"credential": CREDENTIAL}).status_code == 401


def test_google_account_owned_by_another_user_cannot_be_linked(client, google, sent_codes):  # noqa: F811
    google.identity = identity("taken")
    client.post("/api/v1/auth/google", json={"credential": CREDENTIAL})
    client.cookies.clear()
    password_user(client, sent_codes)
    assert client.post(LINK, json={"credential": CREDENTIAL}).status_code == 409


def test_account_with_google_already_linked_cannot_link_again(client, google):  # noqa: F811
    google.identity = identity()
    client.post("/api/v1/auth/google", json={"credential": CREDENTIAL})
    assert client.post(LINK, json={"credential": CREDENTIAL}).status_code == 409


def test_link_checks_origin(client, google, sent_codes):  # noqa: F811
    password_user(client, sent_codes)
    google.identity = identity()
    assert client.post(LINK, json={"credential": CREDENTIAL}, headers={"Origin": "http://evil.example"}).status_code == 403
