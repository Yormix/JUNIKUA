import math

import numpy as np
from scipy.optimize import least_squares

RADIO_TIERRA = 6371000.0


def velocidad_sonido(temp_c):
    return 331.3 + 0.606 * temp_c


def distancia_m(lat1, lng1, lat2, lng2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    h = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlng / 2) ** 2
    return 2 * RADIO_TIERRA * math.asin(math.sqrt(h))


def a_local(lat, lng, lat0, lng0):
    x = RADIO_TIERRA * math.radians(lng - lng0) * math.cos(math.radians(lat0))
    y = RADIO_TIERRA * math.radians(lat - lat0)
    return x, y


def a_geo(x, y, lat0, lng0):
    lat = lat0 + math.degrees(y / RADIO_TIERRA)
    lng = lng0 + math.degrees(x / (RADIO_TIERRA * math.cos(math.radians(lat0))))
    return lat, lng


def localizar_referencia(detecciones, radio_base):
    lat0 = sum(d["lat"] for d in detecciones) / len(detecciones)
    lng0 = sum(d["lng"] for d in detecciones) / len(detecciones)
    puntos = [a_local(d["lat"], d["lng"], lat0, lng0) for d in detecciones]
    x = sum(p[0] for p in puntos) / len(puntos)
    y = sum(p[1] for p in puntos) / len(puntos)
    lat, lng = a_geo(x, y, lat0, lng0)
    dispersion = max(
        (math.hypot(p[0] - q[0], p[1] - q[1]) for p in puntos for q in puntos),
        default=0.0,
    ) / 2
    radio = int(max(10, min(5000, round(radio_base + dispersion))))
    return {
        "lat": round(lat, 6),
        "lng": round(lng, 6),
        "radio": radio,
        "mx": round(x, 1),
        "my": round(y, 1),
        "confianza": round(1 / (1 + radio / 1000), 3),
        "residual_m": round(dispersion, 1),
    }


def localizar(detecciones, temp_c):
    lat0 = sum(d["lat"] for d in detecciones) / len(detecciones)
    lng0 = sum(d["lng"] for d in detecciones) / len(detecciones)
    puntos = [a_local(d["lat"], d["lng"], lat0, lng0) for d in detecciones]
    c = velocidad_sonido(temp_c)
    t0 = min(d["ts"] for d in detecciones)
    tiempos = [d["ts"] - t0 for d in detecciones]
    x0 = sum(p[0] for p in puntos) / len(puntos)
    y0 = sum(p[1] for p in puntos) / len(puntos)
    inicio_t = sum(
        math.hypot(p[0] - x0, p[1] - y0) / c - t for p, t in zip(puntos, tiempos)
    ) / len(puntos)
    limite = 3000.0

    def residuos(parametros):
        x, y, t = parametros
        return [
            math.hypot(x - px, y - py) / c + t - tiempo
            for (px, py), tiempo in zip(puntos, tiempos)
        ]

    ajuste = least_squares(
        residuos,
        x0=[x0, y0, max(-60.0, min(5.0, inicio_t))],
        bounds=([x0 - limite, y0 - limite, -60.0], [x0 + limite, y0 + limite, 5.0]),
        max_nfev=4000,
    )
    lat, lng = a_geo(ajuste.x[0], ajuste.x[1], lat0, lng0)
    try:
        cov = np.linalg.inv(ajuste.jac.T @ ajuste.jac)
        ruido = math.sqrt(float(ajuste.fun @ ajuste.fun) / max(1, len(ajuste.fun) - 3))
        dispersion = c * ruido * math.sqrt(abs(float(cov[0, 0])) + abs(float(cov[1, 1])))
    except np.linalg.LinAlgError:
        dispersion = c * math.sqrt(float(np.mean(ajuste.fun ** 2)))
    radio = int(max(10, min(2000, round(2 * dispersion))))
    return {
        "lat": round(lat, 6),
        "lng": round(lng, 6),
        "radio": radio,
        "mx": round(float(ajuste.x[0]), 1),
        "my": round(float(ajuste.x[1]), 1),
        "confianza": round(1 / (1 + dispersion / 100), 3),
        "residual_m": round(dispersion, 1),
    }
