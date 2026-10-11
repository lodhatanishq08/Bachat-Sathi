from pathlib import Path
from contextlib import asynccontextmanager
import os
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request, WebSocket
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field

from app.savings import SavingsStore
from app.voice import VoiceError, settings, MAX_SECONDS
from app.onboarding import PersonalizedVoiceService
from app.profiles import CallerProfiles

ROOT = Path(__file__).resolve().parent.parent
store = SavingsStore(os.environ.get("BACHAT_DB_PATH", ROOT / "data" / "bachat.sqlite3"))
profiles = CallerProfiles(store.path)
voice = PersonalizedVoiceService(store, profile_factory=lambda browser: profiles.bind_browser(store))


@asynccontextmanager
async def lifespan(app):
    yield
    await voice.close_all()


app = FastAPI(title="Bachat Saathi — local prototype", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


@app.middleware("http")
async def local_voice_only(request: Request, call_next):
    if request.url.path.startswith("/api/voice/"):
        if request.method == "POST" and request.headers.get("origin") != str(request.base_url).rstrip("/"):
            return JSONResponse({"detail": "Open voice from this app's local browser page."}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response
    return await call_next(request)


@app.exception_handler(VoiceError)
async def voice_error(request, exc):
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)


@app.get("/api/voice/status")
def voice_status():
    config = settings()
    return {"configured": bool(config["key"] and config["key"] != "your_api_key_here"), "provider": "Gemini Live", "model": config["model"], "max_seconds": MAX_SECONDS}


@app.websocket("/api/voice/stream")
async def voice_stream(websocket: WebSocket):
    expected_scheme = "https" if websocket.url.scheme == "wss" else "http"
    expected_origin = f"{expected_scheme}://{websocket.headers.get('host', '')}"
    if websocket.headers.get("origin") != expected_origin:
        await websocket.close(code=1008)
        return
    await voice.handle(websocket)


class GoalInput(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    target: str = Field(max_length=30)
    deadline: str = Field(max_length=10)


class SavingsInput(BaseModel):
    amount: str = Field(max_length=30)
    request_id: UUID


@app.get("/")
def index():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/api/state")
def state():
    return store.snapshot()


@app.post("/api/goal", status_code=201)
def create_goal(body: GoalInput):
    try:
        return store.create_goal(body.name, body.target, body.deadline)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/savings")
def add_savings(body: SavingsInput):
    try:
        return store.add_savings(body.amount, str(body.request_id))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
