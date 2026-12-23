from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path


SESSION_SECONDS = 30 * 24 * 60 * 60
SENSOR_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
USERNAME_PATTERN = re.compile(r"^[a-z0-9._-]{3,32}$")


class DuplicateUserError(ValueError):
    pass


class InvalidCredentialsError(ValueError):
    pass


class InvalidSensorError(ValueError):
    pass


class InvalidReadingError(ValueError):
    pass


class DuplicateReadingError(ValueError):
    pass


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")


def _parse_iso(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def database_path() -> Path:
    configured = os.getenv("MEDIDOR_DB_PATH")
    if configured:
        return Path(configured)
    data_dir = Path(os.getenv("MEDIDOR_DATA_DIR", Path(__file__).resolve().parents[2] / "runtime"))
    return data_dir / "medidor.sqlite3"


def connect() -> sqlite3.Connection:
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    return connection


def initialize_database() -> None:
    with connect() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL,
                last_login_at TEXT
            );

            CREATE TABLE IF NOT EXISTS user_sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                created_at TEXT NOT NULL,
                expires_at INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sensors (
                id INTEGER PRIMARY KEY,
                sensor_id TEXT NOT NULL UNIQUE,
                token_hash TEXT NOT NULL UNIQUE,
                height_cm REAL NOT NULL,
                created_at TEXT NOT NULL,
                last_received_at TEXT
            );

            CREATE TABLE IF NOT EXISTS readings (
                id INTEGER PRIMARY KEY,
                sensor_id TEXT NOT NULL REFERENCES sensors(sensor_id) ON DELETE CASCADE,
                distance_cm REAL NOT NULL,
                measured_at TEXT NOT NULL,
                received_at TEXT NOT NULL,
                UNIQUE(sensor_id, measured_at)
            );
            CREATE INDEX IF NOT EXISTS readings_sensor_time
                ON readings(sensor_id, received_at DESC);
            """
        )


# --- Senhas e sessoes (padrao scrypt + token hasheado, como no BombaWeb) ---

def hash_password(password: str) -> str:
    if len(password) < 8 or len(password) > 128:
        raise ValueError("A senha deve ter entre 8 e 128 caracteres.")
    salt = secrets.token_bytes(16)
    derived = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return "scrypt$16384$8$1${}${}".format(
        base64.urlsafe_b64encode(salt).decode(),
        base64.urlsafe_b64encode(derived).decode(),
    )


def verify_password_hash(value: str, encoded: str) -> bool:
    try:
        algorithm, n, r, p, salt_text, expected_text = encoded.split("$", 5)
        if algorithm != "scrypt":
            return False
        salt = base64.urlsafe_b64decode(salt_text.encode())
        expected = base64.urlsafe_b64decode(expected_text.encode())
        actual = hashlib.scrypt(
            value.encode(), salt=salt, n=int(n), r=int(r), p=int(p), dklen=len(expected)
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def _token() -> tuple[str, str]:
    raw = secrets.token_urlsafe(32)
    return raw, hashlib.sha256(raw.encode()).hexdigest()


def _token_hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def create_user(username: str, password: str) -> int:
    normalized = username.strip().lower()
    if not USERNAME_PATTERN.fullmatch(normalized):
        raise ValueError("Usuario invalido: use 3 a 32 letras, numeros, ponto, traco ou underscore.")
    with connect() as connection:
        try:
            cursor = connection.execute(
                "INSERT INTO users (username, password_hash, created_at) VALUES (?, ?, ?)",
                (normalized, hash_password(password), _iso(_now())),
            )
        except sqlite3.IntegrityError as exc:
            raise DuplicateUserError("Nome de usuario ja cadastrado.") from exc
        return int(cursor.lastrowid)


def authenticate_user(username: str, password: str) -> tuple[dict, str] | None:
    with connect() as connection:
        row = connection.execute(
            "SELECT * FROM users WHERE username = ? COLLATE NOCASE",
            (username.strip().lower(),),
        ).fetchone()
        if row is None or not verify_password_hash(password, row["password_hash"]):
            return None
        raw, digest = _token()
        connection.execute(
            "UPDATE users SET last_login_at = ? WHERE id = ?",
            (_iso(_now()), row["id"]),
        )
        connection.execute(
            "INSERT INTO user_sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (digest, row["id"], _iso(_now()), int(_now().timestamp()) + SESSION_SECONDS),
        )
        return {"id": row["id"], "username": row["username"]}, raw


def create_session(user_id: int) -> str:
    raw, digest = _token()
    with connect() as connection:
        connection.execute(
            "INSERT INTO user_sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (digest, user_id, _iso(_now()), int(_now().timestamp()) + SESSION_SECONDS),
        )
    return raw


def get_session(raw_token: str | None) -> dict | None:
    if not raw_token:
        return None
    with connect() as connection:
        row = connection.execute(
            "SELECT u.id, u.username FROM user_sessions s "
            "JOIN users u ON u.id = s.user_id "
            "WHERE s.token_hash = ? AND s.expires_at > ?",
            (_token_hash(raw_token), int(_now().timestamp())),
        ).fetchone()
        return {"id": row["id"], "username": row["username"]} if row else None


def delete_session(raw_token: str | None) -> None:
    if not raw_token:
        return
    with connect() as connection:
        connection.execute(
            "DELETE FROM user_sessions WHERE token_hash = ?", (_token_hash(raw_token),)
        )


# --- Sensores (token de dispositivo) ---

def create_sensor(sensor_id: str, height_cm: float) -> str:
    if not SENSOR_ID_PATTERN.fullmatch(sensor_id or ""):
        raise InvalidSensorError("sensor_id invalido: 1 a 64 caracteres alfanumericos, ponto, traco ou underscore.")
    if not 0 < height_cm <= 1000:
        raise InvalidSensorError("height_cm deve estar entre 0 e 1000 cm.")
    raw, digest = _token()
    with connect() as connection:
        try:
            connection.execute(
                "INSERT INTO sensors (sensor_id, token_hash, height_cm, created_at) VALUES (?, ?, ?, ?)",
                (sensor_id, digest, height_cm, _iso(_now())),
            )
        except sqlite3.IntegrityError as exc:
            raise InvalidSensorError("sensor_id ja cadastrado.") from exc
    return raw


def find_sensor_by_token(raw_token: str) -> dict | None:
    with connect() as connection:
        row = connection.execute(
            "SELECT * FROM sensors WHERE token_hash = ?", (_token_hash(raw_token),)
        ).fetchone()
        return dict(row) if row else None


def get_sensor(sensor_id: str) -> dict | None:
    with connect() as connection:
        row = connection.execute(
            "SELECT sensor_id, height_cm, created_at, last_received_at FROM sensors WHERE sensor_id = ?",
            (sensor_id,),
        ).fetchone()
        return dict(row) if row else None


def sensor_ids() -> list[str]:
    with connect() as connection:
        return [row["sensor_id"] for row in connection.execute("SELECT sensor_id FROM sensors ORDER BY sensor_id")]


# --- Leituras ---

def _validate_distance(distance_cm: float) -> float:
    if not 0 < distance_cm <= 520:
        raise InvalidReadingError("distance_cm deve estar entre 0 e 520 cm.")
    return round(float(distance_cm), 2)


def _level(distance_cm: float, height_cm: float) -> tuple[float, float]:
    level_cm = round(max(0.0, height_cm - distance_cm), 2)
    return level_cm, round(level_cm / height_cm * 100.0, 2)


def _row_to_reading(row: sqlite3.Row, height_cm: float) -> dict:
    level_cm, level_percent = _level(row["distance_cm"], height_cm)
    return {
        "sensor_id": row["sensor_id"],
        "distance_cm": row["distance_cm"],
        "level_cm": level_cm,
        "level_percent": level_percent,
        "sensor_height_cm": height_cm,
        "measured_at": _parse_iso(row["measured_at"]),
        "received_at": _parse_iso(row["received_at"]),
    }


def insert_reading(sensor: dict, distance_cm: float, measured_at: datetime | None = None) -> dict:
    distance = _validate_distance(distance_cm)
    measured = (measured_at or _now()).astimezone(timezone.utc)
    with connect() as connection:
        try:
            connection.execute(
                "INSERT INTO readings (sensor_id, distance_cm, measured_at, received_at) VALUES (?, ?, ?, ?)",
                (sensor["sensor_id"], distance, _iso(measured), _iso(_now())),
            )
        except sqlite3.IntegrityError as exc:
            raise DuplicateReadingError("Leitura duplicada para o mesmo instante.") from exc
        connection.execute(
            "UPDATE sensors SET last_received_at = ? WHERE sensor_id = ?",
            (_iso(_now()), sensor["sensor_id"]),
        )
        row = connection.execute(
            "SELECT * FROM readings WHERE sensor_id = ? AND measured_at = ?",
            (sensor["sensor_id"], _iso(measured)),
        ).fetchone()
    return _row_to_reading(row, sensor["height_cm"])


def latest_reading(sensor_id: str, height_cm: float) -> dict | None:
    with connect() as connection:
        row = connection.execute(
            "SELECT * FROM readings WHERE sensor_id = ? ORDER BY received_at DESC, id DESC LIMIT 1",
            (sensor_id,),
        ).fetchone()
    return _row_to_reading(row, height_cm) if row else None


def history(sensor_id: str, height_cm: float, since: datetime | None = None) -> list[dict]:
    since = (since or _now() - timedelta(hours=24)).astimezone(timezone.utc)
    with connect() as connection:
        rows = connection.execute(
            "SELECT * FROM readings WHERE sensor_id = ? AND received_at >= ? ORDER BY received_at ASC, id ASC",
            (sensor_id, _iso(since)),
        ).fetchall()
    return [_row_to_reading(row, height_cm) for row in rows]
