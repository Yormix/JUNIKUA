import random
import time
from datetime import datetime

from . import database
from .config import (
    MIN_NODOS,
    NODOS,
    RADIO_REFERENCIA_M,
    REARME_SEG,
    TEMP_C,
    VENTANA_SEG,
)
from .models import DeteccionIn, marca_tiempo
from .tdoa import distancia_m, localizar, localizar_referencia, velocidad_sonido
from .ws import gestor


class ServidorEventos:
    def __init__(self, min_nodos=None, radio_referencia=None):
        self.pendientes = []
        self.ultimo = {}
        self.gestor = gestor
        self.min_nodos = MIN_NODOS if min_nodos is None else min_nodos
        self.radio_referencia = RADIO_REFERENCIA_M if radio_referencia is None else radio_referencia

    def reiniciar(self):
        self.pendientes.clear()
        self.ultimo.clear()

    def _grupo_para(self, ts):
        self.pendientes = [
            grupo
            for grupo in self.pendientes
            if time.time() - grupo["creado"] < VENTANA_SEG * 3
        ]
        mejor = None
        menor = VENTANA_SEG
        for grupo in self.pendientes:
            referencia = min(d["ts"] for d in grupo["detect"])
            diferencia = abs(ts - referencia)
            if diferencia <= menor:
                mejor, menor = grupo, diferencia
        return mejor

    async def recibir(self, deteccion, forzar=False):
        ts = marca_tiempo(deteccion.ts)
        ahora = time.time()
        if abs(ts - ahora) > 300:
            raise ValueError("La marca de tiempo está fuera del rango permitido")
        nodo = database.obtener_nodo(deteccion.nodo_id)
        if nodo is None:
            if deteccion.lat is None or deteccion.lng is None:
                raise ValueError("Nodo no registrado: envía lat y lng en la primera detección")
            database.registrar_nodo(deteccion.nodo_id, deteccion.lat, deteccion.lng)
            nodo = database.obtener_nodo(deteccion.nodo_id)
        lat = deteccion.lat if deteccion.lat is not None else nodo["lat"]
        lng = deteccion.lng if deteccion.lng is not None else nodo["lng"]
        datos = {
            "nodo_id": deteccion.nodo_id,
            "ts": ts,
            "lat": lat,
            "lng": lng,
            "temperatura": deteccion.temperatura,
            "bateria": deteccion.bateria,
            "gps": deteccion.gps,
        }
        datos["id"] = database.guardar_deteccion(datos)
        database.actualizar_nodo(deteccion.nodo_id, ts, lat, lng, deteccion.bateria)

        if not forzar and abs(ts - self.ultimo.get(deteccion.nodo_id, -1e12)) < REARME_SEG:
            return {"estado": "duplicado", "nodo": deteccion.nodo_id}
        self.ultimo[deteccion.nodo_id] = ts

        grupo = self._grupo_para(ts)
        if grupo is None:
            grupo = {"detect": [], "creado": ahora}
            self.pendientes.append(grupo)
        grupo["detect"].append(datos)
        ids = sorted({d["nodo_id"] for d in grupo["detect"]})
        if len(ids) < self.min_nodos:
            return {"estado": "esperando", "nodos": ids}

        detecciones = grupo["detect"]
        if len(ids) >= 3:
            temp = next(
                (d["temperatura"] for d in detecciones if d["temperatura"] is not None),
                TEMP_C,
            )
            solucion = localizar(detecciones, temp)
            solucion["metodo"] = "TDOA"
        else:
            solucion = localizar_referencia(detecciones, self.radio_referencia)
            solucion["metodo"] = "referencia"
        fecha = datetime.fromtimestamp(min(d["ts"] for d in detecciones))
        solucion["fecha"] = fecha.strftime("%Y-%m-%d")
        solucion["hora"] = fecha.strftime("%H:%M:%S")
        solucion["nodos"] = ids
        solucion["detecciones"] = [d["id"] for d in detecciones]
        evento = database.guardar_evento(solucion)
        self.pendientes.remove(grupo)
        await self.gestor.publicar({"tipo": "evento", **evento})
        return {"estado": "evento", "evento": evento}

    async def simular(self, lat, lng, ruido_m):
        self.pendientes.clear()
        self.ultimo.clear()
        c = velocidad_sonido(TEMP_C)
        base = time.time() + 0.05
        resultados = []
        for nodo in NODOS:
            distancia = distancia_m(nodo.lat, nodo.lng, lat, lng)
            ts = base + distancia / c + random.gauss(0, ruido_m) / c
            deteccion = DeteccionIn(
                nodo_id=nodo.nodo_id,
                ts=ts,
                lat=nodo.lat,
                lng=nodo.lng,
                temperatura=TEMP_C,
            )
            resultados.append(await self.recibir(deteccion, forzar=True))
        return {"generadas": len(resultados), "resultados": resultados}


servidor = ServidorEventos()
