"""EMT MobilityLabs: BiciMAD (estado de estaciones) y autobuses (llegadas a paradas).

Requiere registrarse en https://mobilitylabs.emtmadrid.es y crear una aplicación para
obtener X-ClientId y passKey. Swagger oficial: https://apidocs.emtmadrid.es

Flujo:
1. GET /v1/mobilitylabs/user/login/ con cabeceras X-ClientId + passKey (de la app) o
   email + password (de la cuenta) -> accessToken
2. Resto de llamadas con cabecera accessToken.

⚠️ Comprueba las rutas exactas en el Swagger antes de la primera ejecución: la EMT
versiona sus endpoints (v1/v2/v3) y a veces los cambia.
"""

import json
from typing import Any

import httpx

from pulso_madrid.http import fetch
from pulso_madrid.logging import get_logger

log = get_logger(__name__)

BASE_URL = "https://openapi.emtmadrid.es"
LOGIN_PATH = "/v1/mobilitylabs/user/login/"
BICIMAD_STATIONS_PATH = "/v2/transport/bicimad/stations/"
BUS_ARRIVALS_PATH = "/v2/transport/busemtmad/stops/{stop_id}/arrives/"

SOURCE_BICIMAD = "bicimad"
SOURCE_BUS = "emt_llegadas"


class EMTAuthError(RuntimeError):
    pass


class EMTClient:
    def __init__(self, client: httpx.Client, login_headers: dict[str, str]) -> None:
        self._client = client
        self._login_headers = login_headers
        self._token: str | None = None

    def login(self) -> str:
        try:
            resp = fetch(
                self._client,
                "GET",
                BASE_URL + LOGIN_PATH,
                headers=self._login_headers,
            )
        except httpx.HTTPStatusError as exc:
            # Mostrar el motivo que da la EMT (credenciales, app no activada...)
            raise EMTAuthError(
                f"Login EMT rechazado ({exc.response.status_code}): {exc.response.text[:300]}"
            ) from None
        body = resp.json()
        try:
            self._token = body["data"][0]["accessToken"]
        except (KeyError, IndexError, TypeError) as exc:
            raise EMTAuthError(f"Login EMT fallido: {body.get('description', body)}") from exc
        log.info("emt_login_ok")
        return self._token

    def _auth_headers(self) -> dict[str, str]:
        if not self._token:
            self.login()
        return {"accessToken": self._token or ""}

    def bicimad_stations_raw(self) -> bytes:
        resp = fetch(
            self._client, "GET", BASE_URL + BICIMAD_STATIONS_PATH, headers=self._auth_headers()
        )
        return resp.content

    def bus_arrivals_raw(self, stop_id: int) -> bytes:
        body = {
            "cultureInfo": "ES",
            "Text_StopRequired_YN": "Y",
            "Text_EstimationsRequired_YN": "Y",
            "Text_IncidencesRequired_YN": "N",
        }
        resp = fetch(
            self._client,
            "POST",
            BASE_URL + BUS_ARRIVALS_PATH.format(stop_id=stop_id),
            headers=self._auth_headers(),
            json=body,
        )
        return resp.content


def parse_bicimad(payload: bytes) -> list[dict[str, Any]]:
    """Una fila por estación con bicis y huecos disponibles.

    `capturado_en` viene en la cabecera de la respuesta (`datetime`, hora de Madrid) y se
    repite en cada fila para que cada estación sepa a qué instante pertenece.
    """
    body = json.loads(payload)
    capturado_en = body.get("datetime")
    out = []
    for st in body.get("data", []):
        coords = (st.get("geometry") or {}).get("coordinates") or [None, None]
        out.append(
            {
                "capturado_en": capturado_en,
                "id": st.get("id"),
                "nombre": st.get("name"),
                "numero": st.get("number"),
                "direccion": st.get("address"),
                "tipo": st.get("tipo_estacionPBSC"),
                "activa": st.get("activate") == 1,
                "no_disponible": st.get("no_available") == 1,
                "bicis_disponibles": st.get("dock_bikes"),
                "huecos_libres": st.get("free_bases"),
                "total_bases": st.get("total_bases"),
                "reservas": st.get("reservations_count"),
                "ocupacion_nivel": st.get("light"),
                "lon": coords[0],
                "lat": coords[1],
            }
        )
    return out
