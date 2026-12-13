"""Configuración centralizada. Se lee de variables de entorno o de un fichero .env."""

from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_prefix="PULSO_", extra="ignore", env_file_encoding="utf-8"
    )

    # Raíz del data lake local (bronze/, silver/, gold/ cuelgan de aquí)
    data_dir: Path = Path("data")

    # HTTP
    http_timeout_s: float = 30.0
    http_max_retries: int = 4
    user_agent: str = "pulso-madrid/0.1 (proyecto educativo; github.com/akiramoss/pulso-madrid)"

    # EMT MobilityLabs (https://mobilitylabs.emtmadrid.es) — necesarios para BiciMAD y autobuses
    emt_client_id: str | None = None
    emt_passkey: SecretStr | None = None

    # Paradas de autobús EMT a monitorizar (ids separados por coma en el .env)
    emt_stop_ids: list[int] = [72, 1360, 3172]

    @property
    def bronze_dir(self) -> Path:
        return self.data_dir / "bronze"

    @property
    def silver_dir(self) -> Path:
        return self.data_dir / "silver"

    @property
    def gold_dir(self) -> Path:
        return self.data_dir / "gold"

    @property
    def emt_enabled(self) -> bool:
        return bool(self.emt_client_id and self.emt_passkey)


@lru_cache
def get_settings() -> Settings:
    return Settings()
