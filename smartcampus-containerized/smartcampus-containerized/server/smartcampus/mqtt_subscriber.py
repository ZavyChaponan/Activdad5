import json
import logging
import math
import signal
import sys
import time
import paho.mqtt.client as mqtt
from . import database
from .config import settings


logger = logging.getLogger("smartcampus.mqtt")
_stop = False


def configure_logging():
    logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def stop_handler(signum, frame):
    global _stop
    _stop = True


def as_finite_float(payload, key, minimum=0.0, maximum=100000.0):
    value = payload.get(key)
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{key} inválido") from exc
    if not math.isfinite(result) or result < minimum or result > maximum:
        raise ValueError(f"{key} fuera de rango")
    return result


def as_bool(payload, key):
    value = payload.get(key)
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    raise ValueError(f"{key} inválido")


def as_state(payload):
    value = payload.get("estado")
    if isinstance(value, int) and value in (0, 1, 2):
        return value
    raise ValueError("estado inválido")


def parse_payload(raw):
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("JSON inválido") from exc
    if not isinstance(payload, dict):
        raise ValueError("payload inválido")
    return {
        "voltaje": as_finite_float(payload, "voltaje", 0.0, 1000.0),
        "corriente": as_finite_float(payload, "corriente", 0.0, 1000.0),
        "generador_activo": as_bool(payload, "generador_activo"),
        "hay_red": as_bool(payload, "hay_red"),
        "estado": as_state(payload),
    }


def make_client():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=settings.mqtt_client_id, clean_session=True)
    client.reconnect_delay_set(min_delay=1, max_delay=30)
    client.on_connect = on_connect
    client.on_message = on_message
    client.on_disconnect = on_disconnect
    return client


def on_connect(client, userdata, flags, reason_code, properties):
    code = getattr(reason_code, "value", reason_code)
    if code != 0:
        logger.error("MQTT connection rejected: %s", reason_code)
        return
    for topic in settings.mqtt_topics:
        client.subscribe(topic, qos=1)
    logger.info("Connected to MQTT broker %s:%s", settings.mqtt_host, settings.mqtt_port)


def on_disconnect(client, userdata, disconnect_flags, reason_code, properties):
    if not _stop:
        logger.warning("MQTT disconnected: %s", reason_code)


def on_message(client, userdata, message):
    try:
        faculty = database.get_facultad_by_topic(message.topic)
        if faculty is None:
            logger.warning("Unknown topic: %s", message.topic)
            return
        payload = parse_payload(message.payload)
        database.insert_reading(faculty["id"], **payload)
        logger.info("Stored reading topic=%s voltage=%.2f current=%.2f state=%s", message.topic, payload["voltaje"], payload["corriente"], payload["estado"])
    except ValueError as exc:
        logger.warning("Rejected message topic=%s reason=%s", message.topic, exc)
    except Exception:
        logger.exception("Failed to process message topic=%s", message.topic)


def main():
    configure_logging()
    signal.signal(signal.SIGTERM, stop_handler)
    signal.signal(signal.SIGINT, stop_handler)
    database.initialize()
    client = make_client()
    while not _stop:
        try:
            client.connect(settings.mqtt_host, settings.mqtt_port, keepalive=settings.mqtt_keepalive)
            client.loop_forever()
        except Exception as exc:
            if _stop:
                break
            logger.warning("MQTT connection failed: %s", exc)
            time.sleep(3)
    client.disconnect()
    return 0


if __name__ == "__main__":
    sys.exit(main())
