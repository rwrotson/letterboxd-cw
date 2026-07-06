"""Cloudflare-capable HTTP fetching.

The default engine is :class:`CurlCffiFetcher`, which impersonates a real Chrome
TLS fingerprint and gets past DoesTheDogDie's Cloudflare protection without a
browser. :class:`PlaywrightFetcher` is an optional heavier fallback. Both honour
proxy configuration, retries, throttling and an on-disk cache.
"""

import threading
import time
from collections.abc import Mapping
from itertools import cycle
from typing import Protocol, runtime_checkable
from urllib.parse import urlencode

import structlog

from letterboxd_cw.core.settings import (
    FetchEngine,
    FetcherConfig,
    get_fetcher_config,
    get_paths_config,
)
from letterboxd_cw.scraping.cache import ResponseCache

log = structlog.get_logger()

_CHALLENGE_MARKERS = ("Just a moment", "cf-mitigated", "Checking your browser")
_RETRY_STATUS = frozenset({403, 429, 500, 502, 503, 504})


class FetchError(RuntimeError):
    """Raised when a URL cannot be fetched after all retries.

    ``challenge`` is True only when the failure looked like a Cloudflare block
    (worth escalating to a browser); it is False for transport errors such as
    proxy timeouts, where a browser fallback cannot help.
    """

    def __init__(self, message: str, *, challenge: bool = False) -> None:
        super().__init__(message)
        self.challenge = challenge


def _looks_like_challenge(status: int, body: str) -> bool:
    if status in _RETRY_STATUS:
        return True
    head = body[:2000]
    return any(marker in head for marker in _CHALLENGE_MARKERS)


@runtime_checkable
class Fetcher(Protocol):
    """Something that can return the text body of a URL."""

    def get(
        self,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        params: Mapping[str, str] | None = None,
    ) -> str:
        """Fetch *url* and return its decoded text body."""
        ...

    def close(self) -> None:
        """Release any underlying resources."""
        ...


class _RateLimiter:
    """Spaces each worker's request starts by at least ``min_delay`` seconds.

    Throttling is *per-thread* (thread-local state, no shared lock): every worker
    self-limits independently, so aggregate throughput scales with the pool size
    (~``concurrency / min_delay`` requests per second) rather than being pinned to
    a single global rate.
    """

    def __init__(self, min_delay: float) -> None:
        self._min_delay = min_delay
        self._local = threading.local()

    def wait(self) -> None:
        if self._min_delay <= 0:
            return
        next_allowed: float = getattr(self._local, "next_allowed", 0.0)
        now = time.monotonic()
        sleep_for = max(0.0, next_allowed - now)
        self._local.next_allowed = max(now, next_allowed) + self._min_delay
        if sleep_for:
            time.sleep(sleep_for)


class CurlCffiFetcher:
    """Fetch pages with ``curl_cffi`` using Chrome TLS impersonation."""

    def __init__(self, config: FetcherConfig, cache: ResponseCache | None = None) -> None:
        self._config = config
        self._cache = cache or ResponseCache(enabled=False)
        self._limiter = _RateLimiter(config.min_delay)
        self._local = threading.local()
        proxies = config.proxies()
        self._proxy_cycle = cycle(proxies) if proxies else None
        self._proxy_lock = threading.Lock()

    def _session(self):  # noqa: ANN202 - curl_cffi Session type
        session = getattr(self._local, "session", None)
        if session is None:
            from curl_cffi import requests  # noqa: PLC0415

            session = requests.Session(impersonate=self._config.impersonate)
            self._local.session = session
        return session

    def _next_proxy(self) -> str | None:
        if self._proxy_cycle is None:
            return None
        with self._proxy_lock:
            return next(self._proxy_cycle)

    def get(
        self,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        params: Mapping[str, str] | None = None,
    ) -> str:
        cached = self._cache.get(url) if params is None else None
        if cached is not None:
            return cached

        request_headers = dict(headers or {})
        if self._config.user_agent:
            request_headers.setdefault("User-Agent", self._config.user_agent)

        last_error: str = "unknown error"
        last_was_challenge = False
        for attempt in range(1, self._config.max_retries + 1):
            self._limiter.wait()
            proxy = self._next_proxy()
            proxies = {"http": proxy, "https": proxy} if proxy else None
            try:
                response = self._session().get(
                    url,
                    params=dict(params) if params else None,
                    headers=request_headers,
                    timeout=self._config.timeout,
                    proxies=proxies,
                )
            except Exception as exc:  # noqa: BLE001 - normalise transport errors
                last_error = f"{type(exc).__name__}: {exc}"
                last_was_challenge = False
                log.debug("fetch.error", url=url, attempt=attempt, error=last_error)
                if attempt < self._config.max_retries:
                    time.sleep(min(2**attempt, 10))
                continue

            body = response.text
            if _looks_like_challenge(response.status_code, body):
                last_error = f"HTTP {response.status_code} (challenge/blocked)"
                last_was_challenge = True
                log.debug("fetch.challenge", url=url, attempt=attempt, status=response.status_code)
                if attempt < self._config.max_retries:
                    time.sleep(min(2**attempt, 10))
                continue

            if params is None:
                self._cache.set(url, body)
            return body

        raise FetchError(f"Failed to fetch {url}: {last_error}", challenge=last_was_challenge)

    def close(self) -> None:
        session = getattr(self._local, "session", None)
        if session is not None:
            session.close()


