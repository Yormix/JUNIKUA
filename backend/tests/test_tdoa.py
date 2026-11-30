from app.tdoa import distancia_m, localizar, velocidad_sonido


def test_localiza_origen_con_tres_nodos():
    nodos = [(19.4270, -99.1420), (19.4290, -99.1250), (19.4370, -99.1340)]
    objetivo = (19.4320, -99.1340)
    c = velocidad_sonido(20)
    base = 1000.0
    detecciones = [
        {"lat": lat, "lng": lng, "ts": base + distancia_m(lat, lng, *objetivo) / c}
        for lat, lng in nodos
    ]
    solucion = localizar(detecciones, 20)
    error = distancia_m(solucion["lat"], solucion["lng"], *objetivo)
    assert error < 30
    assert solucion["radio"] >= 10
