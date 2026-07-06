import threading
from pathlib import Path

import pytest

import letterboxd_cw.scraping.fetcher as fetcher_mod
from letterboxd_cw.core.settings import FetchEngine, FetcherConfig
from letterboxd_cw.scraping.cache import ResponseCache
from letterboxd_cw.scraping.fetcher import (
    AutoFetcher,
    CurlCffiFetcher,
    FetchError,
    _looks_like_challenge,
    _RateLimiter,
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


def test_auto_fetcher_escalates_only_on_challenge(monkeypatch: pytest.MonkeyPatch) -> None:
    auto = AutoFetcher(_config(max_retries=1))

    def _challenge(*_a: object, **_k: object) -> str:
        raise FetchError("blocked", challenge=True)

    class _FakeFallback:
        def get(self, *_a: object, **_k: object) -> str:
            return "from-browser"

        def close(self) -> None:
            return

    monkeypatch.setattr(auto._primary, "get", _challenge)  # noqa: SLF001
    monkeypatch.setattr(
        "letterboxd_cw.scraping.fetcher.PlaywrightFetcher",
        lambda *_a, **_k: _FakeFallback(),
    )
    assert auto.get("https://x/d") == "from-browser"


def test_auto_fetcher_does_not_escalate_transport_error(monkeypatch: pytest.MonkeyPatch) -> None:
    auto = AutoFetcher(_config(max_retries=1))

    def _transport(*_a: object, **_k: object) -> str:
        raise FetchError("Timeout", challenge=False)

    monkeypatch.setattr(auto._primary, "get", _transport)  # noqa: SLF001
    # A proxy/transport error must surface, not silently escalate to a browser.
    with pytest.raises(FetchError, match="Timeout"):
        auto.get("https://x/e")


def test_curl_transport_error_is_not_a_challenge() -> None:
    fetcher = CurlCffiFetcher(_config(max_retries=1))

    class _BoomSession:
        def get(self, *_a: object, **_k: object) -> object:
            raise ConnectionError("proxy dead")

    fetcher._session = _BoomSession  # type: ignore[method-assign]  # noqa: SLF001
    with pytest.raises(FetchError) as excinfo:
        fetcher.get("https://x/f")
    assert excinfo.value.challenge is False


def test_build_fetcher_selects_engine() -> None:
    assert isinstance(build_fetcher(_config(engine=FetchEngine.curl_cffi)), CurlCffiFetcher)
    assert isinstance(build_fetcher(_config(engine=FetchEngine.auto)), AutoFetcher)


@pytest.mark.parametrize("marker", ["Just a moment", "Checking your browser", "cf-mitigated"])
def test_looks_like_challenge_body_markers(marker: str) -> None:
    assert _looks_like_challenge(200, f"<html>{marker}</html>")


@pytest.mark.parametrize("status", [403, 429, 500, 502, 503, 504])
def test_looks_like_challenge_retry_statuses(status: int) -> None:
    assert _looks_like_challenge(status, "")


def test_looks_like_challenge_negatives() -> None:
    assert not _looks_like_challenge(200, "<html>a normal page</html>")
    assert not _looks_like_challenge(404, "")  # 404 is not in the retry set


def test_rate_limiter_throttles_within_a_worker(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr(fetcher_mod.time, "monotonic", lambda: 100.0)
    monkeypatch.setattr(fetcher_mod.time, "sleep", sleeps.append)

    limiter = _RateLimiter(min_delay=0.5)
    limiter.wait()  # first call: nothing to wait for
    limiter.wait()  # immediate second call in the same thread: must space out

    assert sleeps == [0.5]


def test_rate_limiter_is_per_worker(monkeypatch: pytest.MonkeyPatch) -> None:
    sleeps: list[float] = []
    monkeypatch.setattr(fetcher_mod.time, "monotonic", lambda: 100.0)
    monkeypatch.setattr(fetcher_mod.time, "sleep", sleeps.append)

    limiter = _RateLimiter(min_delay=0.5)
    limiter.wait()
    limiter.wait()  # main thread throttles once (0.5)

    def worker() -> None:
        limiter.wait()  # a fresh thread has its own clock: no wait

    thread = threading.Thread(target=worker)
    thread.start()
    thread.join()

    assert sleeps == [0.5]  # only the main thread's second call slept


def test_next_proxy_cycles() -> None:
    fetcher = CurlCffiFetcher(_config(proxy="http://a,http://b"))
    assert [fetcher._next_proxy() for _ in range(4)] == [  # noqa: SLF001
        "http://a",
        "http://b",
        "http://a",
        "http://b",
    ]


def test_next_proxy_none_when_unset() -> None:
    fetcher = CurlCffiFetcher(_config())
    assert fetcher._next_proxy() is None  # noqa: SLF001
