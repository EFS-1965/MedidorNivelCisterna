from __future__ import annotations

import base64
import hashlib
import hmac
import math
import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path


SESSION_SECONDS = 30 * 24 * 60 * 60
SENSOR_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
USERNAME_PATTERN = re.compile(r"^[a-z0-9._-]{3,32}$")


# Parametros ajustaveis pelo painel, alem de height_cm (altura do sensor).
# max_level_cm nulo = cisterna cheia na altura do sensor.
SETTINGS_COLUMNS = {
    "min_level_cm": "REAL NOT NULL DEFAULT 0",
    "max_level_cm": "REAL",
    "capacity_liters": "REAL",
    "stale_minutes": "INTEGER NOT NULL DEFAULT 10",
    "air_temp_offset_c": "REAL NOT NULL DEFAULT 0",  # somado a leitura do termistor
    "firmware_version": "INTEGER",  # informada pela placa, nao editavel
}

FIRMWARE_MAX_BYTES = 0x140000  # area de programa da placa (particao app0/app1)
FIRMWARE_KEEP = 3
FIRMWARE_MARK = re.compile(rb"MEDIDOR_FW_VERSION=(\d{1,9});")


class DuplicateUserError(ValueError):
    pass


class InvalidCredentialsError(ValueError):
    pass


class InvalidSensorError(ValueError):
    pass


class InvalidSettingsError(ValueError):
    pass


