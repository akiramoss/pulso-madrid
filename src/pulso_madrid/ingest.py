"""Casos de uso de ingesta: descargar una fuente y guardarla en bronze."""

from collections.abc import Callable
from pathlib import Path

import httpx

from pulso_madrid.bronze import BronzeRecord, BronzeWriter
from pulso_madrid.config import Settings, get_settings
from pulso_madrid.http import fetch, make_client
from pulso_madrid.logging import get_logger
from pulso_madrid.sources import calidad_aire, emt, trafico, trafico_historico
from pulso_madrid.sources.trafico_historico import Mes

log = get_logger(__name__)


def _ingest_simple(url: str, source: str, ext: str, settings: Settings) -> BronzeRecord:
    writer = BronzeWriter(settings.bronze_dir)
    with make_client(settings) as client:
        resp = fetch(client, "GET", url)
    return writer.write(source, resp.content, url=url, ext=ext)


def ingest_trafico(settings: Settings | None = None) -> list[BronzeRecord]:
    s = settings or get_settings()
    return [_ingest_simple(trafico.URL, trafico.SOURCE, trafico.EXT, s)]


def ingest_calidad_aire(settings: Settings | None = None) -> list[BronzeRecord]:
    s = settings or get_settings()
    return [_ingest_simple(calidad_aire.URL, calidad_aire.SOURCE, calidad_aire.EXT, s)]


def _emt_client(client: httpx.Client, s: Settings) -> emt.EMTClient:
    return emt.EMTClient(client, s.emt_login_headers())


def ingest_bicimad(settings: Settings | None = None) -> list[BronzeRecord]:
    s = settings or get_settings()
    writer = BronzeWriter(s.bronze_dir)
    with make_client(s) as client:
        payload = _emt_client(client, s).bicimad_stations_raw()
    url = emt.BASE_URL + emt.BICIMAD_STATIONS_PATH
    return [writer.write(emt.SOURCE_BICIMAD, payload, url=url, ext="json")]


def ingest_emt_llegadas(settings: Settings | None = None) -> list[BronzeRecord]:
    s = settings or get_settings()
    writer = BronzeWriter(s.bronze_dir)
    records = []
    with make_client(s) as client:
        api = _emt_client(client, s)
        for stop_id in s.emt_stop_ids:
            payload = api.bus_arrivals_raw(stop_id)
            url = emt.BASE_URL + emt.BUS_ARRIVALS_PATH.format(stop_id=stop_id)
            # Varias paradas por ejecución: no deduplicamos contra la última descarga global
            records.append(
                writer.write(emt.SOURCE_BUS, payload, url=url, ext="json", skip_duplicates=False)
            )
    return records


def catalogo_trafico_historico(settings: Settings | None = None) -> dict[Mes, str]:
    """Meses disponibles en el catálogo y la URL de cada ZIP."""
    s = settings or get_settings()
    with make_client(s) as client:
        resp = fetch(client, "GET", trafico_historico.CATALOG_URL)
    return trafico_historico.parse_catalogo(resp.json())


def ruta_bronze_historico(mes: Mes, settings: Settings) -> Path:
    return (
        settings.bronze_dir
        / trafico_historico.SOURCE
        / f"mes={mes}"
        / f"{mes.mes:02d}-{mes.anio:04d}.zip"
    )


def ingest_trafico_historico(
    mes: Mes, url: str, settings: Settings | None = None, *, force: bool = False
) -> BronzeRecord | None:
    """Descarga el ZIP de un mes a bronze. Si ya existe, no lo vuelve a bajar (idempotente)."""
    s = settings or get_settings()
    destino = ruta_bronze_historico(mes, s)
    if destino.exists() and not force:
        log.info("bronze_ya_descargado", source=trafico_historico.SOURCE, mes=str(mes))
        return None

    writer = BronzeWriter(s.bronze_dir)
    # Ficheros de ~90 MB: timeout amplio y descarga en streaming
    with make_client(s) as client, client.stream("GET", url, timeout=300) as resp:
        resp.raise_for_status()
        return writer.write_stream(
            trafico_historico.SOURCE,
            resp.iter_bytes(chunk_size=1 << 20),
            url=url,
            partition=f"mes={mes}",
            filename=destino.name,
        )


INGESTORS: dict[str, Callable[[Settings | None], list[BronzeRecord]]] = {
    trafico.SOURCE: ingest_trafico,
    calidad_aire.SOURCE: ingest_calidad_aire,
    emt.SOURCE_BICIMAD: ingest_bicimad,
    emt.SOURCE_BUS: ingest_emt_llegadas,
}
