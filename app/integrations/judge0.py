import base64
import binascii
import json
import re
from dataclasses import dataclass
from time import monotonic, sleep
from typing import Literal

from requests import RequestException, Session

from app.core.config import Settings


Verdict = Literal[
    "accepted", "wrong_answer", "time_limit", "compile_error", "runtime_error", "judging_error"
]
TOKEN = re.compile(r"[A-Za-z0-9_-]{1,128}")
MAX_RESPONSE_BYTES = 128 * 1024
VERDICTS: dict[int, Verdict] = {
    3: "accepted",
    4: "wrong_answer",
    5: "time_limit",
    6: "compile_error",
}


class JudgeUnavailable(Exception):
    pass


@dataclass(frozen=True)
class JudgeResult:
    verdict: Verdict
    stdout: bytes = b""
    compile_output: bytes = b""


def encode(value: str) -> str:
    return base64.b64encode(value.encode("utf-8")).decode("ascii")


class Judge0:
    def __init__(self, http: Session, settings: Settings):
        self.language_ids = settings.judge_language_ids()
        url = settings.judge0_base_url
        assert url is not None
        self.base_url = str(url).rstrip("/")
        self.public_judge0 = settings.public_judge0
        self.http = http
        self.headers = {"Accept": "application/json"}
        if settings.judge0_api_key is not None:
            key = settings.judge0_api_key.get_secret_value()
            if settings.judge0_auth_mode == "rapidapi":
                self.headers.update({"X-RapidAPI-Key": key, "X-RapidAPI-Host": url.host})
            else:
                self.headers["X-Auth-Token"] = key

    def request(self, method: str, path: str, deadline: float, **kwargs) -> dict:
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise JudgeUnavailable
        body = bytearray()
        try:
            with self.http.request(
                method,
                self.base_url + path,
                headers=self.headers,
                timeout=min(4, remaining),
                allow_redirects=False,
                stream=True,
                **kwargs,
            ) as response:
                if response.status_code not in {200, 201}:
                    raise JudgeUnavailable
                for chunk in response.iter_content(chunk_size=4096):
                    if len(body) + len(chunk) > MAX_RESPONSE_BYTES or monotonic() >= deadline:
                        raise JudgeUnavailable
                    body.extend(chunk)
            data = json.loads(body)
        except (RequestException, ValueError, RecursionError):
            raise JudgeUnavailable from None
        if not isinstance(data, dict):
            raise JudgeUnavailable
        return data

    def compile_messages(self, token: str, deadline: float) -> bytes:
        # Fetched separately so a huge or malformed message cannot turn a compile error into a judging error.
        try:
            text = self.request(
                "GET", f"/submissions/{token}", deadline,
                params={"base64_encoded": "true", "fields": "compile_output"},
            ).get("compile_output")
            return base64.b64decode("".join(text.split()), validate=True) if isinstance(text, str) else b""
        except (JudgeUnavailable, binascii.Error, ValueError):
            return b""

    def run_case(
        self, language: str, source: str, stdin: str, deadline: float, want_messages: bool = True,
    ) -> JudgeResult:
        deadline = min(deadline, monotonic() + 15)
        created = self.request(
            "POST",
            "/submissions",
            deadline,
            params={"base64_encoded": "true", "wait": "false"},
            json={
                "language_id": self.language_ids[language],
                "source_code": encode(source),
                "stdin": encode(stdin),
                "enable_network": False,
                "cpu_time_limit": 2,
                "wall_time_limit": 5,
                "memory_limit": 131072,
                "max_file_size": 64,
                "max_processes_and_or_threads": 16,
                "number_of_runs": 1,
            },
        )
        token = created.get("token")
        if not isinstance(token, str) or not TOKEN.fullmatch(token):
            raise JudgeUnavailable

        while monotonic() < deadline:
            result = self.request(
                "GET",
                f"/submissions/{token}",
                deadline,
                params={"base64_encoded": "true", "fields": "status,stdout"},
            )
            status = result.get("status")
            code = status.get("id") if isinstance(status, dict) else None
            if type(code) is not int:
                raise JudgeUnavailable
            if code in {1, 2}:
                sleep(max(0, min(0.75, deadline - monotonic())))
                continue

            verdict: Verdict = "runtime_error" if 7 <= code <= 12 else VERDICTS.get(code, "judging_error")
            stdout = result.get("stdout")
            if stdout is not None and not isinstance(stdout, str):
                raise JudgeUnavailable
            try:
                output = base64.b64decode("".join(stdout.split()), validate=True) if stdout else b""
            except (binascii.Error, ValueError):
                raise JudgeUnavailable from None
            messages = self.compile_messages(token, deadline) if want_messages and verdict == "compile_error" else b""
            return JudgeResult(verdict, output, messages)

        raise JudgeUnavailable
