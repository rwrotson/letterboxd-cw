from collections.abc import Callable

from letterboxd_cw.services.scrape_service import gather_film_stubs, scrape_list

LIST_URL = "https://letterboxd.com/official/list/letterboxds-top-500-films/"


def _routes(fixture_text: Callable[[str], str]) -> dict[str, str]:
    return {
        "letterboxds-top-500-films": fixture_text("letterboxd_list.html"),
        "/film/": fixture_text("letterboxd_film.html"),
    }


def test_gather_film_stubs_walks_pages(
    fixture_text: Callable[[str], str],
    stub_fetcher: Callable[[dict[str, str]], object],
) -> None:
    stubs = gather_film_stubs(LIST_URL, stub_fetcher(_routes(fixture_text)))
    # 5 pages x 100 films (each page returns the same fixture in this stub)
    assert len(stubs) == 500


def test_scrape_list_resolves_details(
    fixture_text: Callable[[str], str],
    stub_fetcher: Callable[[dict[str, str]], object],
) -> None:
    records = scrape_list(LIST_URL, stub_fetcher(_routes(fixture_text)), concurrency=2, limit=3)
    assert len(records) == 3
    assert records[0].name == "Harakiri"
    assert records[0].year == 1962
    assert records[0].letterboxd_uri == "https://boxd.it/1NTU"
    assert all(r.date for r in records)  # today's date populated
