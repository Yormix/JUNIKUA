import json
import time
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    inspect,
    select,
    text,
)

from .config import DATABASE_URL, NODOS, TIMEOUT_NODO_SEG

metadata = MetaData()

nodos = Table(
    "nodos",
    metadata,
    Column("nodo_id", String(64), primary_key=True),
    Column("nombre", String(120), nullable=False),
    Column("lat", Float, nullable=False),
    Column("lng", Float, nullable=False),
    Column("bateria", Float),
    Column("ultima_senal", Float),
    Column("activo", Boolean, nullable=False, default=False),
)

detecciones = Table(
    "detecciones",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("nodo_id", String(64), nullable=False),
    Column("ts", Float, nullable=False),
    Column("lat", Float, nullable=False),
    Column("lng", Float, nullable=False),
    Column("temperatura", Float),
    Column("bateria", Float),
    Column("gps", Boolean, nullable=False, default=True),
    Column("creado_en", Float, nullable=False),
)

eventos = Table(
    "eventos",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("fecha", String(10), nullable=False),
    Column("hora", String(8), nullable=False),
    Column("lat", Float, nullable=False),
    Column("lng", Float, nullable=False),
    Column("radio", Float, nullable=False),
    Column("mx", Float),
    Column("my", Float),
    Column("confianza", Float),
    Column("metodo", String(20), nullable=False, default="TDOA"),
    Column("nodos", JSON, nullable=False),
    Column("detecciones", JSON, nullable=False),
    Column("creado_en", Float, nullable=False),
)

contactos = Table(
    "contactos",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("nombre", String(120), nullable=False),
    Column("correo", String(180), nullable=False),
    Column("mensaje", String(2000), nullable=False),
    Column("creado_en", Float, nullable=False),
)

engine = None


def configurar(url=None):
    global engine
    destino = url or DATABASE_URL
    if destino.startswith("sqlite:///"):
        ruta = destino[len("sqlite:///") :]
        if ruta and ruta != ":memory:":
            Path(ruta).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(destino, pool_pre_ping=True, future=True)
    return engine


configurar()


@contextmanager
def conexion():
    with engine.begin() as conn:
        yield conn


def init_db():
    metadata.create_all(engine)
    columnas_nodos = {columna["name"] for columna in inspect(engine).get_columns("nodos")}
    if "ultima_senal" not in columnas_nodos and "ultima_señal" in columnas_nodos:
        with conexion() as conn:
            conn.execute(text('ALTER TABLE nodos RENAME COLUMN "ultima_señal" TO ultima_senal'))
    columnas = {columna["name"] for columna in inspect(engine).get_columns("eventos")}
    if "metodo" not in columnas:
        with conexion() as conn:
            conn.execute(text("ALTER TABLE eventos ADD COLUMN metodo VARCHAR(20) DEFAULT 'TDOA'"))
    with conexion() as conn:
        for nodo in NODOS:
            existe = conn.execute(
                select(nodos.c.nodo_id).where(nodos.c.nodo_id == nodo.nodo_id)
            ).first()
            if existe is None:
                conn.execute(
                    nodos.insert().values(
                        nodo_id=nodo.nodo_id,
                        nombre=nodo.nodo_id,
                        lat=nodo.lat,
                        lng=nodo.lng,
                    )
                )


def evento_publico(fila):
    datos = dict(fila._mapping)
    lista = datos["nodos"]
    if not isinstance(lista, list):
        lista = json.loads(lista)
    return {
        "id": datos["id"],
        "fecha": datos["fecha"],
        "hora": datos["hora"],
        "lat": round(datos["lat"], 6),
        "lng": round(datos["lng"], 6),
        "radio": int(datos["radio"]),
        "mx": datos["mx"],
        "my": datos["my"],
        "confianza": datos["confianza"],
        "metodo": datos.get("metodo", "TDOA"),
        "nodos": lista,
    }


def listar_eventos(limite=100, fecha=None):
    consulta = select(eventos)
    if fecha:
        consulta = consulta.where(eventos.c.fecha.like(f"%{fecha}%"))
    consulta = consulta.order_by(eventos.c.id.desc()).limit(limite)
    with conexion() as conn:
        return [evento_publico(fila) for fila in conn.execute(consulta)]


def guardar_evento(datos):
    valores = {
        "fecha": datos["fecha"],
        "hora": datos["hora"],
        "lat": datos["lat"],
        "lng": datos["lng"],
        "radio": datos["radio"],
        "mx": datos["mx"],
        "my": datos["my"],
        "confianza": datos["confianza"],
        "metodo": datos.get("metodo", "TDOA"),
        "nodos": datos["nodos"],
        "detecciones": datos["detecciones"],
        "creado_en": time.time(),
    }
    with conexion() as conn:
        resultado = conn.execute(eventos.insert().values(**valores))
        identificador = resultado.inserted_primary_key[0]
        fila = conn.execute(select(eventos).where(eventos.c.id == identificador)).one()
    return evento_publico(fila)


def obtener_nodo(nodo_id):
    with conexion() as conn:
        fila = conn.execute(select(nodos).where(nodos.c.nodo_id == nodo_id)).first()
    if fila is None:
        return None
    datos = dict(fila._mapping)
    datos["activo"] = bool(datos["activo"])
    return datos


def registrar_nodo(nodo_id, lat, lng):
    with conexion() as conn:
        existe = conn.execute(
            select(nodos.c.nodo_id).where(nodos.c.nodo_id == nodo_id)
        ).first()
        if existe is None:
            conn.execute(
                nodos.insert().values(nodo_id=nodo_id, nombre=nodo_id, lat=lat, lng=lng)
            )


def guardar_deteccion(deteccion):
    valores = {
        "nodo_id": deteccion["nodo_id"],
        "ts": deteccion["ts"],
        "lat": deteccion["lat"],
        "lng": deteccion["lng"],
        "temperatura": deteccion["temperatura"],
        "bateria": deteccion["bateria"],
        "gps": bool(deteccion["gps"]),
        "creado_en": time.time(),
    }
    with conexion() as conn:
        resultado = conn.execute(detecciones.insert().values(**valores))
    return resultado.inserted_primary_key[0]


def actualizar_nodo(nodo_id, ts, lat, lng, bateria):
    valores = {"ultima_senal": ts, "activo": True}
    if lat is not None:
        valores["lat"] = lat
    if lng is not None:
        valores["lng"] = lng
    if bateria is not None:
        valores["bateria"] = bateria
    with conexion() as conn:
        conn.execute(nodos.update().where(nodos.c.nodo_id == nodo_id).values(**valores))


def listar_nodos():
    ahora = time.time()
    with conexion() as conn:
        filas = conn.execute(select(nodos).order_by(nodos.c.nodo_id)).all()
    resultado = []
    for fila in filas:
        datos = dict(fila._mapping)
        en_linea = ahora - (datos["ultima_senal"] or 0) <= TIMEOUT_NODO_SEG
        resultado.append(
            {
                "n": datos["nombre"],
                "est": "En línea" if en_linea else "Sin señal",
                "bat": int(datos["bateria"] or 0),
                "gps": "Fijo" if datos["lat"] is not None and datos["lng"] is not None else "Buscando",
                "ok": en_linea,
                "lat": datos["lat"],
                "lng": datos["lng"],
            }
        )
    return resultado


def guardar_contacto(nombre, correo, mensaje):
    with conexion() as conn:
        conn.execute(
            contactos.insert().values(
                nombre=nombre,
                correo=correo,
                mensaje=mensaje,
                creado_en=time.time(),
            )
        )
