import requests

from app.integrations.qwen_tutor import CODE_PATTERN, THAI_TEXT


class ChatUnavailable(Exception):
    pass


def validate_reply(reply: str) -> None:
    if (not isinstance(reply, str) or len(reply) > 1500 or "\x00" in reply
            or not THAI_TEXT.search(reply) or CODE_PATTERN.search(reply)):
        raise ChatUnavailable


def generate_reply(system: str, turns: list[tuple[str, str]], *, api_key: str, model: str) -> str:
    steps = [
        {"type": "user_input" if role == "student" else "model_output",
         "content": [{"type": "text", "text": content}]}
        for role, content in turns
    ]
    try:
        response = requests.post(
            "https://generativelanguage.googleapis.com/v1beta/interactions",
            headers={"x-goog-api-key": api_key},
            json={"model": model, "system_instruction": system, "store": False,
                  "generation_config": {"max_output_tokens": 1000}, "input": steps},
            timeout=30, allow_redirects=False,
        )
        if response.status_code != 200:
            raise ChatUnavailable
        data = response.json()
        if data["status"] != "completed":
            raise ChatUnavailable
        output = data["steps"][-1]
        if output["type"] != "model_output" or not isinstance(output["content"], list):
            raise ChatUnavailable
        parts = output["content"]
        if any(part["type"] != "text" for part in parts):
            raise ChatUnavailable
        return "".join(part["text"] for part in parts).strip()
    except (requests.RequestException, ValueError, TypeError, KeyError, IndexError):
        raise ChatUnavailable from None
