from types import SimpleNamespace

from pydantic import SecretStr

from app.api.auth import client_address


def address(secret, headers):
    request = SimpleNamespace(headers=headers, client=SimpleNamespace(host="10.0.0.1"))
    return client_address(request, SimpleNamespace(proxy_secret=secret and SecretStr(secret)))


def test_forwarded_address_needs_the_shared_secret():
    sent = {"x-proxy-secret": "right", "x-client-ip": "203.0.113.7"}
    assert address("right", sent) == "203.0.113.7"
    assert address(None, sent) == "10.0.0.1"
    assert address("other", sent) == "10.0.0.1"
    assert address("right", {"x-client-ip": "203.0.113.7"}) == "10.0.0.1"
    assert address("right", {**sent, "x-client-ip": "not-an-address"}) == "10.0.0.1"
