from datetime import UTC, date, datetime

import polars as pl

from pulso_madrid.bronze import BronzeWriter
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
