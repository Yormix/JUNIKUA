from datetime import datetime, timezone
from time import time

from pydantic import BaseModel, Field


def marca_tiempo(valor):
    if valor is None:
        return time()
    if isinstance(valor, str):
        try:
            return float(valor)
        except ValueError:
            texto = valor.replace("Z", "+00:00")
            fecha = datetime.fromisoformat(texto)
            if fecha.tzinfo is None:
                fecha = fecha.replace(tzinfo=timezone.utc)
            return fecha.timestamp()
    return float(valor)


class DeteccionIn(BaseModel):
    nodo_id: str = Field(min_length=1, max_length=64)
    ts: float | str | None = None
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    temperatura: float | None = Field(default=None, ge=-50, le=60)
    bateria: float | None = Field(default=None, ge=0, le=100)
    gps: bool = True


class LoRaIn(BaseModel):
    nodo_id: str = Field(min_length=1, max_length=64)
    mensaje: str = Field(min_length=1, max_length=128)
    ts: float | str | None = None
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    temperatura: float | None = Field(default=None, ge=-50, le=60)
    bateria: float | None = Field(default=None, ge=0, le=100)


class SimularIn(BaseModel):
    lat: float = Field(default=19.4320, ge=-90, le=90)
    lng: float = Field(default=-99.1340, ge=-180, le=180)
    ruido_m: float = Field(default=5, ge=0, le=200)


class ContactoIn(BaseModel):
    n: str = Field(min_length=1, max_length=120)
    c: str = Field(min_length=3, max_length=180)
    m: str = Field(min_length=1, max_length=2000)


class LoginIn(BaseModel):
    correo: str = Field(min_length=3, max_length=180)
    password: str = Field(min_length=1, max_length=180)
