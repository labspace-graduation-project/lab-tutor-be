"""Three checked Thai hints for one selected C++ line. No model text is used."""
import re

# shortcut: accuracy was only measured on main bodies of up to nine lines; raise after longer programs are measured.
MAX_LINES = 9
LITERAL = re.compile(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"")
MAIN = re.compile(r"\s*int\s+main\s*\([^()]*\)(.*)")
# Raw strings, digit separators, joined lines and lone carriage returns would break the simple comment and line parser.
UNCLEAR = re.compile(r"""\b(?:u8|[uUL])?R"[^()\\\s]{0,16}\(|\b\d[\w.]*'\w|\\[ \t\r]*\n|\r(?!\n)""")
LOOP = re.compile(r"(?:for|while|do)\b")
HEADER = re.compile(r"\s*(?:#\s*include\s*[<\"][^>\"]+[>\"]|using\s[^;(){}]+;)?\s*")

# concept: (question for step 1, check for step 3)
CONCEPTS = {
    "start": ("แนวคิดเรื่องค่าเริ่มต้น: ก่อนประมวลผลข้อมูลตัวแรก ตัวแปรที่เก็บผลควรมีความหมายว่าอะไร ลองอธิบายเป็นคำพูด",
              "จดค่าของ {v} ก่อนและหลังประมวลผลข้อมูลตัวแรก แล้วอธิบายว่าค่านั้นตรงกับความหมายที่คิดไว้หรือไม่"),
    "loop": ("แนวคิดเรื่องขอบเขตของลูป: โจทย์ต้องการให้ทำซ้ำกับข้อมูลใดบ้าง ลองอธิบายว่ารอบแรกและรอบสุดท้ายควรเป็นข้อมูลไหน",
             "ไล่ลูปด้วยมือ จดว่าแต่ละรอบทำกับข้อมูลไหน แล้วเทียบกับข้อมูลในตัวอย่างว่าครบหรือเกินหรือไม่"),
    "condition": ("แนวคิดเรื่องเงื่อนไข: โจทย์แบ่งกรณีไว้อย่างไร ลองอธิบายว่ากรณีที่อยู่ตรงขอบพอดีอยู่ฝั่งไหน",
                  "หยิบค่าจากตัวอย่าง จดว่าเงื่อนไขในบรรทัดนี้เป็นจริงหรือเท็จ แล้วเทียบกับผลที่คิดเองจากโจทย์โดยไม่ดูโค้ด"),
    "formula": ("แนวคิดเรื่องการคำนวณ: ปริมาณที่โจทย์ถามเกิดจากข้อมูลใดบ้าง และสัมพันธ์กันอย่างไร ลองอธิบายก่อนดูโค้ด",
                "คิดค่าของ {v} ด้วยมือจากโจทย์โดยไม่ดูโค้ด แล้วเทียบกับค่าที่โปรแกรมคำนวณได้ สังเกตว่าต่างกันที่ส่วนไหน"),
    "update": ("แนวคิดเรื่องการปรับค่าในแต่ละรอบ: หลังจบแต่ละรอบ ตัวแปรที่เก็บผลควรบอกอะไรเกี่ยวกับข้อมูลที่ผ่านมาแล้ว ลองอธิบาย",
               "จดค่าของ {v} หลังจบแต่ละรอบ แล้วเทียบกับค่าที่ควรได้จากข้อมูลที่ผ่านมา รอบแรกที่ต่างกันคือรอบไหน"),
    "position": ("แนวคิดเรื่องตำแหน่งข้อมูล: ข้อมูลที่โจทย์ต้องการอยู่ตำแหน่งใดในชุดข้อมูล ลองอธิบายโดยวาดช่องข้อมูล",
                 "วาดช่องข้อมูลจากตัวอย่างพร้อมเลขตำแหน่ง จดว่าบรรทัดนี้ทำงานกับช่องไหน แล้วเทียบกับช่องที่โจทย์พูดถึง"),
    "division": ("แนวคิดเรื่องผลหารและเศษ: ในโจทย์นี้ ผลหารและเศษของข้อมูลบอกอะไร ลองอธิบายด้วยข้อมูลในตัวอย่าง",
                 "คิดผลหารและเศษด้วยมือทีละขั้นจากตัวอย่าง แล้วเทียบกับค่าของ {v} สังเกตว่าส่วนไหนหายไปหรือเกินมา"),
    "output": ("แนวคิดเรื่องผลลัพธ์: โจทย์ถามหาอะไร และให้แสดงตามลำดับใด ลองอธิบายก่อนดูสิ่งที่โปรแกรมพิมพ์",
               "จดค่าของตัวแปรทุกตัวก่อนพิมพ์ แล้วเทียบว่าสิ่งที่โปรแกรมพิมพ์ตรงกับสิ่งที่โจทย์ถามหรือไม่"),
}


def prepare(source: str) -> list[tuple[int, str]] | None:
    """Lines of main with their editor numbers, or None when the program is outside what was measured.

    Pass the original source: removing comments first would hide what UNCLEAR looks for.
    """
    from app.integrations.code_help import without_comments  # code_help imports this module

    if UNCLEAR.search(source):
        return None
    rows = list(enumerate(without_comments(source).split("\n"), 1))
    start = next((i for i, (_, line) in enumerate(rows) if MAIN.fullmatch(line.rstrip())), None)
    if start is None or not all(HEADER.fullmatch(line) for _, line in rows[:start]):
        return None  # no main, or helper functions, globals and macros
    number, line = rows[start]
    depth, opened, closed, out = 0, False, False, []
    for number, line in [(number, MAIN.fullmatch(line.rstrip())[1])] + rows[start + 1:]:
        line = line.strip()
        if not line:
            continue
        if closed or line.startswith(("#", "%:")) or (not opened and not line.startswith("{")):
            return None  # code after main, or a preprocessor line
        if not opened:
            opened, depth, line = True, 1, line[1:].strip()
        code = LITERAL.sub("0", line)
        for at, mark in enumerate(code):
            depth += {"{": 1, "}": -1}.get(mark, 0)
            if not depth:
                if code[at + 1:]:
                    return None
                closed, line = True, line[:-1].strip()
        line = re.sub(rf"({LITERAL.pattern})|\bstd\s*::\s*", lambda m: m[1] or "", line)
        if line == "{" and out:
            out[-1] = (out[-1][0], out[-1][1] + "{")
        elif line:
            out.append((number, line))
    if out and re.fullmatch(r"return\s+0\s*;", out[-1][1]):
        out.pop()
    return out if closed and len(out) <= MAX_LINES and any(has_code(line) for _, line in out) else None


