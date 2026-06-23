import logging
import math
from datetime import datetime
from flask import Flask, jsonify, request
from flask_cors import CORS
import pandas as pd
from . import database
from .config import settings
from . import prediccion


ALLOWED_REPORT_TYPES = {
    "Corte total de energía",
    "Falla en tomacorrientes",
    "Luz intermitente",
    "Equipo de laboratorio sin alimentación",
    "Otro",
}
ALLOWED_REPORT_STATUS = {"pendiente", "en_proceso", "atendido"}


def create_app():
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    database.initialize()
    flask_app = Flask(__name__)
    flask_app.config.update(JSON_SORT_KEYS=False, MAX_CONTENT_LENGTH=16 * 1024)
    if settings.allowed_origins:
        CORS(flask_app, origins=list(settings.allowed_origins), max_age=600)
    register_routes(flask_app)
    return flask_app


def error(message, status):
    return jsonify({"error": message}), status


def require_json():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None
    return payload


def bounded_text(value, field, min_length=1, max_length=120):
    if not isinstance(value, str):
        raise ValueError(f"{field} debe ser texto")
    text = " ".join(value.strip().split())
    if len(text) < min_length:
        raise ValueError(f"{field} es obligatorio")
    if len(text) > max_length:
        raise ValueError(f"{field} excede {max_length} caracteres")
    return text


def bounded_description(value):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError("descripcion debe ser texto")
    text = value.strip()
    if len(text) > settings.max_report_description_length:
        raise ValueError(f"descripcion excede {settings.max_report_description_length} caracteres")
    return text


def register_routes(flask_app):
    @flask_app.get("/health")
    def health():
        return jsonify({"status": "ok"})

    @flask_app.get("/api/estado")
    def estado_actual():
        return jsonify(database.get_current_state())

    @flask_app.get("/api/facultades")
    def facultades():
        return jsonify(database.list_facultades())

    @flask_app.get("/api/historico/<int:facultad_id>")
    def historico(facultad_id):
        if database.get_facultad(facultad_id) is None:
            return error("Facultad no encontrada", 404)
        limit = request.args.get("limite", default=200, type=int)
        return jsonify(database.get_history(facultad_id, limit))

    @flask_app.get("/api/prediccion/<int:facultad_id>")
    def prediccion_riesgo(facultad_id):
        facultad = database.get_facultad(facultad_id)
        if facultad is None:
            return error("Facultad no encontrada", 404)
        historico_reciente = database.get_history(facultad_id, limit=5)
        if not historico_reciente:
            return jsonify({"riesgo_corte": None, "mensaje": "Sin lecturas"})
        ultima = historico_reciente[-1]
        voltajes = [float(row["voltaje"]) for row in historico_reciente]
        varianza_voltaje = pd.Series(voltajes).std() if len(voltajes) > 1 else 0.0
        if math.isnan(varianza_voltaje):
            varianza_voltaje = 0.0
        ahora = datetime.now()
        riesgo = prediccion.predict_risk(
            facultad=facultad["nombre"],
            hora=ahora.hour,
            dia_semana=ahora.weekday(),
            voltaje=float(ultima["voltaje"]),
            corriente=float(ultima["corriente"]),
            varianza_voltaje=float(varianza_voltaje),
            generador_activo=int(ultima["generador_activo"]),
        )
        return jsonify({
            "facultad_id": facultad_id,
            "facultad_nombre": facultad["nombre"],
            "riesgo_corte": round(riesgo, 4),
            "riesgo_porcentaje": f"{riesgo * 100:.1f}%",
            "nivel": "alto" if riesgo > 0.6 else "medio" if riesgo > 0.3 else "bajo",
        })

    @flask_app.post("/api/reportes")
    def crear_reporte():
        payload = require_json()
        if payload is None:
            return error("JSON inválido", 400)
        try:
            facultad_id = int(payload.get("facultad_id"))
            tipo_falla = bounded_text(payload.get("tipo_falla"), "tipo_falla", 1, 80)
            descripcion = bounded_description(payload.get("descripcion", ""))
        except (TypeError, ValueError) as exc:
            return error(str(exc), 400)
        if tipo_falla not in ALLOWED_REPORT_TYPES:
            return error("tipo_falla inválido", 400)
        if database.get_facultad(facultad_id) is None:
            return error("Facultad no encontrada", 404)
        database.insert_report(facultad_id, tipo_falla, descripcion)
        return jsonify({"mensaje": "Reporte registrado"}), 201

    @flask_app.get("/api/reportes")
    def listar_reportes():
        estado_reporte = request.args.get("estado")
        if estado_reporte and estado_reporte not in ALLOWED_REPORT_STATUS:
            return error("estado inválido", 400)
        return jsonify(database.get_reports(estado_reporte))

    @flask_app.put("/api/reportes/<int:reporte_id>")
    def actualizar_reporte(reporte_id):
        payload = require_json()
        if payload is None:
            return error("JSON inválido", 400)
        nuevo_estado = payload.get("estado_reporte")
        if nuevo_estado not in ALLOWED_REPORT_STATUS:
            return error("estado_reporte inválido", 400)
        if not database.update_report_status(reporte_id, nuevo_estado):
            return error("Reporte no encontrado", 404)
        return jsonify({"mensaje": "Reporte actualizado"})

    @flask_app.errorhandler(404)
    def not_found(_):
        return error("Recurso no encontrado", 404)

    @flask_app.errorhandler(413)
    def too_large(_):
        return error("Payload demasiado grande", 413)

    @flask_app.errorhandler(Exception)
    def unhandled(exc):
        flask_app.logger.exception("Unhandled error: %s", exc)
        return error("Error interno", 500)


app = create_app()
