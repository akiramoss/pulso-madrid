from pulso_madrid.sources import calidad_aire, emt, trafico


def test_trafico_parse(fixture_bytes):
    rows = trafico.parse(fixture_bytes("trafico_pm.xml"))
    assert len(rows) == 3
    castellana = rows[0]
    assert castellana["idelem"] == "3409"
    assert castellana["intensidad"] == 1240.0
    assert castellana["st_x"] == 441364.23  # coma decimal convertida
    assert castellana["fecha_hora"] == "13/12/2026 09:05:00"
    # La M-30 trae velocidad; el resto no
    assert rows[1]["velocidad"] == 22.0
    assert "velocidad" not in castellana
    # Valor vacío -> None, no rompe
    assert rows[2]["intensidad"] is None


def test_calidad_aire_parse_formato_largo(fixture_bytes):
    rows = calidad_aire.parse(fixture_bytes("calidad_aire.json"))
    # 3 horas con valor en la primera fila (H04 vacía se descarta) + 1 en la segunda
    assert len(rows) == 4
    first = rows[0]
    assert first["codigo_estacion"] == "28079004"
    assert first["contaminante"] == "NO2"
    assert first["hora"] == 1 and first["valor"] == 31.0 and first["valido"] is True
    assert rows[2]["valido"] is False
    assert rows[3]["contaminante"] == "PM10" and rows[3]["valor"] == 12.5


def test_bicimad_parse(fixture_bytes):
    rows = emt.parse_bicimad(fixture_bytes("bicimad_stations.json"))
    assert rows[0]["bicis_disponibles"] == 7
    assert rows[0]["lat"] == 40.4172
    assert rows[1]["activa"] is False


def test_bicimad_parse_real(fixture_bytes):
    rows = emt.parse_bicimad(fixture_bytes("bicimad_real.json"))
    assert len(rows) == 5
    assert all(r["capturado_en"].startswith("2026-12-13T22:13") for r in rows)
    assert rows[0]["direccion"] == "Calle Fuencarral, 106"
    assert any(r["no_disponible"] for r in rows)
