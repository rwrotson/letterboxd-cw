"""Pure filtering logic for analysed movies (no I/O)."""

from dataclasses import dataclass, field
from enum import StrEnum

from letterboxd_cw.core.models import AnalysedMovie, TriggerStat


class TriggerOutput(StrEnum):
    """What to do with each movie's ``triggers`` map in the output.

    - ``keep`` — emit every trigger unchanged.
    - ``keep_relevant`` — keep only triggers selected by ``--tags`` (or, with
      ``--tags-exclude``, all but the excluded ones). With neither option every
      trigger is relevant, so this behaves like ``keep``.
    - ``delete`` — drop all triggers, emitting an empty map.
    """

    keep = "keep"
    keep_relevant = "keep_relevant"
    delete = "delete"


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
    trigger_output: TriggerOutput = TriggerOutput.keep_relevant


@dataclass
class FilterOutcome:
    """Result of filtering: the output movies plus kept/filtered counts."""

    movies: list[AnalysedMovie] = field(default_factory=list)
    kept: int = 0
    filtered: int = 0


def _relevant_triggers(movie: AnalysedMovie, options: FilterOptions) -> dict[str, TriggerStat]:
    """Subset of a movie's triggers selected by ``--tags`` / ``--tags-exclude``.

    With neither option set every trigger is relevant, so the full map is returned.
    """
    include_set = {t.lstrip("/") for t in options.tags} if options.tags else None
    exclude_set = {t.lstrip("/") for t in options.tags_exclude} if options.tags_exclude else None
    relevant: dict[str, TriggerStat] = {}
    for key, stat in movie.triggers.items():
        href = key.lstrip("/")
        if include_set is not None and href not in include_set:
            continue
        if exclude_set is not None and href in exclude_set:
            continue
        relevant[key] = stat
    return relevant


def _considered_triggers(movie: AnalysedMovie, options: FilterOptions) -> list[TriggerStat]:
    return list(_relevant_triggers(movie, options).values())


def _output_triggers(movie: AnalysedMovie, options: FilterOptions) -> dict[str, TriggerStat]:
    """Select the ``triggers`` map to emit for *movie*, per ``options.trigger_output``."""
    if options.trigger_output is TriggerOutput.keep:
        return movie.triggers
    if options.trigger_output is TriggerOutput.delete:
        return {}
    return _relevant_triggers(movie, options)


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
        triggers = _output_triggers(movie, options)
        if keep:
            outcome.kept += 1
            outcome.movies.append(movie.model_copy(update={"excluded": None, "triggers": triggers}))
        else:
            outcome.filtered += 1
            if options.write_filtered:
                outcome.movies.append(
                    movie.model_copy(update={"excluded": True, "triggers": triggers})
                )
    return outcome
