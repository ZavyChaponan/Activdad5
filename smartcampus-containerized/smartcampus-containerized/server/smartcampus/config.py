from dataclasses import dataclass
from pathlib import Path
import os


def _int_env(name, default, minimum=None, maximum=None):
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} debe ser entero") from exc
    if minimum is not None and value < minimum:
        raise RuntimeError(f"{name} debe ser mayor o igual que {minimum}")
    if maximum is not None and value > maximum:
        raise RuntimeError(f"{name} debe ser menor o igual que {maximum}")
    return value


def _float_env(name, default, minimum=None, maximum=None):
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} debe ser numérico") from exc
    if minimum is not None and value < minimum:
        raise RuntimeError(f"{name} debe ser mayor o igual que {minimum}")
    if maximum is not None and value > maximum:
        raise RuntimeError(f"{name} debe ser menor o igual que {maximum}")
    return value


def _csv_env(name, default):
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return list(default)
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    db_path: Path
    model_path: Path
    mqtt_host: str
    mqtt_port: int
    mqtt_keepalive: int
    mqtt_client_id: str
    mqtt_topics: tuple[str, ...]
    allowed_origins: tuple[str, ...]
    stale_after_seconds: int
    max_history_limit: int
    max_report_description_length: int
    model_min_real_rows: int
    simulated_days: int
    log_level: str


settings = Settings(
    db_path=Path(os.getenv("SMARTCAMPUS_DB_PATH", "/data/smartcampus.db")),
    model_path=Path(os.getenv("SMARTCAMPUS_MODEL_PATH", "/data/modelo_prediccion.joblib")),
    mqtt_host=os.getenv("SMARTCAMPUS_MQTT_HOST", "broker"),
    mqtt_port=_int_env("SMARTCAMPUS_MQTT_PORT", 1883, 1, 65535),
    mqtt_keepalive=_int_env("SMARTCAMPUS_MQTT_KEEPALIVE", 60, 5, 3600),
    mqtt_client_id=os.getenv("SMARTCAMPUS_MQTT_CLIENT_ID", "smartcampus-subscriber"),
    mqtt_topics=tuple(_csv_env("SMARTCAMPUS_MQTT_TOPICS", (
        "smartcampus/facultad1/electronica",
        "smartcampus/facultad2/medicina_tropical",
        "smartcampus/facultad3/rectorado",
    ))),
    allowed_origins=tuple(_csv_env("SMARTCAMPUS_ALLOWED_ORIGINS", ())),
    stale_after_seconds=_int_env("SMARTCAMPUS_STALE_AFTER_SECONDS", 15, 1, 86400),
    max_history_limit=_int_env("SMARTCAMPUS_MAX_HISTORY_LIMIT", 1000, 1, 10000),
    max_report_description_length=_int_env("SMARTCAMPUS_MAX_REPORT_DESCRIPTION_LENGTH", 800, 0, 5000),
    model_min_real_rows=_int_env("SMARTCAMPUS_MODEL_MIN_REAL_ROWS", 200, 20, 1000000),
    simulated_days=_int_env("SMARTCAMPUS_SIMULATED_DAYS", 45, 1, 365),
    log_level=os.getenv("SMARTCAMPUS_LOG_LEVEL", "INFO").upper(),
)
