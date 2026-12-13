"""Capa silver: datos limpios, tipados y deduplicados en tablas Delta."""

from pathlib import Path

import polars as pl
from deltalake import write_deltalake

from pulso_madrid.logging import get_logger

log = get_logger(__name__)


def write_partition(df: pl.DataFrame, table_path: Path, partition_col: str, value: str) -> int:
    """Escribe (o reescribe) una partición completa de una tabla Delta.

    Reprocesar el mismo día sustituye sus datos en vez de duplicarlos: es la forma más
    simple de conseguir un pipeline idempotente.
    """
    if df.is_empty():
        log.warning("silver_empty_partition", table=str(table_path), value=value)
        return 0
    table_path.parent.mkdir(parents=True, exist_ok=True)
    table_exists = (table_path / "_delta_log").exists()
    write_deltalake(
        str(table_path),
        df.to_arrow(),
        mode="overwrite",
        partition_by=[partition_col],
        # Si la tabla ya existe, solo se sustituye la partición de ese día
        predicate=f"{partition_col} = '{value}'" if table_exists else None,
    )
    log.info("silver_written", table=str(table_path), partition=value, rows=df.height)
    return df.height
