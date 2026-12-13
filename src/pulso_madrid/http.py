"""Cliente HTTP compartido con reintentos y backoff exponencial."""

import httpx
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential_jitter,
)

from pulso_madrid.config import Settings, get_settings
from pulso_madrid.logging import get_logger

log = get_logger(__name__)


def _is_retryable(exc: BaseException) -> bool:
    """Reintenta errores de red y 5xx/429; un 4xx es un error nuestro y no se reintenta."""
    if isinstance(exc, httpx.TransportError):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        return code == 429 or code >= 500
    return False


def make_client(settings: Settings | None = None) -> httpx.Client:
    settings = settings or get_settings()
    return httpx.Client(
        timeout=settings.http_timeout_s,
        headers={"User-Agent": settings.user_agent},
        follow_redirects=True,
    )


def fetch(
    client: httpx.Client,
    method: str,
    url: str,
    *,
    max_attempts: int | None = None,
    **kwargs: object,
) -> httpx.Response:
    attempts = max_attempts or get_settings().http_max_retries

    @retry(
        retry=retry_if_exception(_is_retryable),
        stop=stop_after_attempt(attempts),
        wait=wait_exponential_jitter(initial=1, max=30),
        reraise=True,
    )
    def _do() -> httpx.Response:
        log.debug("http_request", method=method, url=url)
        resp = client.request(method, url, **kwargs)  # type: ignore[arg-type]
        resp.raise_for_status()
        return resp

    return _do()
