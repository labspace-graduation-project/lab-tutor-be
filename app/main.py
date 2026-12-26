from contextlib import asynccontextmanager
from threading import Event, Thread

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

from app.api.chat import router as chat_router
from app.api.auth import router as auth_router
from app.api.catalog import router as catalog_router
from app.api.judging import router as judging_router
from app.api.password_auth import router as password_auth_router
from app.api.practice import router as practice_router
from app.api.progress import router as progress_router
from app.api.study import router as study_router
from app.api.tutor import router as tutor_router
from app.core.config import get_settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if not settings.embedded_worker or not settings.judge0_base_url:
        yield
        return
    from app import worker

    settings.judge_language_ids()
    stop = Event()
    thread = Thread(target=worker.main, args=(stop,), daemon=True)
    worker.wake.set()
    thread.start()
    try:
        yield
    finally:
        stop.set()
        worker.wake.set()
        thread.join(timeout=5)


app = FastAPI(title="Lab Tutor API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[get_settings().frontend_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
    expose_headers=["Location", "Retry-After"],
)
app.include_router(catalog_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(password_auth_router, prefix="/api/v1")
app.include_router(judging_router, prefix="/api/v1")
app.include_router(progress_router, prefix="/api/v1")
app.include_router(study_router, prefix="/api/v1")
app.include_router(practice_router, prefix="/api/v1")
app.include_router(chat_router, prefix="/api/v1")
app.include_router(tutor_router, prefix="/api/v1")


@app.exception_handler(OperationalError)
async def database_unavailable(request: Request, exc: OperationalError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": "Database temporarily unavailable"})


@app.get("/health", tags=["Health"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
