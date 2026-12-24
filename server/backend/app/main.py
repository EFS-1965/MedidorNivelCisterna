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
    SettingsInput,
    SettingsResponse,
)

USER_COOKIE = "medidor_user_session"


def _secure_cookies() -> bool:
    return os.getenv("MEDIDOR_SECURE_COOKIES", "0") == "1"


def _cookie_path() -> str:
    # Restringe o cookie ao subcaminho quando o dominio e compartilhado.
    return os.getenv("MEDIDOR_COOKIE_PATH", "/")


def _set_session_cookie(response: Response, raw_token: str) -> None:
    response.set_cookie(
        USER_COOKIE,
        raw_token,
        max_age=store.SESSION_SECONDS,
        httponly=True,
        secure=_secure_cookies(),
        samesite="strict",
        path=_cookie_path(),
    )


def _delete_session_cookie(response: Response) -> None:
    response.delete_cookie(USER_COOKIE, path=_cookie_path(), secure=_secure_cookies(), samesite="strict")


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
    allow_methods=["GET", "POST", "PUT"],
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


# --- Usuarios (contas criadas so por backend.app.admin user-add) ---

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
def ingest_reading(
    data: ReadingInput,
    response: Response,
    sensor: dict = Depends(require_device),
    x_firmware_version: int | None = Header(default=None, ge=0, lt=10**9),
):
    try:
        reading = store.insert_reading(
            sensor, data.distance_cm, chip_temp_c=data.chip_temp_c, air_temp_c=data.air_temp_c
        )
    except store.InvalidReadingError as exc:
        raise HTTPException(422, str(exc)) from exc
    except store.DuplicateReadingError as exc:
        raise HTTPException(409, str(exc)) from exc
    if x_firmware_version is not None:
        if x_firmware_version != sensor["firmware_version"]:
            store.record_firmware_version(sensor["sensor_id"], x_firmware_version)
        available = store.latest_firmware_version()
        if available is not None and available > x_firmware_version:
            response.headers["X-Firmware-Available"] = str(available)
    return reading


@app.get("/api/firmware/{version}")
def download_firmware(version: int, _: dict = Depends(require_device)):
    firmware = store.get_firmware(version)
    if firmware is None:
        raise HTTPException(404, "Versão não publicada.")
    image, md5 = firmware
    # A placa confere o x-MD5 antes de trocar de versao.
    return Response(
        image,
        media_type="application/octet-stream",
        headers={"x-MD5": md5, "Cache-Control": "no-store"},
    )


# --- Leitura atual, historico e parametros (web) ---

def _current_sensor() -> dict:
    ids = store.sensor_ids()
    if not ids:
        raise HTTPException(404, "Nenhum sensor cadastrado.")
    return store.get_sensor(ids[0])


@app.get("/api/settings", response_model=SettingsResponse)
def read_settings(_: dict = Depends(require_user)):
    return _current_sensor()


@app.put("/api/settings", response_model=SettingsResponse)
def change_settings(data: SettingsInput, _: dict = Depends(require_user)):
    try:
        return store.update_settings(_current_sensor()["sensor_id"], **data.model_dump())
    except store.InvalidSettingsError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get("/api/level", response_model=LevelResponse)
def current_level(_: dict = Depends(require_user)):
    sensor = _current_sensor()
    latest = store.latest_reading(sensor)
    if latest is None:
        raise HTTPException(404, "Nenhuma leitura recebida ainda.")
    return latest


@app.get("/api/history", response_model=HistoryResponse)
def history(_: dict = Depends(require_user)):
    sensor = _current_sensor()
    return {
        "points": store.history(sensor),
        "sensor_height_cm": sensor["height_cm"],
    }


@app.get("/api/status", response_model=SensorStatusResponse)
def status(_: dict = Depends(require_user)):
    ids = store.sensor_ids()
    if not ids:
        return {"configured": False, "state": "no_data"}
    sensor = store.get_sensor(ids[0])
    latest = store.latest_reading(sensor)
    points = store.history(sensor)
    state = "no_data"
    if latest is not None:
        age = (datetime.now(timezone.utc) - latest["received_at"]).total_seconds()
        state = "ok" if age <= sensor["stale_minutes"] * 60 else "stale"
    return {
        "configured": True,
        "sensor_id": sensor["sensor_id"],
        "sensor_height_cm": sensor["height_cm"],
        "latest": latest,
        "points_24h": len(points),
        "last_received_at": sensor.get("last_received_at"),
        "state": state,
        "firmware_version": sensor["firmware_version"],
        "firmware_published": store.latest_firmware_version(),
    }


static_directory = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if static_directory.exists():
    app.mount("/", StaticFiles(directory=static_directory, html=True), name="frontend")