class PlaywrightFetcher:
    """Fallback fetcher driving a headless Chromium via Playwright."""

    def __init__(self, config: FetcherConfig, cache: ResponseCache | None = None) -> None:
        self._config = config
        self._cache = cache or ResponseCache(enabled=False)
        self._limiter = _RateLimiter(config.min_delay)
        self._lock = threading.Lock()
        self._playwright = None
        self._browser = None

    def _ensure_browser(self):  # noqa: ANN202 - playwright Browser type
        if self._browser is not None:
            return self._browser
        try:
            from playwright.sync_api import sync_playwright  # noqa: PLC0415
        except ImportError as exc:  # pragma: no cover - optional dependency
            msg = (
                "Playwright is not installed. Install the browser extra with "
                "`uv sync --extra browser` and run `playwright install chromium`."
            )
            raise FetchError(msg) from exc
        self._playwright = sync_playwright().start()
        try:
            self._browser = self._playwright.chromium.launch(headless=True)
        except Exception as exc:  # surface a clear install hint
            msg = (
                "Playwright's Chromium is not installed. Run `uv run playwright install "
                "chromium` to enable the browser fallback engine."
            )
            raise FetchError(msg) from exc
        return self._browser

    def get(
        self,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        params: Mapping[str, str] | None = None,
    ) -> str:
        cached = self._cache.get(url) if params is None else None
        if cached is not None:
            return cached

        full_url = url
        if params:
            full_url = f"{url}?{urlencode(dict(params))}"

        proxies = self._config.proxies()
        with self._lock:
            browser = self._ensure_browser()
            context_kwargs: dict[str, object] = {}
            if proxies:
                context_kwargs["proxy"] = {"server": proxies[0]}
            context = browser.new_context(**context_kwargs)
            if headers:
                context.set_extra_http_headers(dict(headers))
            page = context.new_page()
            try:
                self._limiter.wait()
                page.goto(full_url, timeout=int(self._config.timeout * 1000))
                page.wait_for_load_state("networkidle")
                body = page.content()
            finally:
                context.close()

        if params is None:
            self._cache.set(url, body)
        return body

    def close(self) -> None:
        if self._browser is not None:
            self._browser.close()
            self._browser = None
        if self._playwright is not None:
            self._playwright.stop()
            self._playwright = None


class AutoFetcher:
    """Try curl_cffi first; escalate to Playwright when a challenge is hit."""

    def __init__(self, config: FetcherConfig, cache: ResponseCache | None = None) -> None:
        self._primary = CurlCffiFetcher(config, cache)
        self._config = config
        self._cache = cache
        self._fallback: PlaywrightFetcher | None = None

    def get(
        self,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        params: Mapping[str, str] | None = None,
    ) -> str:
        try:
            return self._primary.get(url, headers=headers, params=params)
        except FetchError as err:
            # Only a Cloudflare challenge is worth escalating to a browser; a
            # transport error (e.g. a dead/unreachable proxy) would just fail
            # again, so surface the real error instead.
            if not err.challenge:
                raise
            log.info("fetch.escalate_to_playwright", url=url)
            if self._fallback is None:
                self._fallback = PlaywrightFetcher(self._config, self._cache)
            return self._fallback.get(url, headers=headers, params=params)

    def close(self) -> None:
        self._primary.close()
        if self._fallback is not None:
            self._fallback.close()


def build_fetcher(
    config: FetcherConfig | None = None,
    cache: ResponseCache | None = None,
) -> Fetcher:
    """Construct the fetcher selected by *config* (defaults to the auto engine)."""
    config = config or get_fetcher_config()
    if cache is None:
        paths = get_paths_config()
        cache = ResponseCache(enabled=paths.cache_enabled, ttl=paths.cache_ttl)
    if config.engine is FetchEngine.curl_cffi:
        return CurlCffiFetcher(config, cache)
    if config.engine is FetchEngine.playwright:
        return PlaywrightFetcher(config, cache)
    return AutoFetcher(config, cache)
