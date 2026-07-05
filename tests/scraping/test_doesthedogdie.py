from collections.abc import Callable

from letterboxd_cw.scraping import doesthedogdie as ddd


def test_parse_search_results(fixture_text: Callable[[str], str]) -> None:
    results = ddd.parse_search_results(fixture_text("ddd_search.html"))
    assert results[0].media_id == "1088466"
    assert results[0].name == "Marty Supreme"
    assert results[0].year == 2025
    assert results[0].media_type == "Movie"
    assert results[0].uri == "https://www.doesthedogdie.com/media/1088466"


def test_parse_media_triggers(fixture_text: Callable[[str], str]) -> None:
    triggers = ddd.parse_media_triggers(fixture_text("ddd_media.html"))
    assert len(triggers) == 199
    by_href = {t.href: t for t in triggers}
    child = by_href["/is-a-child-abandoned-by-a-parent"]
    assert child.name == "Is a child abandoned by a parent?"
    assert child.positive == 10
    assert child.negative == 17
    assert child.motivation is not None and "dad left them" in child.motivation


def test_parse_media_canonical(fixture_text: Callable[[str], str]) -> None:
    canonical = ddd.parse_media_canonical(fixture_text("ddd_media.html"))
    assert canonical == "https://www.doesthedogdie.com/media/1088466"


def test_parse_triggers_taxonomy(fixture_text: Callable[[str], str]) -> None:
    defs = ddd.parse_triggers_taxonomy(fixture_text("ddd_triggers.html"))
    by_href = {d.href: d for d in defs}
    cat = by_href["does-a-cat-die"]
    assert cat.name == "a cat dies"
    assert cat.category == "animal death"
    assert cat.supercategory == "animals"
    assert "feline companion" in cat.description
    assert "cat death" in cat.keywords


def test_media_url() -> None:
    assert ddd.media_url(1088466) == "https://www.doesthedogdie.com/media/1088466"


def test_search_params() -> None:
    assert ddd.search_params("Marty Supreme") == {"q": "Marty Supreme"}