class InvalidFirmwareError(ValueError):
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

            CREATE TABLE IF NOT EXISTS firmware (
                version INTEGER PRIMARY KEY,
                image BLOB NOT NULL,
                md5 TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        # Bancos criados antes dos parametros: acrescenta as colunas que faltam.
        existing = {row["name"] for row in connection.execute("PRAGMA table_info(sensors)")}
        for name, definition in SETTINGS_COLUMNS.items():
            if name not in existing:
                connection.execute(f"ALTER TABLE sensors ADD COLUMN {name} {definition}")
        existing = {row["name"] for row in connection.execute("PRAGMA table_info(readings)")}
        for name in ("chip_temp_c", "air_temp_c"):
            if name not in existing:
                connection.execute(f"ALTER TABLE readings ADD COLUMN {name} REAL")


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


def set_password(username: str, password: str) -> bool:
    """Troca a senha e encerra as sessoes abertas do usuario."""
    encoded = hash_password(password)
    with connect() as connection:
        row = connection.execute(
            "SELECT id FROM users WHERE username = ? COLLATE NOCASE", (username.strip().lower(),)
        ).fetchone()
        if row is None:
            return False
        connection.execute("UPDATE users SET password_hash = ? WHERE id = ?", (encoded, row["id"]))
        connection.execute("DELETE FROM user_sessions WHERE user_id = ?", (row["id"],))
    return True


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
        return _sensor_dict(row) if row else None


def _sensor_dict(row: sqlite3.Row) -> dict:
    sensor = dict(row)
    if sensor["max_level_cm"] is None:
        sensor["max_level_cm"] = sensor["height_cm"]
    return sensor


def get_sensor(sensor_id: str) -> dict | None:
    with connect() as connection:
        row = connection.execute(
            "SELECT sensor_id, height_cm, min_level_cm, max_level_cm, capacity_liters, "
            "stale_minutes, air_temp_offset_c, firmware_version, created_at, last_received_at FROM sensors WHERE sensor_id = ?",
            (sensor_id,),
        ).fetchone()
        return _sensor_dict(row) if row else None


def update_settings(
    sensor_id: str,
    *,
    height_cm: float,
    min_level_cm: float,
    max_level_cm: float,
    capacity_liters: float | None,
    stale_minutes: int,
    air_temp_offset_c: float = 0.0,
) -> dict:
    if not 0 < height_cm <= 520:
        raise InvalidSettingsError("A altura do sensor deve estar entre 0 e 520 cm (alcance do HC-SR04).")
    if max_level_cm > height_cm:
        raise InvalidSettingsError("A altura máxima da água não pode passar da altura do sensor.")
    if not 0 <= min_level_cm < max_level_cm:
        raise InvalidSettingsError("A altura mínima da água deve ser menor que a máxima.")
    if capacity_liters is not None and capacity_liters <= 0:
        raise InvalidSettingsError("A capacidade deve ser maior que zero.")
    if not 1 <= stale_minutes <= 1440:
        raise InvalidSettingsError("O aviso de falta de leitura deve ficar entre 1 e 1440 minutos.")
    if not -10 <= air_temp_offset_c <= 10:
        raise InvalidSettingsError("O ajuste do termistor deve ficar entre -10 e 10 °C.")
    with connect() as connection:
        connection.execute(
            "UPDATE sensors SET height_cm = ?, min_level_cm = ?, max_level_cm = ?, "
            "capacity_liters = ?, stale_minutes = ?, air_temp_offset_c = ? WHERE sensor_id = ?",
            (height_cm, min_level_cm, max_level_cm, capacity_liters, stale_minutes, air_temp_offset_c, sensor_id),
        )
    return get_sensor(sensor_id)


def sensor_ids() -> list[str]:
    with connect() as connection:
        return [row["sensor_id"] for row in connection.execute("SELECT sensor_id FROM sensors ORDER BY sensor_id")]


# --- Firmware (atualizacao pelo WiFi) ---

def publish_firmware(image: bytes) -> int:
    """Valida a imagem do ESP32-C3 e a oferece as placas. Devolve a versao."""
    if len(image) > FIRMWARE_MAX_BYTES:
        raise InvalidFirmwareError("Arquivo maior que a area de programa da placa.")
    # Cabecalho: 0xE9, chip 5 (ESP32-C3) nos bytes 12-13, SHA-256 no fim (byte 23).
    if len(image) < 64 or image[0] != 0xE9 or image[12:14] != b"\x05\x00" or image[23] != 1:
        raise InvalidFirmwareError("O arquivo nao e um firmware de ESP32-C3.")
    if hashlib.sha256(image[:-32]).digest() != image[-32:]:
        raise InvalidFirmwareError("Arquivo incompleto ou corrompido.")
    versions = set(FIRMWARE_MARK.findall(image))
    if len(versions) != 1:
        raise InvalidFirmwareError("O firmware nao informa a propria versao.")
    version = int(versions.pop())
    with connect() as connection:
        latest = connection.execute("SELECT MAX(version) FROM firmware").fetchone()[0]
        if latest is not None and version <= latest:
            raise InvalidFirmwareError(
                f"A versao {version} nao e maior que a ja publicada ({latest}): aumente FIRMWARE_VERSION."
            )
        connection.execute(
            "INSERT INTO firmware (version, image, md5, created_at) VALUES (?, ?, ?, ?)",
            (version, image, hashlib.md5(image).hexdigest(), _iso(_now())),
        )
        connection.execute(
            "DELETE FROM firmware WHERE version NOT IN "
            "(SELECT version FROM firmware ORDER BY version DESC LIMIT ?)",
            (FIRMWARE_KEEP,),
        )
    return version


def latest_firmware_version() -> int | None:
    with connect() as connection:
        return connection.execute("SELECT MAX(version) FROM firmware").fetchone()[0]


def get_firmware(version: int) -> tuple[bytes, str] | None:
    with connect() as connection:
        row = connection.execute(
            "SELECT image, md5 FROM firmware WHERE version = ?", (version,)
        ).fetchone()
    return (row["image"], row["md5"]) if row else None


def record_firmware_version(sensor_id: str, version: int) -> None:
    with connect() as connection:
        connection.execute(
            "UPDATE sensors SET firmware_version = ? WHERE sensor_id = ?", (version, sensor_id)
        )


# --- Leituras ---

def _validate_distance(distance_cm: float) -> float:
    if not 0 < distance_cm <= 520:
        raise InvalidReadingError("distance_cm deve estar entre 0 e 520 cm.")
    return round(float(distance_cm), 2)


def _correct_distance(distance_cm: float, air_temp_c: float | None) -> float:
    """A placa calcula a 343 m/s (ar a 20 °C); ajusta para a temperatura medida."""
    if air_temp_c is None:
        return distance_cm
    return round(distance_cm * math.sqrt((air_temp_c + 273.15) / 293.15), 2)


def _row_to_reading(row: sqlite3.Row, sensor: dict) -> dict:
    """Converte a distancia em nivel com os parametros atuais do sensor.

    Ficam gravados so os valores brutos (distancia a 20 °C e termistor): ao
    mudar um parametro, o historico e recalculado. O volume supoe secao constante (paredes verticais).
    """
    height_cm, max_level_cm = sensor["height_cm"], sensor["max_level_cm"]
    air_temp_c = row["air_temp_c"]
    if air_temp_c is not None:
        air_temp_c = round(air_temp_c + sensor["air_temp_offset_c"], 2)
    distance_cm = _correct_distance(row["distance_cm"], air_temp_c)
    level_cm = round(max(0.0, height_cm - distance_cm), 2)
    fraction = min(1.0, level_cm / max_level_cm)
    if level_cm > max_level_cm:
        level_state = "high"
    elif level_cm < sensor["min_level_cm"]:
        level_state = "low"
    else:
        level_state = "normal"
    capacity = sensor["capacity_liters"]
    return {
        "sensor_id": row["sensor_id"],
        "distance_cm": distance_cm,
        "level_cm": level_cm,
        "level_percent": round(fraction * 100.0, 2),
        "level_state": level_state,
        "volume_liters": None if capacity is None else round(fraction * capacity, 1),
        "sensor_height_cm": height_cm,
        "chip_temp_c": row["chip_temp_c"],
        "air_temp_c": air_temp_c,
        "measured_at": _parse_iso(row["measured_at"]),
        "received_at": _parse_iso(row["received_at"]),
    }


def insert_reading(
    sensor: dict,
    distance_cm: float,
    measured_at: datetime | None = None,
    chip_temp_c: float | None = None,
    air_temp_c: float | None = None,
) -> dict:
    distance = _validate_distance(distance_cm)
    measured = (measured_at or _now()).astimezone(timezone.utc)
    with connect() as connection:
        try:
            connection.execute(
                "INSERT INTO readings (sensor_id, distance_cm, measured_at, received_at, chip_temp_c, air_temp_c) VALUES (?, ?, ?, ?, ?, ?)",
                (sensor["sensor_id"], distance, _iso(measured), _iso(_now()), chip_temp_c, air_temp_c),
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
    return _row_to_reading(row, sensor)


def latest_reading(sensor: dict) -> dict | None:
    with connect() as connection:
        row = connection.execute(
            "SELECT * FROM readings WHERE sensor_id = ? ORDER BY received_at DESC, id DESC LIMIT 1",
            (sensor["sensor_id"],),
        ).fetchone()
    return _row_to_reading(row, sensor) if row else None


def history(sensor: dict, since: datetime | None = None) -> list[dict]:
    since = (since or _now() - timedelta(hours=24)).astimezone(timezone.utc)
    with connect() as connection:
        rows = connection.execute(
            "SELECT * FROM readings WHERE sensor_id = ? AND received_at >= ? ORDER BY received_at ASC, id ASC",
            (sensor["sensor_id"], _iso(since)),
        ).fetchall()
    return [_row_to_reading(row, sensor) for row in rows]
