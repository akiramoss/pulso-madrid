"""CLI del proyecto. Ejemplos:

uv run pulso fuentes
uv run pulso ingest trafico
uv run pulso silver trafico --fecha 2026-12-13
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import typer

from pulso_madrid.ingest import INGESTORS
from pulso_madrid.logging import setup_logging
from pulso_madrid.silver import bicimad as silver_bicimad
from pulso_madrid.silver import calidad_aire as silver_aire
from pulso_madrid.silver import trafico as silver_trafico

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


if __name__ == "__main__":
    app()
