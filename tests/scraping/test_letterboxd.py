from collections.abc import Callable

from letterboxd_cw.scraping import letterboxd as lb

LIST_URL = "https://letterboxd.com/official/list/letterboxds-top-500-films/"


def test_parse_list_page_extracts_films(fixture_text: Callable[[str], str]) -> None:
    films = lb.parse_list_page(fixture_text("letterboxd_list.html"))
    assert len(films) == 100
    first = films[0]
    assert first.slug == "harakiri"
    assert first.name == "Harakiri"
    assert first.target_link == "/film/harakiri/"


def test_find_last_page(fixture_text: Callable[[str], str]) -> None:
    assert lb.find_last_page(fixture_text("letterboxd_list.html")) == 5


def test_parse_film_page(fixture_text: Callable[[str], str]) -> None:
    detail = lb.parse_film_page(fixture_text("letterboxd_film.html"))
    assert detail.name == "Harakiri"
    assert detail.year == 1962
    assert detail.letterboxd_uri == "https://boxd.it/1NTU"
    assert detail.original_name == "切腹"


def test_parse_film_page_without_original_name() -> None:
    detail = lb.parse_film_page('<meta property="og:title" content="Some Film (2020)">')
    assert detail.original_name is None


def test_list_page_url() -> None:
    assert lb.list_page_url(LIST_URL, 1) == LIST_URL
    assert lb.list_page_url(LIST_URL, 3) == f"{LIST_URL}page/3/"


def test_list_page_url_strips_existing_page() -> None:
    url = f"{LIST_URL}page/4/"
    assert lb.list_page_url(url, 2) == f"{LIST_URL}page/2/"


def test_list_slug_from_url() -> None:
    assert lb.list_slug_from_url(LIST_URL) == "letterboxds-top-500-films"
    assert lb.list_slug_from_url(f"{LIST_URL}page/2/") == "letterboxds-top-500-films"


def test_list_slug_from_url_watchlist_includes_owner() -> None:
    assert (
        lb.list_slug_from_url("https://letterboxd.com/katya__lopatina/watchlist/")
        == "watchlist-katya__lopatina"
    )
    assert (
        lb.list_slug_from_url("https://letterboxd.com/katya__lopatina/watchlist/page/3/")
        == "watchlist-katya__lopatina"
    )


def test_list_slug_from_url_named_user_list() -> None:
    # A named user list keeps its slug, without the owner suffix.
    assert lb.list_slug_from_url("https://letterboxd.com/dave/list/best-of-2024/") == "best-of-2024"


def test_film_url() -> None:
    assert lb.film_url("harakiri") == "https://letterboxd.com/film/harakiri/"


def test_parse_film_page_without_year() -> None:
    detail = lb.parse_film_page('<meta property="og:title" content="Some Film">')
    assert detail.name == "Some Film"
    assert detail.year is None
    assert detail.letterboxd_uri is None
