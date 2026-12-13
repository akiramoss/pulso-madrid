"""CLI del proyecto. Ejemplos:

uv run pulso fuentes
uv run pulso ingest trafico
uv run pulso silver trafico --fecha 2026-12-13
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import typer

from pulso_madrid.ingest import (
    INGESTORS,
    catalogo_trafico_historico,
    ingest_trafico_historico,
)
from pulso_madrid.logging import setup_logging
from pulso_madrid.silver import bicimad as silver_bicimad
from pulso_madrid.silver import calidad_aire as silver_aire
from pulso_madrid.silver import trafico as silver_trafico
from pulso_madrid.silver import trafico_15min as silver_trafico_15min
from pulso_madrid.sources.trafico_historico import Mes

MADRID = ZoneInfo("Europe/Madrid")

app = typer.Typer(help="Pulso de Madrid: ingesta de datos de la ciudad", no_args_is_help=True)

SILVER_BUILDERS = {
    "trafico": silver_trafico.build,
    "calidad_aire": silver_aire.build,
    "bicimad": silver_bicimad.build,
}


@app.callback()
def _main(log_level: str = typer.Option("INFO", help="DEBUG, INFO, WARNING...")) -> None:
    setup_logging(log_level)


@app.command()
def fuentes() -> None:
    """Lista las fuentes disponibles."""
    for name in INGESTORS:
        silver = "sí" if name in SILVER_BUILDERS else "pendiente"
        typer.echo(f"- {name:15} silver: {silver}")


@app.command()
def ingest(fuente: str = typer.Argument(..., help="Nombre de la fuente (ver 'fuentes')")) -> None:
    """Descarga una fuente y la guarda en bronze."""
    if fuente not in INGESTORS:
        raise typer.BadParameter(f"Fuente desconocida. Opciones: {', '.join(INGESTORS)}")
    records = INGESTORS[fuente](None)
    for r in records:
        estado = "duplicado (omitido)" if r.duplicate else r.path
        typer.echo(f"{r.source}: {r.size_bytes} bytes -> {estado}")


@app.command()
def silver(
    fuente: str = typer.Argument(...),
    fecha: str = typer.Option(None, help="AAAA-MM-DD (por defecto, hoy en Madrid)"),
) -> None:
    """Procesa los ficheros bronze de un día y escribe la tabla silver (Delta)."""
    if fuente not in SILVER_BUILDERS:
        raise typer.BadParameter(f"Silver disponible para: {', '.join(SILVER_BUILDERS)}")
    dia = date.fromisoformat(fecha) if fecha else datetime.now(MADRID).date()
    filas = SILVER_BUILDERS[fuente](dia)
    typer.echo(f"silver/{fuente} fecha={dia}: {filas} filas")


backfill_app = typer.Typer(help="Carga de datos históricos", no_args_is_help=True)
app.add_typer(backfill_app, name="backfill")


@backfill_app.command("meses")
def backfill_meses() -> None:
    """Lista los meses del histórico de tráfico disponibles en el catálogo."""
    catalogo = catalogo_trafico_historico()
    meses = list(catalogo)
    typer.echo(f"{len(meses)} meses disponibles: de {meses[0]} a {meses[-1]}")


@backfill_app.command("trafico")
def backfill_trafico(
    desde: str = typer.Option(..., help="Primer mes, AAAA-MM"),
    hasta: str = typer.Option(None, help="Último mes, AAAA-MM (por defecto = desde)"),
    solo_descarga: bool = typer.Option(False, help="Bajar a bronze sin procesar a silver"),
    forzar: bool = typer.Option(False, help="Volver a descargar aunque ya esté en bronze"),
) -> None:
    """Descarga el histórico de tráfico (un ZIP de ~90 MB por mes) y lo procesa a silver."""
    inicio, fin = Mes.parse(desde), Mes.parse(hasta or desde)
    if fin < inicio:
        raise typer.BadParameter("--hasta es anterior a --desde")

    catalogo = catalogo_trafico_historico()
    mes, total = inicio, 0
    while mes <= fin:
        if mes not in catalogo:
            typer.echo(f"{mes}: no está en el catálogo, se omite")
        else:
            rec = ingest_trafico_historico(mes, catalogo[mes], force=forzar)
            estado = f"{rec.size_bytes / 1e6:.0f} MB descargados" if rec else "ya en bronze"
            if solo_descarga:
                typer.echo(f"{mes}: {estado}")
            else:
                filas = silver_trafico_15min.build_mes(mes)
                total += filas
                typer.echo(f"{mes}: {estado} -> silver/trafico_15min: {filas:,} filas")
        mes = mes.siguiente()
    if not solo_descarga:
        typer.echo(f"Total: {total:,} filas")


if __name__ == "__main__":
    app()
