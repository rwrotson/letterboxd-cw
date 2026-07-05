"""Pure filtering logic for analysed movies (no I/O)."""

from dataclasses import dataclass, field

from letterboxd_cw.core.models import AnalysedMovie, TriggerStat


@dataclass
class FilterOptions:
    """Criteria controlling which movies survive filtering.

    ``include`` chooses the direction: when ``True`` movies that *match* the
    criteria are kept; when ``False`` movies that do *not* match are kept.
    Non-kept movies are dropped unless ``write_filtered`` is set, in which case
    they are emitted with ``excluded=True``.
    """

    tags: list[str] | None = None
    tags_exclude: list[str] | None = None
    include: bool = True
    min_valuations: int = 10
    min_positive: int | None = None
    min_positive_percent: int = 51
    write_filtered: bool = False
    max_entries: int | None = None


@dataclass
class FilterOutcome:
    """Result of filtering: the output movies plus kept/filtered counts."""

    movies: list[AnalysedMovie] = field(default_factory=list)
    kept: int = 0
    filtered: int = 0


def _considered_triggers(movie: AnalysedMovie, options: FilterOptions) -> list[TriggerStat]:
    include_set = {t.lstrip("/") for t in options.tags} if options.tags else None
    exclude_set = {t.lstrip("/") for t in options.tags_exclude} if options.tags_exclude else None
    considered: list[TriggerStat] = []
    for key, stat in movie.triggers.items():
        href = key.lstrip("/")
        if include_set is not None and href not in include_set:
            continue
        if exclude_set is not None and href in exclude_set:
            continue
        considered.append(stat)
    return considered


def is_valid_trigger(stat: TriggerStat, options: FilterOptions) -> bool:
    """Whether a trigger has enough support to count for filtering."""
    if stat.valuations < options.min_valuations:
        return False
    if options.min_positive is not None and stat.positive < options.min_positive:
        return False
    return stat.positive_percent >= options.min_positive_percent


def movie_matches(movie: AnalysedMovie, options: FilterOptions) -> bool:
    """Whether *movie* has at least one valid considered trigger."""
    return any(is_valid_trigger(stat, options) for stat in _considered_triggers(movie, options))


def filter_movies(movies: list[AnalysedMovie], options: FilterOptions) -> FilterOutcome:
    """Split movies into kept/filtered and build the ordered output list."""
    outcome = FilterOutcome()
    for movie in movies:
        matches = movie_matches(movie, options)
        keep = matches if options.include else not matches
        if keep:
            outcome.kept += 1
            outcome.movies.append(movie.model_copy(update={"excluded": None}))
        else:
            outcome.filtered += 1
            if options.write_filtered:
                outcome.movies.append(movie.model_copy(update={"excluded": True}))
    return outcome
