"""Deploy only after selection. Keep model credentials in the Modal secret."""
from contextlib import nullcontext
import os
from pathlib import Path

import modal

app = modal.App("lab-tutor-code")
image = modal.Image.debian_slim(python_version="3.12").pip_install(
    "torch==2.8.0", "transformers==4.57.1", "peft==0.17.1", "accelerate==1.10.1",
    "bitsandbytes==0.48.1", "huggingface_hub==0.35.3", "fastapi[standard]==0.118.0").add_local_python_source("model_service")
volume = modal.Volume.from_name("lab-tutor-selected")


@app.function(image=image, gpu="L4", volumes={"/selected": volume},
              secrets=[modal.Secret.from_name("lab-tutor-inference")], timeout=300)
@modal.asgi_app()
def serve():
    import torch
    from fastapi import HTTPException
    from model_service.inference import create_api, verified_selection
    from peft import PeftModel
    from transformers import AutoTokenizer, AutoModelForCausalLM, BitsAndBytesConfig, Gemma3ForConditionalGeneration

    root = Path("/selected")
    selection = os.environ["SELECTION_SHA256"]
    report = verified_selection(root, selection)
    target = report["selected"]
    kwargs = dict(revision=target["revision"], token=os.environ["HF_TOKEN"])
    tokenizer = AutoTokenizer.from_pretrained(target["base"], **kwargs)
    loader = Gemma3ForConditionalGeneration if report["winner"] == "gemma" else AutoModelForCausalLM
    dtype = {"bf16": torch.bfloat16, "fp16": torch.float16}[target["precision"]]
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                               bnb_4bit_compute_dtype=dtype,
                               llm_int8_skip_modules=["vision_tower", "multi_modal_projector", "lm_head"])
    model = PeftModel.from_pretrained(loader.from_pretrained(target["base"], **kwargs, dtype=dtype,
                                      device_map={"": 0}, quantization_config=quant), root / "adapter").eval()

    def generate(prompt, base):
        ids = tokenizer.apply_chat_template([dict(role="user", content=prompt)],
                                            add_generation_prompt=True, return_tensors="pt").to("cuda")
        if ids.shape[1] > 1888:
            raise HTTPException(413)
        # One request at a time per container, with no await while the adapter is disabled.
        with torch.inference_mode():
            generator = model.get_base_model() if base else model
            with model.disable_adapter() if base else nullcontext():
                output = generator.generate(input_ids=ids, attention_mask=torch.ones_like(ids), do_sample=False,
                                            max_new_tokens=160, pad_token_id=tokenizer.eos_token_id)
        reply = tokenizer.decode(output[0, ids.shape[1]:], skip_special_tokens=True).strip()
        return reply

    return create_api(generate, selection, os.environ["TUTOR_TOKEN"], os.environ["BASE_TOKEN"])
