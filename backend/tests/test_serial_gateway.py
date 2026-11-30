from app import serial_gateway


class Mensaje:
    def wait_for_publish(self, timeout=5):
        return True


class Cliente:
    def __init__(self, llamadas):
        self.llamadas = llamadas

    def publish(self, topico, carga, qos=0):
        self.llamadas.append((topico, carga))
        return Mensaje()


def test_publicar_solo_alarma(monkeypatch):
    llamadas = []
    monkeypatch.setattr(serial_gateway, "cliente_mqtt", lambda: Cliente(llamadas))

    assert serial_gateway.publicar("ALARMA\n") is True
    assert serial_gateway.publicar("otro mensaje\n") is False
    assert len(llamadas) == 1
    assert llamadas[0][0].endswith("/Receptor 1/evento")
    assert llamadas[0][1] == "ALARMA"
