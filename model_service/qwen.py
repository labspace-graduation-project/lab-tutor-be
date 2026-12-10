import argparse
import json
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError


BASE_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
BASE_REVISION = "cdbee75f17c01a7cc42f958dc650907174af0554"
MAX_INPUT_TOKENS = 2048
MAX_NEW_TOKENS = 160
MAX_BODY_BYTES = 16_384


class HintRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    level: int = Field(ge=1, le=4)
    context: str = Field(min_length=1, max_length=6000)


def read_artifacts(adapter: Path, system_prompt_file: Path) -> str:
    config = adapter / "adapter_config.json"
    weights = adapter / "adapter_model.safetensors"
    if not config.is_file() or not weights.is_file() or not weights.stat().st_size:
        raise ValueError("Provide the checkpoint directory with adapter_config.json and adapter_model.safetensors.")
    if (adapter / "adapter_model.bin").exists():
        raise ValueError("Use the checkpoint's safetensors export.")

    metadata = json.loads(config.read_text(encoding="utf-8"))
    if not isinstance(metadata, dict) or (
        metadata.get("peft_type") != "LORA" or metadata.get("base_model_name_or_path") != BASE_MODEL
    ):
        raise ValueError(f"Expected a LoRA adapter for {BASE_MODEL}.")
    if metadata.get("revision") not in (None, BASE_REVISION):
        raise ValueError("The adapter metadata names a different base model revision.")

    # Keep the exact system content, including any trailing whitespace.
    system_prompt = system_prompt_file.read_bytes().decode("utf-8")
    if not system_prompt.strip():
        raise ValueError("Export the notebook's tutor_system_prompt to a UTF-8 file.")
    return system_prompt


def create_service(adapter: Path, system_prompt: str) -> FastAPI:
    import torch
    from peft import PeftModel
    from starlette.concurrency import run_in_threadpool
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

    if not torch.cuda.is_available():
        raise ValueError("Use a CUDA-enabled PyTorch runtime with an NVIDIA GPU.")
    dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL, revision=BASE_REVISION, use_fast=True)
    if not tokenizer.is_fast or not tokenizer.chat_template:
        raise ValueError("The pinned tokenizer must provide the notebook's chat template.")
    if tokenizer.pad_token_id is None:
        tokenizer.pad_token = tokenizer.eos_token

    base = AutoModelForCausalLM.from_pretrained(
        BASE_MODEL,
        revision=BASE_REVISION,
        quantization_config=BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_use_double_quant=True,
            bnb_4bit_compute_dtype=dtype,
        ),
        dtype=dtype,
        device_map={"": 0},
        attn_implementation="sdpa",
        use_safetensors=True,
    )
    model = PeftModel.from_pretrained(base, str(adapter), is_trainable=False)
    model.eval()
    inference_lock = Lock()
    app = FastAPI(title="Qwen tutor evaluation service", docs_url=None, redoc_url=None, openapi_url=None)

    def generate(hint_request: HintRequest) -> str:
        if not inference_lock.acquire(blocking=False):
            raise HTTPException(status_code=503, detail="Tutor inference is busy")
        try:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"ขอคำใบ้ระดับ {hint_request.level}\n{hint_request.context}"},
            ]
            prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            inputs = tokenizer(prompt, return_tensors="pt", add_special_tokens=False)
            input_length = inputs["input_ids"].shape[1]
            if input_length > MAX_INPUT_TOKENS:
                raise HTTPException(status_code=413, detail="Tutor input exceeds 2048 tokens")
            with torch.inference_mode():
                output = model.generate(
                    **inputs.to("cuda:0"),
                    max_new_tokens=MAX_NEW_TOKENS,
                    do_sample=False,
                    temperature=None,
                    top_p=None,
                    top_k=None,
                    pad_token_id=tokenizer.pad_token_id,
                    use_cache=True,
                )
            hint = tokenizer.decode(output[0, input_length:], skip_special_tokens=True).strip()
            if not hint:
                raise HTTPException(status_code=503, detail="Tutor returned an empty hint")
            return hint
        except (RuntimeError, ValueError):
            raise HTTPException(status_code=503, detail="Tutor inference unavailable") from None
        finally:
            inference_lock.release()

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "base_model": BASE_MODEL, "base_revision": BASE_REVISION}

    @app.post("/v1/hints")
    async def hint(request: Request) -> dict[str, str]:
        if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
            raise HTTPException(status_code=415, detail="Expected application/json")
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_BODY_BYTES:
                raise HTTPException(status_code=413, detail="Tutor request too large")
            body.extend(chunk)
        try:
            hint_request = HintRequest.model_validate_json(body)
        except ValidationError:
            raise HTTPException(status_code=422, detail="Invalid tutor request") from None
        return {"hint": await run_in_threadpool(generate, hint_request)}

    return app


def main() -> None:
    import uvicorn

    parser = argparse.ArgumentParser(description="Serve the Thai Qwen tutor for local evaluation.")
    parser.add_argument("--adapter", type=Path, required=True, help="Exported checkpoint-70 directory")
    parser.add_argument("--system-prompt", type=Path, required=True, help="Exact notebook tutor_system_prompt")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args()
    try:
        app = create_service(args.adapter.resolve(), read_artifacts(args.adapter, args.system_prompt))
    except (OSError, ValueError) as exc:
        parser.exit(2, f"{exc}\n")
    uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False)


if __name__ == "__main__":
    main()
