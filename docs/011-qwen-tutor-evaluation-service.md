# 011 - Qwen tutor evaluation service

- Date: 2026-12-10
- Type: Milestone

## Summary

A separate development service is ready to load the `pilot-v11-b01/checkpoints/checkpoint-70` LoRA adapter and evaluate it with synthetic inputs. The service pins `Qwen/Qwen3-4B-Instruct-2507` at revision `cdbee75f17c01a7cc42f958dc650907174af0554`. It requires the original tutor system prompt as an input file.

## Context

The Colab inference code renders the system and user messages with the pinned tokenizer's chat template, adds an assistant generation prompt, and tokenizes without adding another layer of special tokens. The service follows that flow, uses the notebook's 4-bit NF4 settings, and decodes only new output tokens with the notebook's 160-token limit. [Training notebook](https://colab.research.google.com/drive/1RZ6pxR_UABqQM6NahTjy9VAnbLpRsfpp) · [Pinned base revision](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/cdbee75f17c01a7cc42f958dc650907174af0554)

## Outcome / Next steps

1. Export `adapter_config.json` and `adapter_model.safetensors` from the Colab checkpoint. In the matching notebook run, export the prompt without altering it.

   ```python
   from pathlib import Path

   Path("tutor-system-prompt.txt").write_bytes(tutor_system_prompt.encode("utf-8"))
   ```

2. In the backend repository on a CUDA-enabled runtime, put the checkpoint directory and prompt under the ignored `model-artifacts/` directory. Use the runtime's CUDA-enabled PyTorch and install the serving dependencies.

   ```sh
   python -m pip install -r model_service/requirements.txt
   python -m model_service.qwen --adapter model-artifacts/checkpoint-70 --system-prompt model-artifacts/tutor-system-prompt.txt
   ```

3. In the same runtime, use `GET /health` on port `8001` once the model loads. Send a synthetic prompt to `POST /v1/hints` as JSON with `level` and `context`. The service adds the notebook's Thai level prefix and returns `{"hint":"..."}`.

   ```sh
   curl -fsS -H 'Content-Type: application/json' \
     -d '{"level":1,"context":"Find the maximum value in an array that can contain only negative numbers."}' \
     http://127.0.0.1:8001/v1/hints
   ```

See the [checkpoint 70 live inference check](012-qwen-checkpoint-70-live-inference.md) for the first GPU result. The service listens on loopback for development evaluation. Before wiring it to the student tutor, agree on how the four C++ hint levels map to the application's three levels and review generated hints and the data allowed into model context.
