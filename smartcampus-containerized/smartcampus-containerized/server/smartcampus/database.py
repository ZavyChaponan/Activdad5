import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from .config import settings


FACULTADES_SEED = (
    ("Ing. Electronica", "smartcampus/facultad1/electronica", -12.0560, -77.0840, 0),
    ("Medicina Tropical", "smartcampus/facultad2/medicina_tropical", -12.0545, -77.0855, 1),
    ("Rectorado", "smartcampus/facultad3/rectorado", -12.0568, -77.0830, 1),
)


def utc_now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _ensure_parent(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)


def connect():
    _ensure_parent(settings.db_path)
    conn = sqlite3.connect(settings.db_path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute("PRAGMA busy_timeout = 10000")
    return conn


@contextmanager
def connection():
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def initialize():
    with connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS facultades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT UNIQUE NOT NULL,
                topico_mqtt TEXT UNIQUE NOT NULL,
                latitud REAL NOT NULL,
                longitud REAL NOT NULL,
                tiene_generador INTEGER NOT NULL DEFAULT 0 CHECK (tiene_generador IN (0, 1))
            );
            CREATE TABLE IF NOT EXISTS lecturas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                facultad_id INTEGER NOT NULL,
                voltaje REAL NOT NULL CHECK (voltaje >= 0),
                corriente REAL NOT NULL CHECK (corriente >= 0),
                generador_activo INTEGER NOT NULL CHECK (generador_activo IN (0, 1)),
                hay_red INTEGER NOT NULL CHECK (hay_red IN (0, 1)),
                estado INTEGER NOT NULL CHECK (estado IN (0, 1, 2)),
                fecha_hora TEXT NOT NULL,
                FOREIGN KEY (facultad_id) REFERENCES facultades(id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS reportes_falla (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                facultad_id INTEGER NOT NULL,
                tipo_falla TEXT NOT NULL,
                descripcion TEXT NOT NULL DEFAULT '',
                estado_reporte TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado_reporte IN ('pendiente', 'en_proceso', 'atendido')),
                fecha_hora TEXT NOT NULL,
                FOREIGN KEY (facultad_id) REFERENCES facultades(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_lecturas_facultad_fecha ON lecturas (facultad_id, fecha_hora DESC);
            CREATE INDEX IF NOT EXISTS idx_reportes_estado_fecha ON reportes_falla (estado_reporte, fecha_hora DESC);
            """
        )
        conn.executemany(
            """
            INSERT INTO facultades (nombre, topico_mqtt, latitud, longitud, tiene_generador)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(nombre) DO UPDATE SET
                topico_mqtt = excluded.topico_mqtt,
                latitud = excluded.latitud,
                longitud = excluded.longitud,
                tiene_generador = excluded.tiene_generador
            """,
            FACULTADES_SEED,
        )


def row_to_dict(row):
    return dict(row) if row is not None else None


def list_facultades():
    with connection() as conn:
        rows = conn.execute("SELECT * FROM facultades ORDER BY id ASC").fetchall()
    return [dict(row) for row in rows]


def get_facultad(facultad_id):
    with connection() as conn:
        row = conn.execute("SELECT * FROM facultades WHERE id = ?", (facultad_id,)).fetchone()
    return row_to_dict(row)


def get_facultad_by_topic(topic):
    with connection() as conn:
        row = conn.execute("SELECT * FROM facultades WHERE topico_mqtt = ?", (topic,)).fetchone()
    return row_to_dict(row)


def insert_reading(facultad_id, voltaje, corriente, generador_activo, hay_red, estado):
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO lecturas (facultad_id, voltaje, corriente, generador_activo, hay_red, estado, fecha_hora)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                facultad_id,
                float(voltaje),
                float(corriente),
                int(bool(generador_activo)),
                int(bool(hay_red)),
                int(estado),
                utc_now_iso(),
            ),
        )


def get_current_state():
    now = datetime.now(timezone.utc)
    with connection() as conn:
        rows = conn.execute(
            """
            SELECT f.id AS facultad_id, f.nombre, f.latitud, f.longitud, f.tiene_generador,
                   l.voltaje, l.corriente, l.generador_activo, l.hay_red, l.estado, l.fecha_hora
            FROM facultades f
            LEFT JOIN lecturas l ON l.id = (
                SELECT id FROM lecturas WHERE facultad_id = f.id ORDER BY fecha_hora DESC LIMIT 1
            )
            ORDER BY f.id ASC
            """
        ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        timestamp = item.get("fecha_hora")
        if timestamp:
            try:
                age = max(0, int((now - datetime.fromisoformat(timestamp)).total_seconds()))
            except ValueError:
                age = None
        else:
            age = None
        item["segundos_desde_lectura"] = age
        item["telemetria_activa"] = age is not None and age <= settings.stale_after_seconds
        result.append(item)
    return result


def get_history(facultad_id, limit=200):
    safe_limit = max(1, min(int(limit), settings.max_history_limit))
    with connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM lecturas WHERE facultad_id = ?
            ORDER BY fecha_hora DESC LIMIT ?
            """,
            (facultad_id, safe_limit),
        ).fetchall()
    return [dict(row) for row in reversed(rows)]


def get_full_history():
    with connection() as conn:
        rows = conn.execute(
            """
            SELECT l.*, f.nombre AS facultad_nombre
            FROM lecturas l
            JOIN facultades f ON f.id = l.facultad_id
            ORDER BY l.facultad_id ASC, l.fecha_hora ASC
            """
        ).fetchall()
    return [dict(row) for row in rows]


def insert_report(facultad_id, tipo_falla, descripcion):
    with connection() as conn:
        conn.execute(
            """
            INSERT INTO reportes_falla (facultad_id, tipo_falla, descripcion, fecha_hora)
            VALUES (?, ?, ?, ?)
            """,
            (facultad_id, tipo_falla, descripcion, utc_now_iso()),
        )


def get_reports(estado_reporte=None):
    with connection() as conn:
        if estado_reporte:
            rows = conn.execute(
                """
                SELECT r.*, f.nombre AS facultad_nombre
                FROM reportes_falla r
                JOIN facultades f ON f.id = r.facultad_id
                WHERE r.estado_reporte = ?
                ORDER BY r.fecha_hora DESC
                """,
                (estado_reporte,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT r.*, f.nombre AS facultad_nombre
                FROM reportes_falla r
                JOIN facultades f ON f.id = r.facultad_id
                ORDER BY r.fecha_hora DESC
                """
            ).fetchall()
    return [dict(row) for row in rows]


def update_report_status(report_id, status):
    with connection() as conn:
        cur = conn.execute(
            "UPDATE reportes_falla SET estado_reporte = ? WHERE id = ?",
            (status, report_id),
        )
    return cur.rowcount > 0
