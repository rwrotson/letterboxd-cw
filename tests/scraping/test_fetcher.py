from pathlib import Path

import pytest

from letterboxd_cw.core.settings import FetchEngine, FetcherConfig
from letterboxd_cw.scraping.cache import ResponseCache
from letterboxd_cw.scraping.fetcher import (
    AutoFetcher,
    CurlCffiFetcher,
    FetchError,
    build_fetcher,
)


class _Resp:
    def __init__(self, text: str, status_code: int = 200) -> None:
        self.text = text
        self.status_code = status_code


class _Session:
    def __init__(self, responses: list[_Resp]) -> None:
        self._responses = responses
        self.calls = 0

    def get(self, url: str, **kwargs: object) -> _Resp:  # noqa: ARG002
        resp = self._responses[min(self.calls, len(self._responses) - 1)]
        self.calls += 1
        return resp

    def close(self) -> None:
        return


def _config(**kw: object) -> FetcherConfig:
    base = {"min_delay": 0.0, "max_retries": 3}
    base.update(kw)
    return FetcherConfig(**base)


def test_get_success_and_caches(tmp_path: Path) -> None:
    cache = ResponseCache(enabled=True, directory=tmp_path)
    fetcher = CurlCffiFetcher(_config(), cache)
    session = _Session([_Resp("hello")])
    fetcher._session = lambda: session  # type: ignore[method-assign]  # noqa: SLF001
    assert fetcher.get("https://x/a") == "hello"
    # second call served from cache (session not used again)
    assert fetcher.get("https://x/a") == "hello"
    assert session.calls == 1


def test_retry_then_success() -> None:
    fetcher = CurlCffiFetcher(_config())
    session = _Session([_Resp("Just a moment", 403), _Resp("ok", 200)])
    fetcher._session = lambda: session  # type: ignore[method-assign]  # noqa: SLF001
    assert fetcher.get("https://x/b") == "ok"
    assert session.calls == 2


def test_retry_exhausted_raises() -> None:
    fetcher = CurlCffiFetcher(_config(max_retries=2))
    session = _Session([_Resp("Just a moment", 403)])
    fetcher._session = lambda: session  # type: ignore[method-assign]  # noqa: SLF001
    with pytest.raises(FetchError):
        fetcher.get("https://x/c")


def test_auto_fetcher_falls_back_to_playwright(monkeypatch: pytest.MonkeyPatch) -> None:
    auto = AutoFetcher(_config(max_retries=1))

    def _boom(*_a: object, **_k: object) -> str:
        raise FetchError("blocked")

    class _FakeFallback:
        def get(self, *_a: object, **_k: object) -> str:
            return "from-browser"

        def close(self) -> None:
            return

    monkeypatch.setattr(auto._primary, "get", _boom)  # noqa: SLF001
    monkeypatch.setattr(
        "letterboxd_cw.scraping.fetcher.PlaywrightFetcher",
        lambda *_a, **_k: _FakeFallback(),
    )
    assert auto.get("https://x/d") == "from-browser"


def test_build_fetcher_selects_engine() -> None:
    assert isinstance(build_fetcher(_config(engine=FetchEngine.curl_cffi)), CurlCffiFetcher)
    assert isinstance(build_fetcher(_config(engine=FetchEngine.auto)), AutoFetcher)
