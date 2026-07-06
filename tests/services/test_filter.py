import pytest

from letterboxd_cw.core.models import AnalysedMovie, TriggerStat
from letterboxd_cw.services.filter import (
    FilterOptions,
    TriggerOutput,
    filter_movies,
    is_valid_trigger,
    movie_matches,
)


def _movie(name: str, **triggers: tuple[int, int]) -> AnalysedMovie:
    return AnalysedMovie(
        name=name,
        triggers={
            f"/{href}": TriggerStat(href=f"/{href}", name=href, positive=pos, negative=neg)
            for href, (pos, neg) in triggers.items()
        },
    )


def test_is_valid_trigger_min_valuations() -> None:
    stat = TriggerStat(href="/x", name="x", positive=4, negative=3)  # 7 votes < 10
    assert not is_valid_trigger(stat, FilterOptions(min_valuations=10))


def test_is_valid_trigger_percent() -> None:
    stat = TriggerStat(href="/x", name="x", positive=6, negative=6)  # 50%
    assert not is_valid_trigger(stat, FilterOptions(min_positive_percent=51))
    assert is_valid_trigger(stat, FilterOptions(min_positive_percent=50))


def test_is_valid_trigger_min_positive() -> None:
    stat = TriggerStat(href="/x", name="x", positive=8, negative=2)  # 80%, 10 votes
    assert is_valid_trigger(stat, FilterOptions(min_positive=8))
    assert not is_valid_trigger(stat, FilterOptions(min_positive=9))


def test_movie_matches_considers_only_selected_tags() -> None:
    movie = _movie("M", dog=(30, 5), cat=(1, 1))
    assert movie_matches(movie, FilterOptions())
    assert movie_matches(movie, FilterOptions(tags=["dog"]))
    assert not movie_matches(movie, FilterOptions(tags=["cat"]))


def test_movie_matches_tags_exclude() -> None:
    movie = _movie("M", dog=(30, 5))
    assert not movie_matches(movie, FilterOptions(tags_exclude=["dog"]))


def test_filter_include_keeps_matches() -> None:
    movies = [_movie("A", dog=(30, 5)), _movie("B", cat=(1, 1))]
    outcome = filter_movies(movies, FilterOptions())
    assert outcome.kept == 1
    assert outcome.filtered == 1
    assert [m.name for m in outcome.movies] == ["A"]


def test_filter_exclude_inverts() -> None:
    movies = [_movie("A", dog=(30, 5)), _movie("B", cat=(1, 1))]
    outcome = filter_movies(movies, FilterOptions(include=False))
    assert [m.name for m in outcome.movies] == ["B"]


def test_filter_soft_keeps_filtered_marked() -> None:
    movies = [_movie("A", dog=(30, 5)), _movie("B", cat=(1, 1))]
    outcome = filter_movies(movies, FilterOptions(write_filtered=True))
    names_flags = [(m.name, m.excluded) for m in outcome.movies]
    assert names_flags == [("A", None), ("B", True)]


def test_trigger_output_default_is_keep_relevant() -> None:
    assert FilterOptions().trigger_output is TriggerOutput.keep_relevant


def test_filter_triggers_keep_retains_all() -> None:
    movies = [_movie("A", dog=(30, 5), cat=(30, 5))]
    outcome = filter_movies(movies, FilterOptions(tags=["dog"], trigger_output=TriggerOutput.keep))
    assert set(outcome.movies[0].triggers) == {"/dog", "/cat"}


def test_filter_triggers_keep_relevant_uses_tags() -> None:
    movies = [_movie("A", dog=(30, 5), cat=(30, 5))]
    outcome = filter_movies(
        movies, FilterOptions(tags=["dog"], trigger_output=TriggerOutput.keep_relevant)
    )
    assert set(outcome.movies[0].triggers) == {"/dog"}


def test_filter_triggers_keep_relevant_uses_tags_exclude() -> None:
    movies = [_movie("A", dog=(30, 5), cat=(30, 5))]
    outcome = filter_movies(
        movies,
        FilterOptions(tags_exclude=["dog"], trigger_output=TriggerOutput.keep_relevant),
    )
    assert set(outcome.movies[0].triggers) == {"/cat"}


def test_filter_triggers_keep_relevant_without_tags_keeps_all() -> None:
    movies = [_movie("A", dog=(30, 5), cat=(30, 5))]
    outcome = filter_movies(movies, FilterOptions(trigger_output=TriggerOutput.keep_relevant))
    assert set(outcome.movies[0].triggers) == {"/dog", "/cat"}


def test_filter_triggers_delete_empties_map() -> None:
    movies = [_movie("A", dog=(30, 5), cat=(30, 5))]
    outcome = filter_movies(movies, FilterOptions(trigger_output=TriggerOutput.delete))
    assert outcome.movies[0].triggers == {}


def test_filter_triggers_trim_applies_to_filtered_out() -> None:
    # Excluded movies emitted via write_filtered are trimmed the same way.
    movies = [_movie("A", dog=(1, 1), cat=(30, 5))]
    outcome = filter_movies(
        movies,
        FilterOptions(
            tags=["dog"], write_filtered=True, trigger_output=TriggerOutput.keep_relevant
        ),
    )
    assert outcome.filtered == 1
    excluded = outcome.movies[0]
    assert excluded.excluded is True
    assert set(excluded.triggers) == {"/dog"}


@pytest.mark.parametrize("include", [True, False])
def test_filter_preserves_order(include: bool) -> None:
    movies = [_movie(str(i), dog=(30, 5)) for i in range(5)]
    outcome = filter_movies(movies, FilterOptions(include=include))
    if include:
        assert [m.name for m in outcome.movies] == ["0", "1", "2", "3", "4"]
    else:
        assert outcome.movies == []
