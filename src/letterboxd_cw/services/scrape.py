"""Orchestrate scraping a Letterboxd list into movie records."""

from collections.abc import Callable
from datetime import UTC, datetime

import structlog

from letterboxd_cw.core.models import MovieRecord
from letterboxd_cw.scraping import letterboxd as lb
from letterboxd_cw.scraping.fetcher import Fetcher
from letterboxd_cw.utils.concurrency import map_concurrent

log = structlog.get_logger()


def gather_film_stubs(list_url: str, fetcher: Fetcher) -> list[lb.FilmStub]:
    """Collect every film stub across all pages of a list."""
    first_html = fetcher.get(lb.list_page_url(list_url, 1))
    last_page = lb.find_last_page(first_html)
    stubs = lb.parse_list_page(first_html)
    for page in range(2, last_page + 1):
        stubs.extend(lb.parse_list_page(fetcher.get(lb.list_page_url(list_url, page))))
    log.debug("scrape.stubs", list_url=list_url, pages=last_page, films=len(stubs))
    return stubs


def _today() -> str:
    return datetime.now(tz=UTC).date().isoformat()


def resolve_film(stub: lb.FilmStub, fetcher: Fetcher, date: str) -> MovieRecord:
    """Resolve a stub into a full record by fetching its film page."""
    try:
        detail = lb.parse_film_page(fetcher.get(lb.film_url(stub.slug)))
    except Exception as exc:  # noqa: BLE001 - keep scraping the rest of the list
        log.warning("scrape.film_failed", slug=stub.slug, error=str(exc))
        detail = lb.FilmDetail(name=None, year=None, letterboxd_uri=None)
    return MovieRecord(
        date=date,
        name=detail.name or stub.name,
        year=detail.year,
        letterboxd_uri=detail.letterboxd_uri or lb.film_url(stub.slug),
        original_name=detail.original_name,
    )


def scrape_list(
    list_url: str,
    fetcher: Fetcher,
    *,
    concurrency: int = 8,
    limit: int | None = None,
    on_start: Callable[[int], None] | None = None,
    on_progress: Callable[[], None] | None = None,
) -> list[MovieRecord]:
    """Scrape *list_url* into ``MovieRecord`` objects (date = today)."""
    stubs = gather_film_stubs(list_url, fetcher)
    if limit is not None:
        stubs = stubs[:limit]
    if on_start is not None:
        on_start(len(stubs))
    date = _today()
    return map_concurrent(
        lambda stub: resolve_film(stub, fetcher, date),
        stubs,
        concurrency=concurrency,
        on_result=on_progress,
    )
