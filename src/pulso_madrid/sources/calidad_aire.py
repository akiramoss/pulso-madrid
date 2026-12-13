"""Calidad del aire en tiempo real del Ayuntamiento de Madrid.

- Catálogo: https://datos.gob.es/es/catalogo/l01280796-calidad-del-aire-datos-en-tiempo-real1
- Formato: JSON/XML/CSV. Se actualiza cada 20 min (minutos 15, 35 y 55).
- Los valores NO están validados todavía (flag V = válido, N = no válido).
- Interpretación de campos: PDF "Interpretación de datos de calidad del aire".

Cada registro de origen es una fila "ancha": una estación + una magnitud + un día,
con 24 columnas de valor (H01..H24) y 24 de validación (V01..V24).
El parser la pasa a formato "largo": una fila por estación, magnitud y hora.
"""

import json
from typing import Any

SOURCE = "calidad_aire"
URL = "https://ciudadesabiertas.madrid.es/dynamicAPI/API/query/calair_tiemporeal.json?pageSize=5000"
EXT = "json"

# Códigos de MAGNITUD más habituales
MAGNITUDES = {
    1: "SO2",
    6: "CO",
    7: "NO",
    8: "NO2",
    9: "PM2.5",
    10: "PM10",
    12: "NOx",
    14: "O3",
    20: "TOL",
    30: "BEN",
    35: "EBE",
    42: "TCH",
    43: "CH4",
    44: "NMHC",
}


def _extract_rows(data: Any) -> list[dict[str, Any]]:
    """La API puede envolver las filas en distintas claves; buscamos la lista."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("records", "data", "result", "results", "items"):
            if isinstance(data.get(key), list):
                return data[key]
    raise ValueError("No se encontró la lista de registros en la respuesta de calidad del aire")


def _get(row: dict[str, Any], key: str) -> Any:
    # Tolerar mayúsculas/minúsculas en los nombres de columna
    return row.get(key, row.get(key.lower()))


def parse(payload: bytes) -> list[dict[str, Any]]:
    rows = _extract_rows(json.loads(payload))
    out: list[dict[str, Any]] = []
    for row in rows:
        provincia = int(_get(row, "PROVINCIA"))
        municipio = int(_get(row, "MUNICIPIO"))
        estacion = int(_get(row, "ESTACION"))
        magnitud = int(_get(row, "MAGNITUD"))
        anio, mes, dia = int(_get(row, "ANO")), int(_get(row, "MES")), int(_get(row, "DIA"))
        codigo_estacion = f"{provincia:02d}{municipio:03d}{estacion:03d}"

        for h in range(1, 25):
            raw_value = _get(row, f"H{h:02d}")
            flag = _get(row, f"V{h:02d}")
            if raw_value in (None, ""):
                continue
            out.append(
                {
                    "codigo_estacion": codigo_estacion,
                    "magnitud": magnitud,
                    "contaminante": MAGNITUDES.get(magnitud, f"MAG_{magnitud}"),
                    "anio": anio,
                    "mes": mes,
                    "dia": dia,
                    "hora": h,  # H01 = valor de 00:00 a 01:00
                    "valor": float(str(raw_value).replace(",", ".")),
                    "valido": flag == "V",
                }
            )
    return out
