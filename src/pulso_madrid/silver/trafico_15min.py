"""Bronze -> silver para el histórico de tráfico: mediciones cada 15 min por punto.

Tabla aparte de `silver.trafico` (ver ADR 0005): el tiempo real son fotos cada 5 min con
coordenadas; el histórico son agregados de 15 min sin coordenadas.
"""

import shutil
import tempfile
import zipfile
from pathlib import Path

import polars as pl
from deltalake import write_deltalake

from pulso_madrid.config import Settings, get_settings
from pulso_madrid.ingest import ruta_bronze_historico
from pulso_madrid.logging import get_logger
from pulso_madrid.sources.trafico_historico import Mes

log = get_logger(__name__)

TABLE = "trafico_15min"

SCHEMA = pl.Schema(
    {
        "medido_en": pl.Datetime("us", "Europe/Madrid"),
        "fecha": pl.String(),
        "id_punto": pl.Int32(),
        "tipo_elem": pl.String(),
        "intensidad": pl.Int32(),
        "ocupacion": pl.Int16(),
        "carga": pl.Int16(),
        "vmed": pl.Int16(),
        "error": pl.String(),
        "periodo_integracion": pl.Int16(),
    }
)

_MEDIDAS = ["intensidad", "ocupacion", "carga", "vmed"]


class FormatoNoSoportadoError(ValueError):
    pass


# Normalización de tipo_elem entre épocas
_TIPOS = {"PUNTOS MEDIDA URBANOS": "URB", "PUNTOS MEDIDA M-30": "M30"}


def detectar_formato(csv_path: Path) -> str:
    """Lee la cabecera y dice qué formato es.

    - "C" (finales de 2017 en adelante): id;fecha;tipo_elem;...  tipo_elem = URB/M30/C30
    - "B" (finales de 2014 a mediados de 2017): idelem;fecha;identif;tipo_elem;...
      tipo_elem = "PUNTOS MEDIDA URBANOS" / "PUNTOS MEDIDA M-30". idelem = mismo id que hoy.
    - "A" (hasta mediados de 2014): identif;fecha;...  otra numeración de puntos: no soportado.
    """
    with csv_path.open("rb") as f:
        cabecera = f.readline().decode("utf-8", "replace")
    cols = [c.strip().strip('"').lower() for c in cabecera.strip().split(";")]
    if cols and cols[0] == "id":
        return "C"
    if cols and cols[0] == "idelem":
        return "B"
    if cols and cols[0] == "identif":
        raise FormatoNoSoportadoError(
            "Formato anterior a mediados de 2014 (columna 'identif'): usa otra numeración "
            "de puntos de medida y no se puede cruzar con los datos actuales."
        )
    raise FormatoNoSoportadoError(f"Cabecera desconocida: {cols}")


def transformar(csv_path: Path) -> pl.LazyFrame:
    """CSV del Ayuntamiento -> LazyFrame con el esquema silver (sin ejecutar todavía)."""
    formato = detectar_formato(csv_path)
    raw = pl.scan_csv(
        csv_path,
        separator=";",
        quote_char='"',
        infer_schema=False,  # todo como texto; tipamos nosotros, sin sorpresas
        encoding="utf8-lossy",
    )
    raw = raw.rename(lambda c: c.strip().strip('"').lower())
    if formato == "B":
        raw = raw.rename({"idelem": "id"}).drop("identif")

    medidas = [pl.col(c).str.strip_chars().cast(pl.Int32, strict=False).alias(c) for c in _MEDIDAS]
    return (
        raw.with_columns(*medidas)
        .with_columns(
            # Negativo = sin dato (según la documentación oficial)
            *[pl.when(pl.col(c) < 0).then(None).otherwise(pl.col(c)).alias(c) for c in _MEDIDAS],
            pl.col("fecha")
            .str.strptime(pl.Datetime("us"), "%Y-%m-%d %H:%M:%S", strict=False)
            .dt.replace_time_zone("Europe/Madrid", ambiguous="earliest", non_existent="null")
            .alias("medido_en"),
            pl.col("id").cast(pl.Int32, strict=False).alias("id_punto"),
            pl.col("tipo_elem").str.strip_chars().replace(_TIPOS),
            pl.col("error").str.strip_chars().replace("", None),
            pl.col("periodo_integracion").cast(pl.Int16, strict=False),
        )
        .with_columns(pl.col("medido_en").dt.strftime("%Y-%m-%d").alias("fecha"))
        .filter(pl.col("medido_en").is_not_null() & pl.col("id_punto").is_not_null())
        .select(list(SCHEMA))
        .cast({k: v for k, v in SCHEMA.items() if k != "medido_en"})
    )


def build_mes(mes: Mes, settings: Settings | None = None) -> int:
    """Procesa el ZIP de un mes y (re)escribe sus particiones en la tabla Delta."""
    s = settings or get_settings()
    zip_path = ruta_bronze_historico(mes, s)
    if not zip_path.exists():
        raise FileNotFoundError(f"No está en bronze: {zip_path}. Ejecuta antes la descarga.")

    tabla = s.silver_dir / TABLE
    s.data_dir.mkdir(parents=True, exist_ok=True)
    # Temporal dentro del data lake (no en C:\Windows\Temp): el CSV ocupa ~1 GB
    with tempfile.TemporaryDirectory(dir=s.data_dir, prefix="_tmp_") as tmp:
        with zipfile.ZipFile(zip_path) as zf:
            csvs = [n for n in zf.namelist() if n.lower().endswith(".csv")]
            if len(csvs) != 1:
                raise ValueError(f"Se esperaba 1 CSV en {zip_path.name}, hay {csvs}")
            csv_path = Path(tmp) / "datos.csv"
            with zf.open(csvs[0]) as src, csv_path.open("wb") as dst:
                shutil.copyfileobj(src, dst, length=1 << 20)

        desde, hasta = f"{mes}-01", f"{mes.siguiente()}-01"
        df = (
            transformar(csv_path)
            .filter((pl.col("fecha") >= desde) & (pl.col("fecha") < hasta))
            .unique(subset=["id_punto", "medido_en"], keep="last")
            .collect(engine="streaming")
        )

    if df.is_empty():
        log.warning("silver_mes_vacio", mes=str(mes))
        return 0

    tabla.parent.mkdir(parents=True, exist_ok=True)
    existe = (tabla / "_delta_log").exists()
    write_deltalake(
        str(tabla),
        df.sort(["fecha", "id_punto", "medido_en"]).to_arrow(),
        mode="overwrite",
        partition_by=["fecha"],
        # Reprocesar un mes sustituye solo sus días: idempotente
        predicate=f"fecha >= '{desde}' AND fecha < '{hasta}'" if existe else None,
    )
    log.info("silver_written", table=TABLE, mes=str(mes), rows=df.height)
    return df.height
