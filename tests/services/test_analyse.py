from collections.abc import Callable

from letterboxd_cw.core.models import MovieRecord
from letterboxd_cw.scraping.doesthedogdie import SearchResult
from letterboxd_cw.services import triggers as ts
from letterboxd_cw.services.analyse import analyse_record, pick_best_match


def _result(media_id: str, name: str, year: int | None, media_type: str = "Movie") -> SearchResult:
    return SearchResult(media_id, name, year, media_type, f"/media/{media_id}")


def test_pick_best_match_prefers_name_and_year() -> None:
    results = [
        _result("1", "Marty Supreme", 2024),
        _result("2", "Marty Supreme", 2025),
    ]
    assert pick_best_match(results, "Marty Supreme", 2025).media_id == "2"


def test_pick_best_match_falls_back_to_name() -> None:
    results = [_result("1", "Other", 2025), _result("2", "Marty Supreme", None)]
    assert pick_best_match(results, "Marty Supreme", 2025).media_id == "2"


def test_pick_best_match_prefers_movies() -> None:
    results = [_result("1", "X", 2025, media_type="Book"), _result("2", "X", 2025)]
    assert pick_best_match(results, "X", 2025).media_id == "2"


def test_pick_best_match_empty() -> None:
    assert pick_best_match([], "X", 2025) is None


def test_pick_best_match_normalises_punctuation() -> None:
    # DDD stores a hyphen; Letterboxd queries with an en-dash + colon.
    results = [_result("521135", "Mission: Impossible - The Final Reckoning", 2025)]
    match = pick_best_match(results, "Mission: Impossible – The Final Reckoning", 2025)  # noqa: RUF001
    assert match.media_id == "521135"


_SEARCH_HIT = (
    '<div class="itemSearchResult" data-item-id="1491962">'
    '<a class="name" href="/media/1491962">Здесь был Юра</a>'
    '<span class="type">Movie</span>'
    '<span class="releaseYear">2025</span>'
    "</div>"
)
_MEDIA_HIT = '<link rel="canonical" href="https://www.doesthedogdie.com/media/1491962"/>'


def test_analyse_record_falls_back_to_original_name(
    stub_fetcher: Callable[[dict[str, str]], object],
) -> None:
    # The English name finds nothing; the original Russian title resolves it.
    fetcher = stub_fetcher(
        {
            "'q': 'Yura Was Here'": "<html>No results found.</html>",
            "'q': 'Здесь был Юра'": _SEARCH_HIT,
            "/media/1491962": _MEDIA_HIT,
        }
    )
    record = MovieRecord(name="Yura Was Here", year=2025, original_name="Здесь был Юра")

    analysed = analyse_record(record, fetcher, {})

    assert analysed.doesthedogdie_uri == "https://www.doesthedogdie.com/media/1491962"


def test_analyse_record_enriches(
    fixture_text: Callable[[str], str],
    stub_fetcher: Callable[[dict[str, str]], object],
) -> None:
    fetcher = stub_fetcher(
        {
            "/search": fixture_text("ddd_search.html"),
            "/media/1088466": fixture_text("ddd_media.html"),
        }
    )
    category_map = ts.href_to_category(ts.load_triggers())
    record = MovieRecord(name="Marty Supreme", year=2025, letterboxd_uri="https://boxd.it/Off0")

    analysed = analyse_record(record, fetcher, category_map)

    assert analysed.doesthedogdie_uri == "https://www.doesthedogdie.com/media/1088466"
    assert len(analysed.triggers) == 199
    child = analysed.triggers["/is-a-child-abandoned-by-a-parent"]
    assert child.category == "abandonment"
    assert child.positive == 10
    assert child.negative == 17


def test_analyse_record_no_match_is_safe(
    stub_fetcher: Callable[[dict[str, str]], object],
) -> None:
    fetcher = stub_fetcher({"/search": "<html></html>"})
    analysed = analyse_record(MovieRecord(name="Nonexistent"), fetcher, {})
    assert analysed.triggers == {}
    assert analysed.doesthedogdie_uri is None


def test_analyse_record_swallows_errors(
    stub_fetcher: Callable[[dict[str, str]], object],
) -> None:
    fetcher = stub_fetcher({})  # every get raises KeyError
    analysed = analyse_record(MovieRecord(name="Boom"), fetcher, {})
    assert analysed.triggers == {}
