import time

import pytest
from fastapi.testclient import TestClient

from app import database, services
from app.config import ADMIN_CORREO, ADMIN_PASSWORD, NodoConfig
from app.main import app
from app.tdoa import distancia_m, velocidad_sonido

RECEPTOR = [NodoConfig("Receptor 1", 19.4320, -99.1340)]
NODOS_TDOA = [
    NodoConfig("Nodo 1", 19.4270, -99.1420),
    NodoConfig("Nodo 2", 19.4290, -99.1250),
    NodoConfig("Nodo 3", 19.4370, -99.1340),
]


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    database.configurar(f"sqlite:///{tmp_path / 'janikua.db'}")
    monkeypatch.setattr(database, "NODOS", RECEPTOR)
    monkeypatch.setattr(services, "NODOS", RECEPTOR)
    services.servidor.reiniciar()
    services.servidor.min_nodos = 1
    with TestClient(app) as prueba:
        yield prueba


def _detecciones_sincronas(nodos):
    objetivo = (19.4320, -99.1340)
    sonido = velocidad_sonido(20)
    base = time.time()
    return [
        {
            "nodo_id": nodo.nodo_id,
            "ts": base + distancia_m(nodo.lat, nodo.lng, *objetivo) / sonido,
            "lat": nodo.lat,
            "lng": nodo.lng,
            "temperatura": 20,
        }
        for nodo in nodos
    ]


def test_tdoa_con_tres_nodos(cliente, monkeypatch):
    monkeypatch.setattr(database, "NODOS", NODOS_TDOA)
    monkeypatch.setattr(services, "NODOS", NODOS_TDOA)
    database.init_db()
    services.servidor.reiniciar()
    services.servidor.min_nodos = 3

    resultados = [cliente.post("/detecciones", json=d).json() for d in _detecciones_sincronas(NODOS_TDOA)]
    assert resultados[-1]["estado"] == "evento"
    evento = resultados[-1]["evento"]
    assert evento["metodo"] == "TDOA"
    for clave in ("id", "fecha", "hora", "lat", "lng", "radio", "mx", "my"):
        assert clave in evento
    assert len(cliente.get("/eventos").json()) == 1
    assert len(cliente.get("/nodos").json()) >= 3


def test_un_receptor_genera_evento_por_referencia(cliente):
    resultado = cliente.post(
        "/detecciones",
        json={"nodo_id": "Receptor 1", "lat": 19.4320, "lng": -99.1340, "temperatura": 20},
    ).json()
    assert resultado["estado"] == "evento"
    evento = resultado["evento"]
    assert evento["metodo"] == "referencia"
    assert evento["lat"] == 19.4320
    assert evento["lng"] == -99.1340
    assert evento["radio"] >= 10
    assert len(cliente.get("/nodos").json()) == 1


def test_contacto_y_login(cliente):
    assert cliente.post("/contacto", json={"n": "Ana", "c": "ana@correo.com", "m": "Hola"}).json() == {"ok": True}
    if ADMIN_CORREO and ADMIN_PASSWORD:
        assert cliente.post("/login", json={"correo": "x@y.com", "password": "z"}).status_code == 401
        correcto = cliente.post("/login", json={"correo": ADMIN_CORREO, "password": ADMIN_PASSWORD})
        assert correcto.status_code == 200
        assert "token" in correcto.json()
    else:
        assert cliente.post("/login", json={"correo": "x@y.com", "password": "z"}).status_code == 503


def test_websocket_recibe_evento(cliente):
    with cliente.websocket_connect("/ws") as websocket:
        cliente.post("/detecciones", json={"nodo_id": "Receptor 1", "lat": 19.4320, "lng": -99.1340})
        mensaje = websocket.receive_json()
    assert mensaje["tipo"] == "evento"
    assert mensaje["metodo"] == "referencia"
