"""Line choice for code help, on Modal or on this computer (local_tutor.py). Deploy only after selection."""
import hashlib
import json
import os
import re
import secrets
from pathlib import Path

try:
    import modal
except ModuleNotFoundError:  # local_tutor.py runs without it
    modal = None

ASK = ("Find the one faulty line in this numbered C++ main body. Trace the visible input against the task. Wrong answer. "
       "First trace the program on the input in at most 120 words: what each line does, the values it produces, "
       "and where they first differ from what the task needs. Then end with exactly: Faulty line: N\n")
MAX_LINES = 20  # the longest programs measured, with Qwen only

MAX_BODY = 65536


class TooLong(Exception):
    """The prompt does not fit, so a retry cannot help."""


def read_request(raw, research):
    """The student contract (statement, input, lines), or a research-only plain prompt. None if malformed."""
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    if not isinstance(data, dict):
        return None
    if research and set(data) == {"prompt"} and isinstance(data["prompt"], str):
        return data if data["prompt"].strip() and "\x00" not in data["prompt"] else None
    if set(data) != {"statement", "input", "lines"} or not isinstance(data["lines"], list):
        return None
    texts = [data["statement"], data["input"], *data["lines"]]
    if not all(isinstance(text, str) and "\x00" not in text for text in texts) or not 1 <= len(data["lines"]) <= MAX_LINES:
        return None
    return data if choices(data["lines"]) and not any("\n" in line for line in data["lines"]) else None


def choices(lines):
    """Line numbers that hold code, counted from 1."""
    return [n for n, line in enumerate(lines, 1) if line.strip("{}; ")]


def question(data):
    """The exact text form used in training, without line execution counts."""
    code = "\n".join(f"{n}: {line}" for n, line in enumerate(data["lines"], 1))
    return f"{ASK}{data['statement']}\nInput: {data['input']}\n{code}"


def before_answer(trace):
    """The model's own reasoning up to its conclusion, ready for the forced line choice."""
    return re.split(r"\**Faulty line\**\s*:", trace, maxsplit=1, flags=re.I)[0].rstrip() + "\nFaulty line: "


def best_line(lines, digits, stop, after):
    """The likeliest line number. `digits` holds the tokens 0 to 9 and `stop` ends the turn.

    `after(text)` returns next-token log probabilities once `text` follows the answer prefix. With at most
    nine lines one digit decides. Beyond that, 1 is compared with 10 to 19 by what follows the first digit.
    """
    first, second, scores = after(""), {}, {}
    for n in choices(lines):
        head = n if n < 10 else n // 10
        if head * 10 <= len(lines) and head not in second:
            second[head] = after(str(head))
        scores[n] = float(first[digits[head]])
        if n > 9:
            scores[n] += float(second[head][digits[n % 10]])
        elif head in second:
            scores[n] += float(second[head][stop])
    return max(scores, key=scores.get)


