"""Deploy only after selection. Keep model credentials in the Modal secret."""
import hashlib
import json
import os
import secrets
from pathlib import Path

import modal

app = modal.App("lab-tutor-code")
image = modal.Image.debian_slim(python_version="3.12").pip_install(
    "torch==2.8.0", "transformers==4.57.1", "peft==0.17.1", "accelerate==1.10.1",
    "bitsandbytes==0.48.1", "huggingface_hub==0.35.3", "fastapi[standard]==0.118.0")
volume = modal.Volume.from_name("lab-tutor-selected")


@app.function(image=image, gpu="L4", volumes={"/selected": volume},
              secrets=[modal.Secret.from_name("lab-tutor-inference")], timeout=300)
@modal.asgi_app()
def serve():
    import torch
    from fastapi import FastAPI, HTTPException, Request
    from peft import PeftModel
    from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig, Gemma3ForConditionalGeneration

    root = Path("/selected")
    if (not os.environ["TUTOR_TOKEN"].strip() or not os.environ["BASE_TOKEN"].strip()
            or os.environ["TUTOR_TOKEN"] == os.environ["BASE_TOKEN"]):
        raise RuntimeError("Use distinct service credentials")
    raw = (root/"selection.json").read_bytes()
    selection = hashlib.sha256(raw).hexdigest()
    if selection != os.environ["SELECTION_SHA256"]:
        raise RuntimeError("Unpinned selection")
    report = json.loads(raw)
    target = report["selected"]
    for name in ["adapter/adapter_model.safetensors", "adapter/adapter_config.json"]:
        with (root/name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != target["files"][name]:
                raise RuntimeError("Adapter mismatch")
    kwargs = dict(revision=target["revision"], token=os.environ["HF_TOKEN"])
    tokenizer = AutoTokenizer.from_pretrained(target["base"], **kwargs)
    loader = Gemma3ForConditionalGeneration if report["winner"] == "gemma" else AutoModelForCausalLM
    dtype = {"bf16": torch.bfloat16, "fp16": torch.float16}[target["precision"]]
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                               bnb_4bit_compute_dtype=dtype,
                               llm_int8_skip_modules=["vision_tower", "multi_modal_projector", "lm_head"])
    model = PeftModel.from_pretrained(loader.from_pretrained(target["base"], **kwargs, dtype=dtype,
                                      device_map={"": 0}, quantization_config=quant), root/"adapter").eval()
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @api.post("/")
    async def infer(request: Request):
        # A separate research token selects base weights. Public requests can only use the adapter.
        header = request.headers.get("authorization", "")
        base = secrets.compare_digest(header.encode(), ("Bearer "+os.environ["BASE_TOKEN"]).encode())
        if not base and not secrets.compare_digest(header.encode(), ("Bearer "+os.environ["TUTOR_TOKEN"]).encode()):
            raise HTTPException(401)
        raw = bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw) > 65536:
                raise HTTPException(413)
        try:
            data = json.loads(raw)
        except ValueError:
            raise HTTPException(422) from None
        if not isinstance(data, dict) or set(data) != {"prompt"} or not isinstance(data["prompt"], str):
            raise HTTPException(422)
        ids = tokenizer.apply_chat_template([dict(role="user", content=data["prompt"])],
                                            add_generation_prompt=True, return_tensors="pt").to("cuda")
        if ids.shape[1] > 1888:
            raise HTTPException(413)
        # One request at a time per container, with no await while the adapter is disabled.
        with torch.inference_mode():
            generator = model.get_base_model() if base else model
            from contextlib import nullcontext
            with model.disable_adapter() if base else nullcontext():
                output = generator.generate(input_ids=ids, attention_mask=torch.ones_like(ids), do_sample=False,
                                            max_new_tokens=160, pad_token_id=tokenizer.eos_token_id)
        reply = tokenizer.decode(output[0, ids.shape[1]:], skip_special_tokens=True).strip()
        return {"reply": reply, "selection": selection}

    return api
