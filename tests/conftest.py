from pathlib import Path

import pytest

from pulso_madrid.config import Settings

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixture_bytes():
    def _load(name: str) -> bytes:
        return (FIXTURES / name).read_bytes()

    return _load


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        http_max_retries=2,
        emt_client_id="test-client",
        emt_passkey="test-pass",  # type: ignore[arg-type]
        _env_file=None,  # type: ignore[call-arg]
    )
