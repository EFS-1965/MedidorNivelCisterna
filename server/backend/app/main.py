from __future__ import annotations

import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import store
from .schemas import (
    HistoryResponse,
    LevelResponse,
    LoginInput,
    ReadingInput,
    SensorStatusResponse,
    UserRegistrationInput,
)

USER_COOKIE = "medidor_user_session"
STALE_AFTER_SECONDS = 10 * 60  # 2x o intervalo de envio de 5 min


def _secure_cookies() -> bool:
    return os.getenv("MEDIDOR_SECURE_COOKIES", "0") == "1"


def _set_session_cookie(response: Response, raw_token: str) -> None:
    response.set_cookie(
        USER_COOKIE,
        raw_token,
        max_age=store.SESSION_SECONDS,
        httponly=True,
        secure=_secure_cookies(),
        samesite="strict",
        path="/",
    )


def _delete_session_cookie(response: Response) -> None:
    response.delete_cookie(USER_COOKIE, path="/", secure=_secure_cookies(), samesite="strict")


def require_user(request: Request) -> dict:
    user = store.get_session(request.cookies.get(USER_COOKIE))
    if user is None:
        raise HTTPException(401, "Faça login para ver os níveis.")
    return user


def require_device(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Token de dispositivo ausente.")
    sensor = store.find_sensor_by_token(authorization[len("Bearer "):].strip())
    if sensor is None:
        raise HTTPException(401, "Token de dispositivo inválido.")
    return sensor


@asynccontextmanager
async def lifespan(_: FastAPI):
    store.initialize_database()
    yield


app = FastAPI(
    title="Medidor de Nível de Cisterna",
    version="0.1.0",
    description="Recebe leituras do HC-SR04 via ESP32-C3 e exibe o nível da cisterna.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)


@app.middleware("http")
async def protect_auth_responses(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/auth/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/api/health")
def health():
    return {"status": "ok", "sensors": store.sensor_ids()}


# --- Usuarios (cadastro e sessao) ---

@app.post("/api/auth/register", status_code=201)
def register(data: UserRegistrationInput, response: Response):
    try:
        user_id = store.create_user(data.username, data.password)
    except store.DuplicateUserError as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    _set_session_cookie(response, store.create_session(user_id))
    return {"id": user_id, "username": data.username.strip().lower()}


@app.post("/api/auth/login")
def login(data: LoginInput, response: Response):
    result = store.authenticate_user(data.username, data.password)
    if result is None:
        raise HTTPException(401, "Usuário ou senha inválidos.")
    user, raw_token = result
    _set_session_cookie(response, raw_token)
    return user


@app.get("/api/auth/session")
def session(request: Request):
    user = store.get_session(request.cookies.get(USER_COOKIE))
    if user is None:
        raise HTTPException(401, "Sessão inválida.")
    return user


@app.post("/api/auth/logout", status_code=204)
def logout(request: Request, response: Response):
    store.delete_session(request.cookies.get(USER_COOKIE))
    _delete_session_cookie(response)


# --- Ingestao de leituras (dispositivo) ---

@app.post("/api/readings", status_code=201)
def ingest_reading(data: ReadingInput, sensor: dict = Depends(require_device)):
    try:
        reading = store.insert_reading(sensor, data.distance_cm)
    except store.InvalidReadingError as exc:
        raise HTTPException(422, str(exc)) from exc
    except store.DuplicateReadingError as exc:
        raise HTTPException(409, str(exc)) from exc
    return reading


# --- Leitura atual e historico (web) ---

@app.get("/api/level", response_model=LevelResponse)
def current_level(_: dict = Depends(require_user)):
    ids = store.sensor_ids()
    if not ids:
        raise HTTPException(404, "Nenhum sensor cadastrado.")
    sensor = store.get_sensor(ids[0])
    latest = store.latest_reading(sensor["sensor_id"], sensor["height_cm"])
    if latest is None:
        raise HTTPException(404, "Nenhuma leitura recebida ainda.")
    return latest


@app.get("/api/history", response_model=HistoryResponse)
def history(_: dict = Depends(require_user)):
    ids = store.sensor_ids()
    if not ids:
        raise HTTPException(404, "Nenhum sensor cadastrado.")
    sensor = store.get_sensor(ids[0])
    return {
        "points": store.history(sensor["sensor_id"], sensor["height_cm"]),
        "sensor_height_cm": sensor["height_cm"],
    }


@app.get("/api/status", response_model=SensorStatusResponse)
def status(_: dict = Depends(require_user)):
    ids = store.sensor_ids()
    if not ids:
        return {"configured": False, "state": "no_data"}
    sensor = store.get_sensor(ids[0])
    latest = store.latest_reading(sensor["sensor_id"], sensor["height_cm"])
    points = store.history(sensor["sensor_id"], sensor["height_cm"])
    state = "no_data"
    if latest is not None:
        age = (datetime.now(timezone.utc) - latest["received_at"]).total_seconds()
        state = "ok" if age <= STALE_AFTER_SECONDS else "stale"
    return {
        "configured": True,
        "sensor_id": sensor["sensor_id"],
        "sensor_height_cm": sensor["height_cm"],
        "latest": latest,
        "points_24h": len(points),
        "last_received_at": sensor.get("last_received_at"),
        "state": state,
    }


static_directory = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if static_directory.exists():
    app.mount("/", StaticFiles(directory=static_directory, html=True), name="frontend")
