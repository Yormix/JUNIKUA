import json
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class NodoConfig:
    nodo_id: str
    lat: float
    lng: float


def _cargar_nodos():
    crudo = os.getenv("JANIKUA_NODOS")
    if crudo:
        datos = json.loads(crudo)
        return [NodoConfig(str(n["nodo_id"]), float(n["lat"]), float(n["lng"])) for n in datos]
    return [
        NodoConfig("Receptor 1", 19.4320, -99.1340),
    ]


DB_PATH = Path(os.getenv("JANIKUA_DB", str(BASE_DIR / "janikua.db")))
DATABASE_URL = os.getenv("JANIKUA_DATABASE_URL", f"sqlite:///{DB_PATH}")
CORS_ORIGINS = [o.strip() for o in os.getenv("JANIKUA_CORS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()]
MQTT_HOST = os.getenv("JANIKUA_MQTT_HOST", "")
MQTT_PORT = int(os.getenv("JANIKUA_MQTT_PORT", "1883"))
MQTT_TOPIC = os.getenv("JANIKUA_MQTT_TOPIC", "janikua/nodos/+/evento")
MQTT_USERNAME = os.getenv("JANIKUA_MQTT_USER", "")
MQTT_PASSWORD = os.getenv("JANIKUA_MQTT_PASS", "")
TEMP_C = float(os.getenv("JANIKUA_TEMP_C", "20"))
VENTANA_SEG = float(os.getenv("JANIKUA_VENTANA_S", "5"))
MIN_NODOS = int(os.getenv("JANIKUA_MIN_NODOS", "1"))
RADIO_REFERENCIA_M = float(os.getenv("JANIKUA_RADIO_REFERENCIA_M", "1500"))
REARME_SEG = float(os.getenv("JANIKUA_REARME_S", "2"))
TIMEOUT_NODO_SEG = int(os.getenv("JANIKUA_TIMEOUT_NODO_S", "300"))
ADMIN_CORREO = os.getenv("JANIKUA_ADMIN_CORREO", "")
ADMIN_PASSWORD = os.getenv("JANIKUA_ADMIN_PASSWORD", "")
SECRETO = os.getenv("JANIKUA_SECRETO", "janikua-desarrollo-local")
NODOS = _cargar_nodos()
