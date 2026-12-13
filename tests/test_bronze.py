import json
from datetime import UTC, date, datetime

from pulso_madrid.bronze import BronzeWriter


def test_escribe_particionado_y_manifiesto(tmp_path):
    w = BronzeWriter(tmp_path)
    ts = datetime(2026, 12, 13, 8, 5, tzinfo=UTC)
    rec = w.write("trafico", b"<pms/>", url="http://x", ext="xml", fetched_at=ts)

    assert rec.path.endswith("trafico/ingest_date=2026-12-13/trafico_20261213T080500Z.xml")
    manifest = (tmp_path / "_manifest" / "trafico.jsonl").read_text().strip().splitlines()
    assert json.loads(manifest[0])["sha256"] == rec.sha256


def test_omite_duplicados_consecutivos(tmp_path):
    w = BronzeWriter(tmp_path)
    w.write("trafico", b"same", url="u", ext="xml")
    dup = w.write("trafico", b"same", url="u", ext="xml")
    assert dup.duplicate is True
    nuevo = w.write("trafico", b"different", url="u", ext="xml")
    assert nuevo.duplicate is False


def test_dia_local_lee_dos_particiones_utc(tmp_path):
    w = BronzeWriter(tmp_path)
    w.write("t", b"a", url="u", ext="xml", fetched_at=datetime(2026, 12, 12, 23, 30, tzinfo=UTC))
    w.write("t", b"b", url="u", ext="xml", fetched_at=datetime(2026, 12, 13, 10, 0, tzinfo=UTC))
    assert len(w.files_for_local_day("t", date(2026, 12, 13))) == 2
