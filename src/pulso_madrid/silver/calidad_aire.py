"""Bronze -> silver para calidad del aire: formato largo, timestamp y deduplicado."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

import polars as pl

from pulso_madrid.bronze import BronzeWriter
from pulso_madrid.config import Settings, get_settings
from pulso_madrid.logging import get_logger
from pulso_madrid.silver import write_partition
from pulso_madrid.sources import calidad_aire

log = get_logger(__name__)

SCHEMA = pl.Schema(
    {
        "medido_en": pl.Datetime("us", "Europe/Madrid"),
        "fecha": pl.String(),
        "codigo_estacion": pl.String(),
        "magnitud": pl.Int16(),
        "contaminante": pl.String(),
        "valor": pl.Float64(),
        "valido": pl.Boolean(),
    }
)


def to_dataframe(records: list[dict], now: datetime | None = None) -> pl.DataFrame:
    now = now or datetime.now(ZoneInfo("Europe/Madrid"))
    if not records:
        return pl.DataFrame(schema=SCHEMA)
    df = pl.DataFrame(records)
    # H01 es el promedio de 00:00-01:00 -> lo fechamos al final del intervalo
    medido_en = (
        pl.datetime(pl.col("anio"), pl.col("mes"), pl.col("dia"))
        + pl.duration(hours=pl.col("hora"))
    ).dt.replace_time_zone("Europe/Madrid", ambiguous="earliest", non_existent="null")
    return (
        df.with_columns(
            medido_en.alias("medido_en"),
            # La fecha es la del día medido (H24 = 24:00 sigue siendo de ese día)
            pl.date(pl.col("anio"), pl.col("mes"), pl.col("dia"))
            .dt.strftime("%Y-%m-%d")
            .alias("fecha"),
        )
        # La API rellena las horas aún no medidas con 0 y flag N: no son datos reales
        .filter(pl.col("medido_en") <= now)
        .select(list(SCHEMA))
        .cast({k: v for k, v in SCHEMA.items() if k != "medido_en"})
        # Cada descarga trae el día completo hasta la hora actual: nos quedamos con el último
        .unique(subset=["codigo_estacion", "magnitud", "medido_en"], keep="last")
        .sort(["medido_en", "codigo_estacion", "magnitud"])
    )


def build(ingest_date: date, settings: Settings | None = None) -> int:
    s = settings or get_settings()
    writer = BronzeWriter(s.bronze_dir)
    files = writer.files_for_local_day(calidad_aire.SOURCE, ingest_date)
    log.info("silver_calidad_aire_start", date=str(ingest_date), files=len(files))

    records: list[dict] = []
    for f in files:
        try:
            records.extend(calidad_aire.parse(f.read_bytes()))
        except Exception as exc:
            log.error("bronze_file_unparseable", file=str(f), error=str(exc))

    df = to_dataframe(records).filter(pl.col("fecha") == ingest_date.isoformat())
    return write_partition(df, s.silver_dir / "calidad_aire", "fecha", ingest_date.isoformat())
