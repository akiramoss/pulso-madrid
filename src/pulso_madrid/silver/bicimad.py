"""Bronze -> silver para BiciMAD: una foto del estado de cada estación por captura."""

from datetime import date

import polars as pl

from pulso_madrid.bronze import BronzeWriter
from pulso_madrid.config import Settings, get_settings
from pulso_madrid.logging import get_logger
from pulso_madrid.silver import write_partition
from pulso_madrid.sources import emt

log = get_logger(__name__)

SCHEMA = pl.Schema(
    {
        "capturado_en": pl.Datetime("us", "Europe/Madrid"),
        "fecha": pl.String(),
        "id_estacion": pl.Int64(),
        "numero": pl.String(),
        "nombre": pl.String(),
        "direccion": pl.String(),
        "tipo": pl.String(),
        "activa": pl.Boolean(),
        "no_disponible": pl.Boolean(),
        "bicis_disponibles": pl.Int32(),
        "huecos_libres": pl.Int32(),
        "total_bases": pl.Int32(),
        "bases_sin_uso": pl.Int32(),
        "reservas": pl.Int32(),
        "ocupacion_nivel": pl.Int8(),
        "ocupacion_pct": pl.Float64(),
        "vacia": pl.Boolean(),
        "llena": pl.Boolean(),
        "lat": pl.Float64(),
        "lon": pl.Float64(),
    }
)


def to_dataframe(records: list[dict]) -> pl.DataFrame:
    if not records:
        return pl.DataFrame(schema=SCHEMA)

    bicis = pl.col("bicis_disponibles")
    huecos = pl.col("huecos_libres")
    operativa = pl.col("activa") & ~pl.col("no_disponible")
    return (
        pl.DataFrame(records, infer_schema_length=None)
        .rename({"id": "id_estacion"})
        .with_columns(
            pl.col("capturado_en")
            .str.strptime(pl.Datetime("us"), "%Y-%m-%dT%H:%M:%S%.f", strict=False)
            .dt.replace_time_zone("Europe/Madrid", ambiguous="earliest", non_existent="null")
        )
        .with_columns(
            pl.col("capturado_en").dt.strftime("%Y-%m-%d").alias("fecha"),
            # Bases que no son ni bici ni hueco: averiadas, bloqueadas o reservadas
            (pl.col("total_bases") - bicis - huecos).clip(lower_bound=0).alias("bases_sin_uso"),
            # % de bicis sobre las bases utilizables (bicis + huecos)
            pl.when(bicis + huecos > 0)
            .then(bicis / (bicis + huecos) * 100)
            .otherwise(None)
            .alias("ocupacion_pct"),
            (operativa & (bicis == 0)).alias("vacia"),
            (operativa & (huecos == 0)).alias("llena"),
        )
        .select(list(SCHEMA))
        .cast({k: v for k, v in SCHEMA.items() if k != "capturado_en"})
        .unique(subset=["id_estacion", "capturado_en"], keep="last")
        .sort(["capturado_en", "id_estacion"])
    )


def build(day: date, settings: Settings | None = None) -> int:
    s = settings or get_settings()
    files = BronzeWriter(s.bronze_dir).files_for_local_day(emt.SOURCE_BICIMAD, day)
    log.info("silver_bicimad_start", date=str(day), files=len(files))

    records: list[dict] = []
    for f in files:
        try:
            records.extend(emt.parse_bicimad(f.read_bytes()))
        except Exception as exc:
            log.error("bronze_file_unparseable", file=str(f), error=str(exc))

    df = to_dataframe(records).filter(pl.col("fecha") == day.isoformat())
    return write_partition(df, s.silver_dir / "bicimad_estado", "fecha", day.isoformat())
