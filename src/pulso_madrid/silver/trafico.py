"""Bronze -> silver para tráfico: parseo, tipado, coordenadas WGS84 y deduplicado."""

from datetime import date

import polars as pl
from pyproj import Transformer

from pulso_madrid.bronze import BronzeWriter
from pulso_madrid.config import Settings, get_settings
from pulso_madrid.logging import get_logger
from pulso_madrid.silver import write_partition
from pulso_madrid.sources import trafico

log = get_logger(__name__)

# UTM ETRS89 30N -> WGS84 (lat/lon), para poder pintarlo en un mapa y cruzarlo por cercanía
_UTM_TO_WGS84 = Transformer.from_crs("EPSG:25830", "EPSG:4326", always_xy=True)

SCHEMA = pl.Schema(
    {
        "medido_en": pl.Datetime("us", "Europe/Madrid"),
        "fecha": pl.String(),
        "idelem": pl.Int64(),
        "descripcion": pl.String(),
        "intensidad": pl.Float64(),
        "ocupacion": pl.Float64(),
        "carga": pl.Float64(),
        "nivel_servicio": pl.Int8(),
        "velocidad": pl.Float64(),
        "error": pl.Boolean(),
        "lat": pl.Float64(),
        "lon": pl.Float64(),
    }
)


def to_dataframe(records: list[dict]) -> pl.DataFrame:
    if not records:
        return pl.DataFrame(schema=SCHEMA)

    df = pl.DataFrame(records, infer_schema_length=None)
    for col in ("descripcion", "velocidad", "st_x", "st_y", "error", "nivelServicio"):
        if col not in df.columns:
            df = df.with_columns(pl.lit(None).alias(col))

    lon, lat = _UTM_TO_WGS84.transform(
        df["st_x"].cast(pl.Float64()).to_numpy(), df["st_y"].cast(pl.Float64()).to_numpy()
    )
    medido_en = (
        pl.col("fecha_hora")
        .str.strptime(pl.Datetime("us"), "%d/%m/%Y %H:%M:%S", strict=False)
        .dt.replace_time_zone("Europe/Madrid")
    )
    return (
        df.with_columns(
            medido_en.alias("medido_en"),
            pl.col("idelem").cast(pl.Int64()),
            pl.col("nivelServicio").cast(pl.Int8()).alias("nivel_servicio"),
            (pl.col("error") == "S").alias("error"),
            pl.Series("lat", lat),
            pl.Series("lon", lon),
        )
        .with_columns(pl.col("medido_en").dt.strftime("%Y-%m-%d").alias("fecha"))
        .select(list(SCHEMA))
        .cast({k: v for k, v in SCHEMA.items() if k not in ("medido_en",)})
        # Un mismo punto y minuto puede llegar en varias descargas: nos quedamos con uno
        .unique(subset=["idelem", "medido_en"], keep="last")
        .sort(["medido_en", "idelem"])
    )


def build(ingest_date: date, settings: Settings | None = None) -> int:
    s = settings or get_settings()
    writer = BronzeWriter(s.bronze_dir)
    files = writer.files_for_local_day(trafico.SOURCE, ingest_date)
    log.info("silver_trafico_start", date=str(ingest_date), files=len(files))

    records: list[dict] = []
    for f in files:
        try:
            records.extend(trafico.parse(f.read_bytes()))
        except Exception as exc:  # un fichero corrupto no debe tumbar el día entero
            log.error("bronze_file_unparseable", file=str(f), error=str(exc))

    df = to_dataframe(records).filter(pl.col("fecha") == ingest_date.isoformat())
    return write_partition(df, s.silver_dir / "trafico", "fecha", ingest_date.isoformat())
