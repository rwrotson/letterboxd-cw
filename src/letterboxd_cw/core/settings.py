"""Application settings, configurable via ``LETTERBOXD_CW_*`` env vars or ``.env``."""

from enum import StrEnum
from functools import cache
from pathlib import Path

from platformdirs import user_cache_path
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_NAME = "letterboxd-cw"


class Settings(BaseSettings):
    """Top-level application settings placeholder."""

    model_config = SettingsConfigDict(
        env_prefix="LETTERBOXD_CW_",
        env_file=".env",
        extra="ignore",
    )


class FetchEngine(StrEnum):
    """Which HTTP engine to use for scraping."""

    auto = "auto"
    curl_cffi = "curl_cffi"
    playwright = "playwright"


class FetcherConfig(BaseSettings):
    """Configuration for the Cloudflare-capable fetcher."""

    model_config = SettingsConfigDict(
        env_prefix="LETTERBOXD_CW_FETCH_",
        env_file=".env",
        extra="ignore",
    )

    engine: FetchEngine = FetchEngine.auto
    impersonate: str = "chrome"
    proxy: str | None = None
    proxy_file: Path | None = None
    timeout: float = 30.0
    max_retries: int = 3
    min_delay: float = 0.5
    concurrency: int = 8
    user_agent: str | None = None

    def proxies(self) -> list[str]:
        """Return the list of proxy URLs from ``proxy`` and/or ``proxy_file``."""
        proxies: list[str] = []
        if self.proxy:
            proxies.extend(p.strip() for p in self.proxy.split(",") if p.strip())
        if self.proxy_file and self.proxy_file.exists():
            proxies.extend(
                line.strip()
                for line in self.proxy_file.read_text(encoding="utf-8").splitlines()
                if line.strip() and not line.startswith("#")
            )
        return proxies


class PathsConfig(BaseSettings):
    """Filesystem locations for config, output and cache."""

    model_config = SettingsConfigDict(
        env_prefix="LETTERBOXD_CW_",
        env_file=".env",
        extra="ignore",
    )

    config_dir: Path = Path("config")
    output_dir: Path = Path("output")
    cache_dir: Path = user_cache_path(APP_NAME)
    cache_enabled: bool = True
    cache_ttl: int = 0  # seconds; 0 disables expiry


@cache
def get_fetcher_config() -> FetcherConfig:
    """Return the cached fetcher configuration."""
    return FetcherConfig()


@cache
def get_paths_config() -> PathsConfig:
    """Return the cached paths configuration."""
    return PathsConfig()
