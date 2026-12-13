import httpx
import pytest
import respx

from pulso_madrid.ingest import ingest_bicimad, ingest_trafico
from pulso_madrid.sources import emt, trafico


@respx.mock
def test_ingest_trafico_guarda_en_bronze(settings, fixture_bytes):
    respx.get(trafico.URL).mock(
        return_value=httpx.Response(200, content=fixture_bytes("trafico_pm.xml"))
    )
    [rec] = ingest_trafico(settings)
    assert not rec.duplicate
    assert (settings.bronze_dir / "_manifest" / "trafico.jsonl").exists()


@respx.mock
def test_reintenta_en_5xx(settings, fixture_bytes):
    route = respx.get(trafico.URL).mock(
        side_effect=[httpx.Response(503), httpx.Response(200, content=b"<pms/>")]
    )
    ingest_trafico(settings)
    assert route.call_count == 2


@respx.mock
def test_no_reintenta_en_4xx(settings):
    route = respx.get(trafico.URL).mock(return_value=httpx.Response(404))
    with pytest.raises(httpx.HTTPStatusError):
        ingest_trafico(settings)
    assert route.call_count == 1


@respx.mock
def test_ingest_bicimad_hace_login(settings, fixture_bytes):
    login = respx.get(emt.BASE_URL + emt.LOGIN_PATH).mock(
        return_value=httpx.Response(200, json={"code": "01", "data": [{"accessToken": "tok"}]})
    )
    stations = respx.get(emt.BASE_URL + emt.BICIMAD_STATIONS_PATH).mock(
        return_value=httpx.Response(200, content=fixture_bytes("bicimad_stations.json"))
    )
    [rec] = ingest_bicimad(settings)
    assert login.called and stations.calls[0].request.headers["accessToken"] == "tok"
    assert rec.source == "bicimad"
