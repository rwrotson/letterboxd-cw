"""Shared helpers for CLI commands (fetcher construction, progress console)."""

from rich.console import Console

from letterboxd_cw.core.settings import FetchEngine, get_fetcher_config, get_paths_config
from letterboxd_cw.scraping.cache import ResponseCache
from letterboxd_cw.scraping.fetcher import Fetcher, build_fetcher


def make_fetcher(
    *,
    proxy: str | None = None,
    engine: FetchEngine | None = None,
    no_cache: bool = False,
) -> Fetcher:
    """Build a fetcher from configuration, applying per-invocation overrides."""
    config = get_fetcher_config().model_copy()
    if proxy is not None:
        config.proxy = proxy
    if engine is not None:
        config.engine = engine
    paths = get_paths_config()
    cache = ResponseCache(
        enabled=paths.cache_enabled and not no_cache,
        ttl=paths.cache_ttl,
    )
    return build_fetcher(config, cache)


def progress_console() -> Console:
    """Return a stderr console so progress bars never pollute stdout/JSON output."""
    return Console(stderr=True)
