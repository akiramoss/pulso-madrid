"""Tráfico en tiempo real del Ayuntamiento de Madrid (Informo).

- Catálogo: https://datos.gob.es/es/catalogo/l01280796-trafico-datos-del-trafico-en-tiempo-real
- Formato: XML, se actualiza cada ~5 minutos.
- Documentación de campos: PDF "puntosmedidatraficomdrid.pdf" en datos.madrid.es.

Estructura aproximada:

    <pms>
      <fecha_hora>13/12/2026 01:05:00</fecha_hora>
      <pm>
        <idelem>3409</idelem> <descripcion>...</descripcion>
        <intensidad>480</intensidad> <ocupacion>4</ocupacion> <carga>13</carga>
        <nivelServicio>0</nivelServicio> <intensidadSat>3000</intensidadSat>
        <error>N</error> <subarea>4504</subarea>
        <st_x>440203,6</st_x> <st_y>4473981,1</st_y>
        <velocidad>..</velocidad>   (solo puntos de la M-30)
      </pm>
      ...
    </pms>

Coordenadas en UTM ETRS89 huso 30N (EPSG:25830) con coma decimal.
"""

from typing import Any

from defusedxml import ElementTree

SOURCE = "trafico"
URL = "https://informo.madrid.es/informo/tmadrid/pm.xml"
EXT = "xml"

# nivelServicio: 0 fluido, 1 lento, 2 retenciones, 3 congestión.
# -1 no está documentado; en los datos reales aparece en sensores sin medición.
NIVEL_SERVICIO = {-1: "sin_datos", 0: "fluido", 1: "lento", 2: "retenciones", 3: "congestion"}

_NUMERIC_FIELDS = {
    "intensidad",
    "ocupacion",
    "carga",
    "nivelServicio",
    "intensidadSat",
    "velocidad",
    "st_x",
    "st_y",
}


def _to_number(value: str | None) -> float | None:
    if value is None or value.strip() == "":
        return None
    try:
        return float(value.strip().replace(",", "."))
    except ValueError:
        return None


def parse(payload: bytes) -> list[dict[str, Any]]:
    """Convierte el XML en una lista de diccionarios (un registro por punto de medida).

    Es tolerante: campos que falten se quedan a None y campos nuevos se conservan como
    texto. Así un cambio de esquema en origen no rompe la ingesta.
    """
    root = ElementTree.fromstring(payload)
    fecha_hora = root.findtext("fecha_hora")

    records: list[dict[str, Any]] = []
    for pm in root.iter("pm"):
        rec: dict[str, Any] = {"fecha_hora": fecha_hora}
        for child in pm:
            text = child.text.strip() if child.text else None
            rec[child.tag] = _to_number(text) if child.tag in _NUMERIC_FIELDS else text
        records.append(rec)
    return records
