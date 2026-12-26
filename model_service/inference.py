"""Private inference contract shared by the deployment and CPU-only tests."""
import hashlib
import json
import secrets

from fastapi import FastAPI, HTTPException, Request


def verified_selection(root, expected):
    raw = (root / "selection.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise RuntimeError("Unpinned selection")
    report = json.loads(raw)
    for name in ("adapter/adapter_model.safetensors", "adapter/adapter_config.json"):
        with (root / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != report["selected"]["files"][name]:
                raise RuntimeError("Adapter mismatch")
    return report


def create_api(generate, selection, tutor_token, base_token):
    if not tutor_token.strip() or not base_token.strip() or tutor_token.strip() == base_token.strip():
        raise RuntimeError("Use distinct service credentials")
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @api.post("/")
    async def infer(request: Request):
        header = request.headers.get("authorization", "").encode()
        base = secrets.compare_digest(header, ("Bearer " + base_token).encode())
        if not base and not secrets.compare_digest(header, ("Bearer " + tutor_token).encode()):
            raise HTTPException(401)
        raw = bytearray()
        async for chunk in request.stream():
            if len(raw) + len(chunk) > 65536:
                raise HTTPException(413)
            raw.extend(chunk)
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError):
            raise HTTPException(422) from None
        if not isinstance(data, dict) or set(data) != {"prompt"}:
            raise HTTPException(422)
        prompt = data["prompt"]
        if not isinstance(prompt, str) or not prompt.strip() or "\x00" in prompt:
            raise HTTPException(422)
        try:
            reply = generate(prompt, base)
        except HTTPException:
            raise
        except Exception:
            # Avoid logging exceptions that can contain the submitted prompt.
            raise HTTPException(503, "Inference unavailable") from None
        if not isinstance(reply, str) or not reply.strip() or len(reply) > 1500:
            raise HTTPException(503, "Inference unavailable")
        return {"reply": reply, "selection": selection}

    return api
