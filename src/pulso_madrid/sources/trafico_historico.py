"""Histórico de tráfico del Ayuntamiento de Madrid (desde 2013), un ZIP por mes.

- Ficha: https://datos.madrid.es/dataset/208627-0-transporte-ptomedida-historico
- Catálogo CKAN: /api/3/action/package_show?id=208627-0-transporte-ptomedida-historico
- Cada recurso es un ZIP (~90 MB) con un CSV (~4,4 M filas, ~1 GB) de mediciones cada 15 min.

Formato REAL (verificado con 11-2026.zip; difiere de la documentación oficial en PDF):

    id;"fecha";"tipo_elem";"intensidad";"ocupacion";"carga";"vmed";"error";periodo_integracion
    3395;"2026-11-01 08:00:00";"URB";"35";"0";"2";"0";"N";15

- Separador `;`, valores entre comillas, fin de línea CRLF.
- `fecha` en hora oficial de Madrid, formato AAAA-MM-DD HH:MM:SS (el PDF dice dd/mm/aaaa).
- `tipo_elem`: URB (urbano), M30, C30 (túneles de Calle 30). El PDF dice Urbano/M30.
- `error`: N, E, S o vacío. Valores negativos en las medidas = sin dato.
- No trae coordenadas: se cruzan por `id` con el dataset de ubicación de puntos de medida.

El formato ha cambiado con los años (comprobado mirando la cabecera de cada época):
- Finales 2017 -> hoy:      id;fecha;tipo_elem;...            (URB / M30 / C30)
- Finales 2014 -> mediados 2017: idelem;fecha;identif;tipo_elem;... ("PUNTOS MEDIDA URBANOS")
- Hasta mediados 2014:      identif;fecha;...  otra numeración de puntos -> no soportado
"""

import re
import unicodedata
from dataclasses import dataclass
from typing import Any

SOURCE = "trafico_historico"
DATASET_ID = "208627-0-transporte-ptomedida-historico"
CATALOG_URL = f"https://datos.madrid.es/api/3/action/package_show?id={DATASET_ID}"

MESES = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4, "mayo": 5, "junio": 6, "julio": 7,
    "agosto": 8, "septiembre": 9, "setiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}  # fmt: skip

_DESC_RE = re.compile(r"(?P<mes>[a-z]+)\s+(?P<anio>\d{4})\s*$")
_FILE_RE = re.compile(r"(?P<mes>\d{2})-(?P<anio>\d{4})\.zip$")


@dataclass(frozen=True, order=True)
class Mes:
    anio: int
    mes: int

    @classmethod
    def parse(cls, texto: str) -> "Mes":
        """Acepta 'AAAA-MM'."""
        anio, mes = texto.split("-")
        return cls(int(anio), int(mes))

    def __str__(self) -> str:
        return f"{self.anio:04d}-{self.mes:02d}"

    def siguiente(self) -> "Mes":
        return Mes(self.anio + (self.mes == 12), self.mes % 12 + 1)


def _sin_tildes(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def mes_de_recurso(resource: dict[str, Any]) -> Mes | None:
    """Deduce el mes de un recurso del catálogo.

    Los recursos antiguos solo lo dicen en la descripción ("Histórico de datos del tráfico.
    Marzo 2024"); los recientes también en el nombre del fichero ("03-2026.zip").
    """
    desc = _sin_tildes((resource.get("description") or "").strip().lower())
    if (m := _DESC_RE.search(desc)) and m["mes"] in MESES:
        return Mes(int(m["anio"]), MESES[m["mes"]])
    if m := _FILE_RE.search(resource.get("url") or ""):
        return Mes(int(m["anio"]), int(m["mes"]))
    return None


def parse_catalogo(body: dict[str, Any]) -> dict[Mes, str]:
    """Respuesta de package_show -> {mes: url del ZIP}."""
    out: dict[Mes, str] = {}
    for res in body["result"]["resources"]:
        if (res.get("format") or "").upper() != "ZIP":
            continue
        if (mes := mes_de_recurso(res)) is not None:
            out[mes] = res["url"]
    return dict(sorted(out.items()))
