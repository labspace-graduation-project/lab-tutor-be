from unittest.mock import Mock

import pytest
import requests

from app.core.config import Settings
from app.integrations import gemini_tutor as gemini


def test_requires_key():
    with pytest.raises(ValueError, match="GEMINI_API_KEY"):
        Settings(_env_file=None, tutor_chat=True, gemini_api_key=None)


@pytest.mark.parametrize("bad", ["", "hello", "ก"*1501, "ไทย ```", "ไทย #include", "ไทย main(", "ไทย\nx++;"])
def test_validation(bad):
    with pytest.raises(gemini.ChatUnavailable):
        gemini.validate_reply(bad)


def test_provider(monkeypatch):
    post = Mock()
    monkeypatch.setattr(requests, "post", post)
    response = post.return_value
    response.status_code = 200
    response.json.return_value = {"status": "completed", "steps": [
        {"type": "model_output", "content": [{"type": "text", "text": "คำตอบ"}]}]}

    def call():
        return gemini.generate_reply("system", [("student", "question")], api_key="secret", model="test")

    assert call() == "คำตอบ"
    body = post.call_args.kwargs["json"]
    assert body["store"] is False and body["input"][0]["type"] == "user_input"
    assert post.call_args.kwargs["headers"]["x-goog-api-key"] == "secret"
    for status, payload in [(429, {}), (500, {}), (200, {"status": "incomplete"}),
                            (200, {"status": "completed", "steps": []}), (200, None)]:
        response.status_code, response.json.return_value = status, payload
        with pytest.raises(gemini.ChatUnavailable):
            call()
    post.side_effect = requests.Timeout
    with pytest.raises(gemini.ChatUnavailable):
        call()
