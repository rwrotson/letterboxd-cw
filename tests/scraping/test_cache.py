import time
from pathlib import Path

from letterboxd_cw.scraping.cache import ResponseCache


def test_cache_set_get(tmp_path: Path) -> None:
    cache = ResponseCache(enabled=True, directory=tmp_path)

    assert cache.get("https://x/y") is None

    cache.set("https://x/y", "body")

    assert cache.get("https://x/y") == "body"


def test_cache_disabled(tmp_path: Path) -> None:
    cache = ResponseCache(enabled=False, directory=tmp_path)
    cache.set("u", "b")

    assert cache.get("u") is None


def test_cache_ttl_expiry(tmp_path: Path) -> None:
    cache = ResponseCache(enabled=True, ttl=1, directory=tmp_path)
    cache.set("u", "b")

    assert cache.get("u") == "b"

    past = time.time() - 5
    for file in tmp_path.iterdir():
        import os

        os.utime(file, (past, past))

    assert cache.get("u") is None
