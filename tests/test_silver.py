from datetime import UTC, date, datetime

import polars as pl

from pulso_madrid.bronze import BronzeWriter
from pulso_madrid.silver import bicimad as silver_bicimad
from pulso_madrid.silver import calidad_aire as silver_aire
from pulso_madrid.silver import trafico as silver_trafico


def _seed(settings, source, payload, ext):
    BronzeWriter(settings.bronze_dir).write(
        source, payload, url="u", ext=ext, fetched_at=datetime(2026, 12, 13, 8, 5, tzinfo=UTC)
    )


def test_silver_trafico(settings, fixture_bytes):
    _seed(settings, "trafico", fixture_bytes("trafico_pm.xml"), "xml")
    filas = silver_trafico.build(date(2026, 12, 13), settings)
    assert filas == 3

    df = pl.read_delta(str(settings.silver_dir / "trafico"))
    castellana = df.filter(pl.col("idelem") == 3409).row(0, named=True)
    # UTM -> WGS84: Cibeles está en ~40.42 N, -3.69 E
    assert 40.40 < castellana["lat"] < 40.44
    assert -3.71 < castellana["lon"] < -3.67
    assert df.filter(pl.col("idelem") == 1001)["error"][0] is True


def test_silver_es_idempotente(settings, fixture_bytes):
    _seed(settings, "trafico", fixture_bytes("trafico_pm.xml"), "xml")
    silver_trafico.build(date(2026, 12, 13), settings)
    silver_trafico.build(date(2026, 12, 13), settings)  # reprocesar no duplica
    assert pl.read_delta(str(settings.silver_dir / "trafico")).height == 3


def test_silver_calidad_aire(settings, fixture_bytes):
    _seed(settings, "calidad_aire", fixture_bytes("calidad_aire.json"), "json")
    assert silver_aire.build(date(2026, 12, 13), settings) == 4
    df = pl.read_delta(str(settings.silver_dir / "calidad_aire"))
    assert set(df["contaminante"]) == {"NO2", "PM10"}


def test_calidad_aire_descarta_horas_futuras_y_h24_mismo_dia():
    from zoneinfo import ZoneInfo

    base = {
        "codigo_estacion": "28079004",
        "magnitud": 8,
        "contaminante": "NO2",
        "anio": 2026,
        "mes": 12,
        "dia": 13,
    }
    records = [
        {**base, "hora": 10, "valor": 30.0, "valido": True},
        {**base, "hora": 24, "valor": 25.0, "valido": True},
        {**base, "hora": 23, "valor": 0.0, "valido": False},
    ]
    # A las 22:30 la hora 23 (22-23h) aún no se ha cerrado; la 24 tampoco
    now = datetime(2026, 12, 13, 22, 30, tzinfo=ZoneInfo("Europe/Madrid"))
    df = silver_aire.to_dataframe(records, now=now)
    assert df["valor"].to_list() == [30.0]
    # Con el día terminado, H24 cuenta como del día 13
    later = datetime(2026, 12, 14, 1, 0, tzinfo=ZoneInfo("Europe/Madrid"))
    df = silver_aire.to_dataframe(records[:2], now=later)
    assert set(df["fecha"]) == {"2026-12-13"}


def test_silver_bicimad_con_datos_reales(settings, fixture_bytes):
    # Fixture recortado de una respuesta real de la API (13/12/2026 22:13 hora de Madrid)
    _seed(settings, "bicimad", fixture_bytes("bicimad_real.json"), "json")
    assert silver_bicimad.build(date(2026, 12, 13), settings) == 5

    df = pl.read_delta(str(settings.silver_dir / "bicimad_estado"))
    fuencarral = df.filter(pl.col("nombre") == "5 - Fuencarral").row(0, named=True)
    # La API da hora de Madrid; Delta la guarda en UTC: 22:13 Madrid == 21:13 UTC
    from zoneinfo import ZoneInfo

    assert fuencarral["capturado_en"].astimezone(ZoneInfo("Europe/Madrid")).hour == 22
    assert fuencarral["bicis_disponibles"] == 1 and fuencarral["huecos_libres"] == 24
    assert fuencarral["bases_sin_uso"] == 2  # 27 bases - 1 bici - 24 huecos
    assert round(fuencarral["ocupacion_pct"], 1) == 4.0
    assert fuencarral["vacia"] is False

    no_disp = df.filter(pl.col("no_disponible")).row(0, named=True)
    assert no_disp["vacia"] is False and no_disp["llena"] is False  # fuera de servicio
    assert set(df["tipo"]) == {"FIXED", "VIRTUAL"}


def test_silver_bicimad_vacia_y_llena():
    base = {
        "capturado_en": "2026-12-13T08:00:00.000000",
        "nombre": "x",
        "numero": "1",
        "direccion": "",
        "tipo": "FIXED",
        "activa": True,
        "no_disponible": False,
        "total_bases": 20,
        "reservas": 0,
        "ocupacion_nivel": 0,
        "lat": 40.4,
        "lon": -3.7,
    }
    df = silver_bicimad.to_dataframe(
        [
            {**base, "id": 1, "bicis_disponibles": 0, "huecos_libres": 20},
            {**base, "id": 2, "bicis_disponibles": 20, "huecos_libres": 0},
        ]
    )
    assert df["vacia"].to_list() == [True, False]
    assert df["llena"].to_list() == [False, True]
    assert df["ocupacion_pct"].to_list() == [0.0, 100.0]
