"""A tiny on-disk cache for fetched pages, keyed by URL hash.

Caching makes large scrapes (hundreds of film pages) cheap to re-run and
resumable after interruption.
"""

import hashlib
import time
from pathlib import Path

from letterboxd_cw.core.paths import atomic_write_text, cache_dir


def _key(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


class ResponseCache:
    """Filesystem cache mapping a URL to the text body previously fetched."""

    def __init__(
        self,
        *,
        enabled: bool = True,
        ttl: int = 0,
        directory: Path | None = None,
    ) -> None:
        self._enabled = enabled
        self._ttl = ttl
        self._dir = directory or cache_dir()

    def _path(self, url: str) -> Path:
        return self._dir / f"{_key(url)}.html"

    def get(self, url: str) -> str | None:
        """Return the cached body for *url*, or ``None`` on miss/expiry."""
        if not self._enabled:
            return None
        path = self._path(url)
        if not path.exists():
            return None
        if self._ttl > 0 and (time.time() - path.stat().st_mtime) > self._ttl:
            return None
        return path.read_text(encoding="utf-8")

    def set(self, url: str, body: str) -> None:
        """Store *body* for *url* (atomic write; safe under concurrent fetchers)."""
        if not self._enabled:
            return
        atomic_write_text(self._path(url), body)
