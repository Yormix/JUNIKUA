import asyncio
import base64
import hashlib
import hmac
import json
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from . import database, mqtt
from .config import ADMIN_CORREO, ADMIN_PASSWORD, CORS_ORIGINS, NODOS, SECRETO
from .models import ContactoIn, DeteccionIn, LoRaIn, LoginIn, SimularIn
from .services import servidor
from .ws import gestor

cliente_mqtt = None


@asynccontextmanager
async def lifespan(app):
    global cliente_mqtt
    gestor.loop = asyncio.get_running_loop()
    database.init_db()
    cliente_mqtt = mqtt.iniciar(servidor, gestor.loop)
    yield
    if cliente_mqtt is not None:
        cliente_mqtt.loop_stop()
        cliente_mqtt.disconnect()
    cliente_mqtt = None


app = FastAPI(title="JANIKUA API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _crear_token(correo):
    carga = base64.urlsafe_b64encode(
        json.dumps({"correo": correo, "exp": time.time() + 3600}).encode()
    ).decode()
    firma = hmac.new(SECRETO.encode(), carga.encode(), hashlib.sha256).hexdigest()
    return f"{carga}.{firma}"


@app.get("/health")
def health():
    return {
        "ok": True,
        "mqtt": cliente_mqtt is not None,
        "nodos": len(NODOS),
        "min_nodos": servidor.min_nodos,
        "modo": "TDOA" if servidor.min_nodos >= 3 else "referencia",
        "base_de_datos": database.engine.url.render_as_string(hide_password=True),
    }


@app.get("/eventos")
def eventos(limite: int = 100, fecha: str | None = None):
    return database.listar_eventos(limite=limite, fecha=fecha)


@app.get("/nodos")
def nodos():
    return database.listar_nodos()


@app.post("/detecciones")
async def recibir_deteccion(deteccion: DeteccionIn):
    try:
        return await servidor.recibir(deteccion)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@app.post("/lora")
async def recibir_lora(mensaje: LoRaIn):
    if mensaje.mensaje.strip().upper() != "ALARMA":
        raise HTTPException(status_code=422, detail="Solo se acepta el mensaje ALARMA")
    deteccion = DeteccionIn(
        nodo_id=mensaje.nodo_id,
        ts=mensaje.ts,
        lat=mensaje.lat,
        lng=mensaje.lng,
        temperatura=mensaje.temperatura,
        bateria=mensaje.bateria,
    )
    try:
        return await servidor.recibir(deteccion)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@app.post("/simular")
async def simular(datos: SimularIn):
    return await servidor.simular(datos.lat, datos.lng, datos.ruido_m)


@app.post("/contacto")
def contacto(datos: ContactoIn):
    database.guardar_contacto(datos.n, datos.c, datos.m)
    return {"ok": True}


@app.post("/login")
def login(datos: LoginIn):
    if not ADMIN_CORREO or not ADMIN_PASSWORD:
        raise HTTPException(status_code=503, detail="Acceso no configurado en este servidor")
    if not hmac.compare_digest(datos.correo, ADMIN_CORREO) or not hmac.compare_digest(
        datos.password, ADMIN_PASSWORD
    ):
        raise HTTPException(status_code=401, detail="Credenciales incorrectas")
    return {"token": _crear_token(datos.correo), "correo": datos.correo}


@app.websocket("/ws")
async def websocket(websocket: WebSocket):
    await gestor.conectar(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        gestor.desconectar(websocket)
