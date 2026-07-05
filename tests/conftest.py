import logging
from collections.abc import Callable, Generator, Mapping
from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def clean_root_logger() -> Generator[logging.Logger]:
    root = logging.getLogger()
    original_handlers, original_level = root.handlers[:], root.level
    root.handlers = []
    yield root
    for h in root.handlers:
        h.close()
    root.handlers = original_handlers
    root.setLevel(original_level)


@pytest.fixture
def fixture_text() -> Callable[[str], str]:
    """Return a loader that reads a file from tests/fixtures by name."""

    def _load(name: str) -> str:
        return (FIXTURES_DIR / name).read_text(encoding="utf-8")

    return _load


class StubFetcher:
    """A Fetcher that returns canned bodies keyed by URL substring."""

    def __init__(self, routes: Mapping[str, str]) -> None:
        self.routes = dict(routes)
        self.calls: list[str] = []

    def get(
        self,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,  # noqa: ARG002
        params: Mapping[str, str] | None = None,
    ) -> str:
        recorded = url if not params else f"{url}?{dict(params)}"
        self.calls.append(recorded)
        for needle, body in self.routes.items():
            if needle in recorded:
                return body
        msg = f"No stub route matches {recorded}"
        raise KeyError(msg)

    def close(self) -> None:
        return


@pytest.fixture
def stub_fetcher() -> type[StubFetcher]:
    """Expose the StubFetcher class for tests to instantiate with routes."""
    return StubFetcher
