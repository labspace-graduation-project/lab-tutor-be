"""C++ code help. The only provider input is the public prompt built by the API."""
import json
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from threading import BoundedSemaphore
from time import monotonic

import requests

from app.integrations import hint_steps
from app.integrations.gemini_tutor import ChatUnavailable
from app.integrations.hint_steps import prepare  # noqa: F401 - used by the chat route
from app.integrations.qwen_tutor import CODE_PATTERN

INSTRUCTION = "คุณเป็นผู้ช่วยสอนการแก้บั๊ก C++ ตอบเป็นภาษาไทยโดยอ้างอิงโค้ดและหลักฐานที่มี ชี้สิ่งที่ควรตรวจและเสนอขั้นตอนถัดไปหนึ่งขั้น หากข้อมูลไม่พอให้ถามคำถามเจาะจง ห้ามให้โค้ดที่แก้แล้ว ค่าหรือตัวดำเนินการที่ต้องใช้แทน หรือบอกวิธีแก้โดยตรง ห้ามเดาข้อมูลของการทดสอบที่ไม่เปิดเผย"
DIRECT = re.compile(
    r"สลับ|ย้าย|แทรก|แทนด้วย|เติม|ตัดออก|กำหนดให้|บวกหนึ่ง|ลบหนึ่ง|เพิ่มทีละ|คูณด้วย|หารด้วย|"
    r"[<>=+*/%&|!^~;{}\x60]|--|->|-\s*\d|เฉลย|คำตอบคือ|เปลี่ยน|แทนที่|แก้เป็น|"
    r"(?:ให้|ต้อง|ควร)\s*(?:บวก|คูณ|หาร).{0,24}แทน|(?:ให้|ต้อง|ควร)\s*ลบ.{0,24}แทน|"
    r"\b[A-Za-z_]\w*\s*\.\s*[A-Za-z_]\w*\s*\([^()\n]*\)|"
    r"ใช้.{0,35}แทน|(?:ต้อง|ควร|ให้|ลอง)(?:ใช้|ใส่|เพิ่ม|ลด|ลบ|เปลี่ยน|ย้าย|สลับ|ตั้ง|แก้|กำหนด)|"
    r"มากกว่าหรือเท่ากับ|น้อยกว่าหรือเท่ากับ|(?:เริ่ม|จบ|ตั้งค่า|กำหนด).{0,12}\d|"
    r"(?<![a-z])(?:replace|change|use|set|return|insert|swap|remove|fix|answer)\b", re.I)
CHECK = re.compile("ตรวจ|เทียบ|ไล่|จด|ลองวาด|สังเกต|อธิบาย|แสดง|ช่วยบอก|อะไร|อย่างไร|ไหม")
_line_workers = ThreadPoolExecutor(max_workers=8, thread_name_prefix="code-help")
_line_slots = BoundedSemaphore(8)
_line_timeout = 60  # one hint takes 13 to 42 seconds on the study laptop


class TooLong(Exception):
    """The model service cannot read a request this long, so a retry cannot help."""


def without_comments(source):
    tokens = r"""("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|//[^\n]*|/\*[\s\S]*?(?:\*/|\Z)"""
    return re.sub(tokens, lambda m: m.group(1) or " " + "\n"*m.group().count("\n"), source)


def validate(reply):
    if not isinstance(reply, str) or not 12 <= len(reply) <= 650:
        raise ChatUnavailable
    text = unicodedata.normalize("NFKC", reply)
    if (any(unicodedata.category(c).startswith("C") and c != "\n" for c in text)
            or DIRECT.search(text) or CODE_PATTERN.search(text) or not CHECK.search(text)
            or len(re.findall("[ก-ฮ]", text)) < 8):
        raise ChatUnavailable


def generate(prompt, settings):
    try:
        with requests.post(str(settings.code_help_url), json={"prompt": prompt},
                           headers={"Authorization": "Bearer " + settings.code_help_token.get_secret_value()},
                           timeout=(5, 30), allow_redirects=False, stream=True) as response:
            if response.status_code != 200:
                raise ChatUnavailable
            body = bytearray()
            for chunk in response.iter_content(4096):
                body.extend(chunk)
                if len(body) > 8192:
                    raise ChatUnavailable
            data = json.loads(body)
            if not isinstance(data, dict) or set(data) != {"reply", "selection"} or data["selection"] != settings.code_help_selection:
                raise ChatUnavailable
            return data["reply"]
    except (ValueError, requests.RequestException):
        raise ChatUnavailable from None


def _read_selection(payload, settings, deadline):
    try:
        with requests.post(
            str(settings.code_help_url), json=payload,
            headers={"Authorization": "Bearer " + settings.code_help_token.get_secret_value()},
            timeout=(5, _line_timeout), allow_redirects=False, stream=True,
        ) as response:
            if response.status_code == 413:
                raise TooLong
            if response.status_code != 200:
                raise ChatUnavailable
            body = bytearray()
            for chunk in response.iter_content(1):
                body.extend(chunk)
                if len(body) > 8192 or monotonic() >= deadline:
                    raise ChatUnavailable
        data = json.loads(body)
        selection = settings.code_help_selection
        if (not isinstance(data, dict) or set(data) != {"line", "selection"}
                or not selection or not re.fullmatch(r"[0-9a-f]{64}", selection)
                or data["selection"] != selection):
            raise ChatUnavailable
        line = data["line"]
        if line is not None and (type(line) is not int or not 1 <= line <= len(payload["lines"])):
            raise ChatUnavailable
        return line
    except (ValueError, RecursionError, requests.RequestException):
        raise ChatUnavailable from None


def select_line(payload, settings):
    if not settings.code_help_url or not settings.code_help_token or not _line_slots.acquire(blocking=False):
        raise ChatUnavailable
    deadline = monotonic() + _line_timeout
    try:
        future = _line_workers.submit(_read_selection, payload, settings, deadline)
    except RuntimeError:
        _line_slots.release()
        raise ChatUnavailable from None
    future.add_done_callback(lambda _: _line_slots.release())
    try:
        return future.result(timeout=max(0, deadline - monotonic()))
    except TimeoutError:
        raise ChatUnavailable from None


def build_steps(lines, index):
    try:
        steps = hint_steps.build_steps(lines, index)
    except ValueError:
        raise ChatUnavailable from None
    for step in steps:
        validate(step)
    return steps
