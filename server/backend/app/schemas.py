from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class UserRegistrationInput(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=128)


class LoginInput(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=128)


class ReadingInput(BaseModel):
    # Distancia medida pelo HC-SR04 entre o sensor e o espelho da agua (cm).
    # O servidor converte para nivel usando a altura configurada.
    distance_cm: float = Field(gt=0, le=520)


class LevelResponse(BaseModel):
    sensor_id: str
    distance_cm: float
    level_cm: float
    level_percent: float
    sensor_height_cm: float
    measured_at: datetime
    received_at: datetime


class HistoryPoint(BaseModel):
    sensor_id: str
    distance_cm: float
    level_cm: float
    level_percent: float
    measured_at: datetime
    received_at: datetime


class HistoryResponse(BaseModel):
    points: list[HistoryPoint]
    sensor_height_cm: float


class SensorStatusResponse(BaseModel):
    configured: bool
    sensor_id: str | None = None
    sensor_height_cm: float | None = None
    latest: LevelResponse | None = None
    points_24h: int = 0
    last_received_at: datetime | None = None
    state: Literal["ok", "stale", "no_data"] = "no_data"
