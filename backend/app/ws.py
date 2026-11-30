import asyncio
import json


class GestorWS:
    def __init__(self):
        self.conexiones = set()
        self.loop = None

    async def conectar(self, websocket):
        await websocket.accept()
        self.conexiones.add(websocket)

    def desconectar(self, websocket):
        self.conexiones.discard(websocket)

    async def publicar(self, datos):
        texto = json.dumps(datos, ensure_ascii=False)
        for conexion in list(self.conexiones):
            try:
                await conexion.send_text(texto)
            except Exception:
                self.desconectar(conexion)

    def publicar_desde_hilo(self, datos):
        if self.loop and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(self.publicar(datos), self.loop)


gestor = GestorWS()
