from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class LoginInput(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=8, max_length=128)


class ReadingInput(BaseModel):
    # Distancia medida pelo HC-SR04 entre o sensor e o espelho da agua (cm),
    # calculada com a velocidade do som a 20 °C.
    # O servidor converte para nivel usando a altura configurada.
    distance_cm: float = Field(gt=0, le=520)
    # Temperatura do chip ao acordar do deep sleep; so para observacao.
    chip_temp_c: float | None = Field(default=None, ge=-40, le=125)
    # Termistor no ar da cisterna; corrige a velocidade do som.
    air_temp_c: float | None = Field(default=None, ge=-40, le=125)


class SettingsInput(BaseModel):
    # Limites entre os campos sao validados em store.update_settings.
    height_cm: float = Field(allow_inf_nan=False)
    min_level_cm: float = Field(allow_inf_nan=False)
    max_level_cm: float = Field(allow_inf_nan=False)
    capacity_liters: float | None = Field(default=None, allow_inf_nan=False)
    stale_minutes: int
    air_temp_offset_c: float = Field(default=0.0, allow_inf_nan=False)


class SettingsResponse(SettingsInput):
    sensor_id: str


class LevelResponse(BaseModel):
    sensor_id: str
    distance_cm: float
    level_cm: float
    level_percent: float
    level_state: Literal["low", "normal", "high"]
    volume_liters: float | None = None
    sensor_height_cm: float
    chip_temp_c: float | None = None
    air_temp_c: float | None = None
    measured_at: datetime
    received_at: datetime


class HistoryPoint(BaseModel):
    sensor_id: str
    distance_cm: float
    level_cm: float
    level_percent: float
    level_state: Literal["low", "normal", "high"]
    volume_liters: float | None = None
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
    firmware_version: int | None = None
    firmware_published: int | None = None