def verified_selection(root, expected):
    raw = (root/"selection.json").read_bytes()
    selection = hashlib.sha256(raw).hexdigest()
    if selection != expected:
        raise RuntimeError("Unpinned selection")
    report = json.loads(raw)
    target = report["selected"]
    for name in ["adapter/adapter_model.safetensors", "adapter/adapter_config.json"]:
        with (root/name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != target["files"][name]:
                raise RuntimeError("Adapter mismatch")
    return selection, report


def validate_tokens(tutor_token, base_token):
    if not tutor_token.strip() or not base_token.strip() or tutor_token.strip() == base_token.strip():
        raise RuntimeError("Use distinct service credentials")


def uses_base(authorization, tutor_token, base_token):
    """A separate research token selects base weights. Other callers can only use the adapter. None if unknown."""
    for token, base in ((base_token, True), (tutor_token, False)):
        if secrets.compare_digest(authorization.encode(), ("Bearer "+token).encode()):
            return base
    return None


def respond(raw, base, generate, selection):
    """HTTP status and reply. Nothing the model wrote leaves here except to the research token."""
    data = read_request(raw, base)
    if data is None:
        return 422, {"detail": "Invalid request"}
    try:
        result = generate(data, base)
    except TooLong:
        return 413, {"detail": "Request too long"}
    except Exception:
        result = None
    if "lines" in data:
        if type(result) is int and result in choices(data["lines"]):
            return 200, {"line": result, "selection": selection}
    elif base and isinstance(result, str) and result.strip():
        return 200, {"reply": result, "selection": selection}
    return 503, {"detail": "Inference unavailable"}


def create_api(generate, selection, tutor_token, base_token):
    from fastapi import FastAPI, HTTPException, Request
    from fastapi.responses import JSONResponse

    validate_tokens(tutor_token, base_token)
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @api.post("/")
    async def infer(request: Request):
        base = uses_base(request.headers.get("authorization", ""), tutor_token, base_token)
        if base is None:
            raise HTTPException(401)
        raw = bytearray()
        async for chunk in request.stream():
            if len(raw) + len(chunk) > MAX_BODY:
                raise HTTPException(413)
            raw.extend(chunk)
        status, reply = respond(raw, base, generate, selection)
        return JSONResponse(reply, status)

    return api


def load_model(root, expected, hf_token=None):
    """The pinned model as a function of one request, and its selection digest."""
    import torch
    from peft import PeftModel
    from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig, Gemma3ForConditionalGeneration

    selection, report = verified_selection(root, expected)
    target = report["selected"]
    kwargs = dict(revision=target["revision"], token=hf_token)
    tokenizer = AutoTokenizer.from_pretrained(target["base"], **kwargs)
    loader = Gemma3ForConditionalGeneration if report["winner"] == "gemma" else AutoModelForCausalLM
    dtype = {"bf16": torch.bfloat16, "fp16": torch.float16}[target["precision"]]
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                               bnb_4bit_compute_dtype=dtype,
                               llm_int8_skip_modules=["vision_tower", "multi_modal_projector", "lm_head"])
    model = PeftModel.from_pretrained(loader.from_pretrained(target["base"], **kwargs, dtype=dtype,
                                      device_map={"": 0}, quantization_config=quant), root/"adapter").eval()
    digits = [tokenizer.encode(str(n), add_special_tokens=False) for n in range(10)]
    if any(len(token) != 1 for token in digits):
        raise RuntimeError("Digits must be single tokens")
    digits = [token[0] for token in digits]

    def generate(data, base):
        lines = data.get("lines")
        text = tokenizer.apply_chat_template([dict(role="user", content=question(data) if lines else data["prompt"])],
                                             add_generation_prompt=True, tokenize=False)
        encode = lambda value: tokenizer(value, return_tensors="pt", add_special_tokens=False)["input_ids"].to("cuda")
        ids = encode(text)
        if ids.shape[1] > 1888:
            raise TooLong
        # One request at a time per container, with no await while the adapter is disabled.
        with torch.inference_mode():
            generator = model.get_base_model() if base else model
            from contextlib import nullcontext
            with model.disable_adapter() if base else nullcontext():
                output = generator.generate(input_ids=ids, attention_mask=torch.ones_like(ids), do_sample=False,
                                            max_new_tokens=320 if lines else 160, pad_token_id=tokenizer.eos_token_id)
                reply = tokenizer.decode(output[0, ids.shape[1]:], skip_special_tokens=True).strip()
                if lines:
                    # The trace can contain the answer, so only the line number leaves this service.
                    prefix = text + before_answer(reply)
                    after = lambda more: generator(input_ids=encode(prefix + more), use_cache=False,
                                                   logits_to_keep=1).logits[0, -1].float().log_softmax(-1)
                    return best_line(lines, digits, tokenizer.eos_token_id, after)
        return reply

    return generate, selection


if modal:
    app = modal.App("lab-tutor-code")
    image = modal.Image.debian_slim(python_version="3.12").pip_install(
        "torch==2.10.0", "transformers==4.57.1", "peft==0.17.1", "accelerate==1.10.1",
        "bitsandbytes==0.48.1", "huggingface_hub==0.35.3", "fastapi[standard]==0.118.0")
    volume = modal.Volume.from_name("lab-tutor-selected")

    @app.function(image=image, gpu="L4", volumes={"/selected": volume},
                  secrets=[modal.Secret.from_name("lab-tutor-inference")], timeout=300)
    @modal.asgi_app()
    def serve():
        tokens = os.environ["TUTOR_TOKEN"], os.environ["BASE_TOKEN"]
        validate_tokens(*tokens)
        generate, selection = load_model(Path("/selected"), os.environ["SELECTION_SHA256"], os.environ["HF_TOKEN"])
        return create_api(generate, selection, *tokens)
