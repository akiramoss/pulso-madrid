"""Capa bronze: guarda la respuesta cruda de cada fuente tal cual llega.

Principios:
- Nunca se modifica ni se parsea el payload: si mañana cambia el esquema, el dato
  original sigue aquí y se puede reprocesar.
- Particionado por fuente y fecha de ingesta (UTC): bronze/<fuente>/ingest_date=AAAA-MM-DD/
- Un manifiesto JSONL por fuente registra cada descarga (url, hash, tamaño, hora). Sirve
  de linaje y para no guardar dos veces el mismo contenido (idempotencia).
"""

import hashlib
import json
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from pulso_madrid.logging import get_logger

log = get_logger(__name__)


@dataclass(frozen=True)
class BronzeRecord:
    source: str
    url: str
    path: str
    sha256: str
    size_bytes: int
    fetched_at: str
    duplicate: bool = False


class BronzeWriter:
    def __init__(self, bronze_dir: Path) -> None:
        self.bronze_dir = bronze_dir

    def _manifest_path(self, source: str) -> Path:
        return self.bronze_dir / "_manifest" / f"{source}.jsonl"

    def last_hash(self, source: str) -> str | None:
        manifest = self._manifest_path(source)
        if not manifest.exists():
            return None
        last_line = None
        with manifest.open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    last_line = line
        return json.loads(last_line)["sha256"] if last_line else None

    def write(
        self,
        source: str,
        payload: bytes,
        *,
        url: str,
        ext: str,
        fetched_at: datetime | None = None,
        skip_duplicates: bool = True,
    ) -> BronzeRecord:
        fetched_at = fetched_at or datetime.now(UTC)
        digest = hashlib.sha256(payload).hexdigest()

        if skip_duplicates and digest == self.last_hash(source):
            log.info("bronze_duplicate_skipped", source=source, sha256=digest[:12])
            return BronzeRecord(
                source, url, "", digest, len(payload), fetched_at.isoformat(), duplicate=True
            )

        partition = self.bronze_dir / source / f"ingest_date={fetched_at:%Y-%m-%d}"
        partition.mkdir(parents=True, exist_ok=True)
        path = partition / f"{source}_{fetched_at:%Y%m%dT%H%M%SZ}.{ext}"
        # Escritura atómica: primero a .tmp y luego rename, para no dejar ficheros a medias
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_bytes(payload)
        tmp.replace(path)

        record = BronzeRecord(
            source=source,
            url=url,
            path=path.as_posix(),
            sha256=digest,
            size_bytes=len(payload),
            fetched_at=fetched_at.isoformat(),
        )
        manifest = self._manifest_path(source)
        manifest.parent.mkdir(parents=True, exist_ok=True)
        with manifest.open("a", encoding="utf-8") as f:
            f.write(json.dumps(asdict(record), ensure_ascii=False) + "\n")

        log.info("bronze_written", source=source, path=record.path, bytes=len(payload))
        return record

    def write_stream(
        self,
        source: str,
        chunks: Iterable[bytes],
        *,
        url: str,
        partition: str,
        filename: str,
    ) -> BronzeRecord:
        """Guarda un fichero grande trozo a trozo (sin cargarlo entero en memoria).

        Para cargas históricas: el particionado lo decide quien llama (p. ej. mes=2026-11)
        porque la fecha de ingesta no dice nada útil de un fichero de hace años.
        """
        fetched_at = datetime.now(UTC)
        target_dir = self.bronze_dir / source / partition
        target_dir.mkdir(parents=True, exist_ok=True)
        path = target_dir / filename
        tmp = path.with_suffix(path.suffix + ".tmp")
        digest = hashlib.sha256()
        size = 0
        with tmp.open("wb") as f:
            for chunk in chunks:
                f.write(chunk)
                digest.update(chunk)
                size += len(chunk)
        tmp.replace(path)

        record = BronzeRecord(
            source=source,
            url=url,
            path=path.as_posix(),
            sha256=digest.hexdigest(),
            size_bytes=size,
            fetched_at=fetched_at.isoformat(),
        )
        manifest = self._manifest_path(source)
        manifest.parent.mkdir(parents=True, exist_ok=True)
        with manifest.open("a", encoding="utf-8") as m:
            m.write(json.dumps(asdict(record), ensure_ascii=False) + "\n")
        log.info("bronze_written", source=source, path=record.path, bytes=size)
        return record

    def files_for_local_day(self, source: str, day: date) -> list[Path]:
        """Ficheros que pueden contener datos del día `day` en hora de Madrid.

        Bronze se particiona por fecha UTC y Madrid va 1-2 h por delante, así que el día
        local D empieza en la partición UTC D-1. Leemos ambas y silver filtra por fecha.
        """
        previous = (day - timedelta(days=1)).isoformat()
        return self.files_for_date(source, previous) + self.files_for_date(source, day.isoformat())

    def files_for_date(self, source: str, ingest_date: str) -> list[Path]:
        partition = self.bronze_dir / source / f"ingest_date={ingest_date}"
        if not partition.exists():
            return []
        return sorted(p for p in partition.iterdir() if not p.name.endswith(".tmp"))
