"""Enrich movie records with DoesTheDogDie trigger statistics."""

from collections.abc import Callable

import structlog

from letterboxd_cw.core.models import AnalysedMovie, MovieRecord, TriggerStat
from letterboxd_cw.scraping import doesthedogdie as ddd
from letterboxd_cw.scraping.fetcher import Fetcher
from letterboxd_cw.utils.concurrency import map_concurrent

log = structlog.get_logger()


def pick_best_match(
    results: list[ddd.SearchResult],
    name: str,
    year: int | None,
) -> ddd.SearchResult | None:
    """Choose the search result that best matches *name* and *year*."""
    if not results:
        return None
    movies = [r for r in results if r.media_type.lower() == "movie"] or results
    target = name.strip().lower()

    exact_name = [r for r in movies if r.name.strip().lower() == target]
    if year is not None:
        for r in exact_name:
            if r.year == year:
                return r
    if exact_name:
        return exact_name[0]
    if year is not None:
        for r in movies:
            if r.year == year:
                return r
    return movies[0]


def _build_triggers(
    raw: list[ddd.RawTrigger],
    category_map: dict[str, str],
) -> dict[str, TriggerStat]:
    triggers: dict[str, TriggerStat] = {}
    for rt in raw:
        triggers[rt.href] = TriggerStat(
            href=rt.href,
            name=rt.name,
            category=category_map.get(rt.href.lstrip("/"), ""),
            motivation=rt.motivation,
            positive=rt.positive,
            negative=rt.negative,
        )
    return triggers


def analyse_record(
    record: MovieRecord,
    fetcher: Fetcher,
    category_map: dict[str, str],
) -> AnalysedMovie:
    """Resolve one movie to its DDD page and attach its triggers.

    Never raises: on any failure the movie is returned with no triggers so the
    rest of the run continues.
    """
    base = record.model_dump()
    try:
        search_html = fetcher.get(
            ddd.SEARCH_URL,
            headers=ddd.SEARCH_HEADERS,
            params=ddd.search_params(record.name),
        )
        match = pick_best_match(ddd.parse_search_results(search_html), record.name, record.year)
        if match is None:
            log.info("analyse.no_match", name=record.name, year=record.year)
            return AnalysedMovie(**base)
        media_html = fetcher.get(ddd.media_url(match.media_id))
        canonical = ddd.parse_media_canonical(media_html) or match.uri
        triggers = _build_triggers(ddd.parse_media_triggers(media_html), category_map)
        return AnalysedMovie(**base, doesthedogdie_uri=canonical, triggers=triggers)
    except Exception as exc:  # noqa: BLE001 - keep analysing the rest of the list
        log.warning("analyse.failed", name=record.name, error=str(exc))
        return AnalysedMovie(**base)


def analyse_movies(
    records: list[MovieRecord],
    fetcher: Fetcher,
    category_map: dict[str, str],
    *,
    concurrency: int = 8,
    on_progress: Callable[[], None] | None = None,
) -> list[AnalysedMovie]:
    """Analyse every record concurrently, preserving order."""
    return map_concurrent(
        lambda record: analyse_record(record, fetcher, category_map),
        records,
        concurrency=concurrency,
        on_result=on_progress,
    )
