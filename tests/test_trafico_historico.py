import io
import json
import zipfile

import httpx
import polars as pl
import respx

from pulso_madrid.ingest import (
    catalogo_trafico_historico,
    ingest_trafico_historico,
    ruta_bronze_historico,
)
from pulso_madrid.silver import trafico_15min
from pulso_madrid.sources import trafico_historico
from pulso_madrid.sources.trafico_historico import Mes

NOV = Mes(2026, 11)


def _zip(fixture_bytes) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("11-2026.csv", fixture_bytes("trafico_historico_11-2026.csv"))
    return buf.getvalue()


def test_mes_parse_y_siguiente():
    assert Mes.parse("2026-12").siguiente() == Mes(2027, 1)
    assert str(Mes(2026, 3)) == "2026-03"
    assert Mes(2025, 12) < Mes(2026, 1)


def test_catalogo_deduce_mes_por_descripcion_o_nombre(fixture_bytes):
    body = json.loads(fixture_bytes("trafico_historico_catalogo.json"))
    cat = trafico_historico.parse_catalogo(body)
    # Antiguo (solo descripción), reciente (descripción + nombre) y sin descripción (nombre)
    assert list(cat) == [Mes(2024, 3), Mes(2026, 4), Mes(2026, 11)]
    assert cat[NOV].endswith("/11-2026.zip")  # el PDF se ignora


@respx.mock
def test_catalogo_desde_api(settings, fixture_bytes):
    respx.get(trafico_historico.CATALOG_URL).mock(
        return_value=httpx.Response(200, content=fixture_bytes("trafico_historico_catalogo.json"))
    )
    assert NOV in catalogo_trafico_historico(settings)


@respx.mock
def test_descarga_a_bronze_y_es_idempotente(settings, fixture_bytes):
    url = "https://datos.madrid.es/x/11-2026.zip"
    route = respx.get(url).mock(return_value=httpx.Response(200, content=_zip(fixture_bytes)))

    rec = ingest_trafico_historico(NOV, url, settings)
    assert rec is not None and rec.path.endswith("trafico_historico/mes=2026-11/11-2026.zip")
    assert ruta_bronze_historico(NOV, settings).exists()

    assert ingest_trafico_historico(NOV, url, settings) is None  # ya estaba: no re-descarga
    assert route.call_count == 1


def _seed_zip(settings, fixture_bytes):
    destino = ruta_bronze_historico(NOV, settings)
    destino.parent.mkdir(parents=True)
    destino.write_bytes(_zip(fixture_bytes))


def test_silver_trafico_15min(settings, fixture_bytes):
    _seed_zip(settings, fixture_bytes)
    # 8 filas: -1 duplicada, -1 de octubre (fuera del mes) = 6
    assert trafico_15min.build_mes(NOV, settings) == 6

    df = pl.read_delta(str(settings.silver_dir / "trafico_15min"))
    assert set(df["tipo_elem"]) == {"URB", "M30", "C30"}
    assert df["fecha"].min() == "2026-11-01"

    sin_dato = df.filter(pl.col("id_punto") == 4000).row(0, named=True)
    assert sin_dato["intensidad"] is None and sin_dato["error"] == "S"  # negativo -> null

    m30 = df.filter((pl.col("id_punto") == 3488) & (pl.col("intensidad") == 676)).row(0, named=True)
    assert m30["vmed"] == 89
    vacio = df.filter((pl.col("id_punto") == 3488) & (pl.col("intensidad") == 0)).row(0, named=True)
    assert vacio["error"] is None  # error vacío en origen -> null


def test_silver_trafico_15min_idempotente(settings, fixture_bytes):
    _seed_zip(settings, fixture_bytes)
    trafico_15min.build_mes(NOV, settings)
    trafico_15min.build_mes(NOV, settings)
    assert pl.read_delta(str(settings.silver_dir / "trafico_15min")).height == 6


def test_formato_2016_se_normaliza(tmp_path):
    csv = tmp_path / "06-2016.csv"
    csv.write_bytes(
        b'"idelem";"fecha";"identif";"tipo_elem";"intensidad";"ocupacion";"carga";"vmed";'
        b'"error";"periodo_integracion"\r\n'
        b'9843;"2016-06-09 09:45:00";"03002";"PUNTOS MEDIDA URBANOS";1178;53;71;0;"N";15\r\n'
        b'3797;"2016-06-04 12:30:00";"PM10005";"PUNTOS MEDIDA M-30";1011;7;46;81;"N";15\r\n'
    )
    assert trafico_15min.detectar_formato(csv) == "B"
    df = trafico_15min.transformar(csv).collect()
    assert df["id_punto"].to_list() == [9843, 3797]
    assert df["tipo_elem"].to_list() == ["URB", "M30"]
    assert df["intensidad"].to_list() == [1178, 1011]


def test_formato_2014_da_error_claro(tmp_path):
    import pytest

    csv = tmp_path / "01-2014.csv"
    csv.write_bytes(b'"identif";"fecha";"intensidad"\r\n"45028";"2014-01-14 17:30:00";310\r\n')
    with pytest.raises(trafico_15min.FormatoNoSoportadoError, match="2014"):
        trafico_15min.detectar_formato(csv)
