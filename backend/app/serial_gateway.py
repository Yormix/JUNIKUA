import glob
import logging
import os
import time

import serial
import paho.mqtt.client as mqtt

from .config import MQTT_HOST, MQTT_PASSWORD, MQTT_PORT, MQTT_TOPIC, MQTT_USERNAME, NODOS

registro = logging.getLogger("janikua.serial")
_cliente = None

NODO = os.getenv("JANIKUA_SERIAL_NODO", NODOS[0].nodo_id if NODOS else "Receptor 1")
BAUDIOS = int(os.getenv("JANIKUA_SERIAL_BAUD", "115200"))
PUERTO = os.getenv("JANIKUA_SERIAL_PORT", "")
TOPICO = MQTT_TOPIC.replace("+", NODO)


def encontrar_puerto():
    if PUERTO:
        return PUERTO
    for patron in ("/dev/ttyACM*", "/dev/ttyUSB*"):
        puertos = sorted(glob.glob(patron))
        if puertos:
            return puertos[0]
    return None


def cliente_mqtt():
    global _cliente
    if _cliente is None:
        try:
            _cliente = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
        except AttributeError:
            _cliente = mqtt.Client()
        if MQTT_USERNAME:
            _cliente.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD or None)
        _cliente.connect(MQTT_HOST, MQTT_PORT, 60)
        _cliente.loop_start()
    elif not _cliente.is_connected():
        _cliente.connect(MQTT_HOST, MQTT_PORT, 60)
    return _cliente


def publicar(linea):
    texto = linea.strip()
    if "ALARMA" not in texto.upper():
        return False
    mensaje = cliente_mqtt().publish(TOPICO, "ALARMA", qos=0)
    mensaje.wait_for_publish(timeout=5)
    registro.info("ALARMA publicada en %s", TOPICO)
    return True


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    if not MQTT_HOST:
        registro.error("MQTT no esta configurado; revisa backend/.env")
        return 1
    while True:
        puerto = encontrar_puerto()
        if not puerto:
            registro.warning("Sin puerto serie; esperando el ESP32 en /dev/ttyACM* o /dev/ttyUSB*")
            time.sleep(2)
            continue
        try:
            with serial.Serial(puerto, BAUDIOS, timeout=1) as conexion:
                registro.info("Escuchando %s a %s baudios como %s", puerto, BAUDIOS, NODO)
                while True:
                    linea = conexion.readline().decode("utf-8", errors="replace")
                    publicar(linea)
        except (serial.SerialException, OSError) as error:
            registro.warning("Puerto %s no disponible: %s", puerto, error)
            time.sleep(2)


if __name__ == "__main__":
    raise SystemExit(main())