def has_code(line: str) -> bool:
    """A line the model may select: more than braces and semicolons."""
    return bool(line.strip("{}; "))


def build_steps(lines: list[tuple[int, str]], index: int) -> list[str]:
    """Concept, Diagnose and Next step for lines[index]. Raises ValueError for a line without code."""
    if not 0 <= index < len(lines) or not has_code(lines[index][1]):
        raise ValueError("Select a line with code")
    number, line = lines[index]
    line = LITERAL.sub("0", line.lstrip("{} "))
    question, check = CONCEPTS[concept(line, inside_loop(lines[:index]))]
    return [question, f"จากตัวอย่างที่ไม่ผ่าน ลองดูบรรทัด {number} {look(line)}", check.format(v=variable(line))]


def body_of(line: str) -> str:
    """Statement that follows a leading if/for/while header on the same line."""
    header = re.match(r"(?:if|for|while)\s*\(", line)
    depth = 0
    for i in range(header.end() - 1, len(line)) if header else ():
        depth += {"(": 1, ")": -1}.get(line[i], 0)
        if not depth:
            return line[i + 1:].strip(" {};")
    return ""


def inside_loop(before: list[tuple[int, str]]) -> bool:
    blocks, pending = [], False  # pending: a loop header whose body starts on the next line
    for _, line in before:
        text = LITERAL.sub("0", line)
        loop = bool(LOOP.match(text))
        for mark in re.findall(r"[{}]", text):
            if mark == "{":
                blocks.append(loop or pending)
            elif blocks:
                blocks.pop()
        header = re.match(r"(?:for|while|do|if|else)\b", text) and not re.search(r"[;{}]\s*$", text) and not body_of(text)
        pending = bool(header) and (loop or pending)
    return pending or any(blocks)


def concept(line: str, looping: bool) -> str:
    """Concept from the look of the line alone. It beat the model's own choice in development."""
    if LOOP.match(line) and not body_of(line):
        return "loop"
    if re.match(r"(?:if|else)\b", line):
        return "condition"
    if re.match(r"cout\b", line):
        return "output"
    text = line.split(";")[0]
    if "bool" in text and re.search(r"&&|\|\||[<>!=]=|[^<]<[^<]", text):
        return "condition"
    if re.search(r"[%/]", text):
        return "division"
    if not looping and re.fullmatch(r"(?:\w+\s+)?\w+(?:\[\w+\])?\s*=\s*-?\w+(?:,.*)?", text.strip()):
        return "start"
    if re.search(r"\w\[|\.\w+\(", text):
        return "position"
    return "update" if looping else "formula"


def look(line: str) -> str:
    """What to observe on this line, without saying what is wrong."""
    body = body_of(line)
    if body and "cin" not in body:
        if re.match(r"if\b", line):
            return ("โดยไล่ค่าที่เงื่อนไขนำมาเปรียบเทียบ แล้วจดค่าข้อมูลก่อนและหลังคำสั่งภายใต้เงื่อนไข "
                    "เทียบกับความหมายที่โจทย์กำหนด")
        if re.match(r"if\b", body):
            return "โดยไล่ค่าที่เงื่อนไขภายในลูปนำมาเปรียบเทียบในแต่ละรอบ แล้วจดผลของแต่ละรอบว่าต่างจากรอบก่อนอย่างไร"
        return "โดยจดค่าที่นำมาคำนวณในแต่ละรอบ และค่าผลลัพธ์ก่อนและหลังแต่ละรอบ"
    line = body or line
    if re.match(r"cout\b", line):
        return "โดยเทียบค่าก่อนพิมพ์กับปริมาณที่โจทย์ถาม"
    if re.match(r"(?:if|else)\b", line):
        return "โดยไล่ค่าที่นำมาเปรียบเทียบ แล้วดูว่าโปรแกรมเลือกทำงานทางไหนในตัวอย่างนี้"
    if LOOP.match(line):
        return "โดยจดค่าตัวแปรควบคุมลูปในแต่ละรอบจนถึงตอนที่ลูปหยุด"
    if "cin" in line:
        return "โดยไล่จับคู่ข้อมูลที่อ่านทีละตัวกับตัวแปรที่รับค่าในตัวอย่างนี้"
    return "โดยจดค่าข้อมูลก่อนและหลังคำสั่งนี้ แล้วเทียบกับความหมายที่โจทย์กำหนด"


def variable(line: str) -> str:
    """The variable this line changes, unless its name reads like an instruction to the reply check."""
    from app.integrations.code_help import DIRECT

    found = re.search(r"\b([A-Za-z_]\w*)\s*(?:\[[^\]]*\]\s*)*(?:[-+*/%]?=(?!=)|\+\+|--)", body_of(line) or line)
    return f"ตัวแปร {found[1]}" if found and len(found[1]) <= 40 and not DIRECT.search(found[1]) else "ตัวแปรในบรรทัดนี้"
