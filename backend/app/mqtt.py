import asyncio
import json
import logging

from .config import MQTT_HOST, MQTT_PASSWORD, MQTT_PORT, MQTT_TOPIC, MQTT_USERNAME
from .models import DeteccionIn

registro = logging.getLogger(__name__)


def _parsear(topic, payload, nodo_defecto):
    texto = payload.decode("utf-8", errors="replace")
    try:
        datos = json.loads(texto)
    except json.JSONDecodeError:
        datos = None
    if isinstance(datos, dict):
        datos.setdefault("nodo_id", nodo_defecto)
        return DeteccionIn(**datos)
    if texto.strip().upper() == "ALARMA":
        return DeteccionIn(nodo_id=nodo_defecto)
    return None


def iniciar(servidor, loop):
    if not MQTT_HOST:
        return None
    try:
        import paho.mqtt.client as mqtt
    except ImportError:
        registro.warning("paho-mqtt no está instalado; MQTT desactivado")
        return None

    try:
        cliente = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
    except AttributeError:
        cliente = mqtt.Client()

    if MQTT_USERNAME:
        cliente.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD or None)

    def al_conectar(client, userdata, flags, motivo, properties=None):
        client.subscribe(MQTT_TOPIC)

    def al_recibir(client, userdata, mensaje):
        partes = mensaje.topic.split("/")
        nodo = partes[2] if len(partes) > 2 else "Nodo 1"
        deteccion = _parsear(mensaje.topic, mensaje.payload, nodo)
        if deteccion is not None:
            asyncio.run_coroutine_threadsafe(servidor.recibir(deteccion), loop)

    cliente.on_connect = al_conectar
    cliente.on_message = al_recibir
    cliente.connect(MQTT_HOST, MQTT_PORT, 60)
    cliente.loop_start()
    return cliente
