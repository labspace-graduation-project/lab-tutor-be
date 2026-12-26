"""C++ code help. The only provider input is the public prompt built by the API."""
import json
import re
import unicodedata

import requests

from app.integrations.gemini_tutor import ChatUnavailable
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


def without_comments(source):
    tokens = r"""("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|//[^\n]*|/\*[\s\S]*?(?:\*/|\Z)"""
    return re.sub(tokens, lambda m: m.group(1) or " " + "\n"*m.group().count("\n"), source)


def compiler_summary(output):
    # Compiler excerpts and follow-up notes can echo comments or suggest a fix.
    first = output.split("\n", 1)[0][:500]
    return re.split(r"did you mean|//|/\*", first, maxsplit=1, flags=re.I)[0].strip()


def feedback(verdict, rows, labels):
    visible = []
    data = {"verdict": verdict, "visible": visible, "misconceptions": labels}
    for row in rows:
        if not isinstance(row, dict) or type(row.get("example")) is not int:
            continue
        status = row.get("status")
        if status not in ("accepted", "compile_error", "wrong_answer", "time_limit", "runtime_error"):
            continue
        visible.append({"example": row["example"], "status": status})
        if status == "compile_error" and isinstance(row.get("compile_output"), str):
            data.setdefault("compiler", compiler_summary(row["compile_output"]))
    return data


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
            if (not isinstance(data, dict) or set(data) != {"reply", "selection"}
                    or data["selection"] != settings.code_help_selection):
                raise ChatUnavailable
            return data["reply"]
    except (ValueError, RecursionError, requests.RequestException):
        raise ChatUnavailable from None
