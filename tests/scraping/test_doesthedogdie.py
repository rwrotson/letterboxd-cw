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


def test_parse_media_triggers_excludes_comment_author() -> None:
    # The commenter's username is nested in a div.tools/span.author block inside
    # commentText; it must not be concatenated onto the motivation.
    html = (
        '<div class="topicRowContainer">'
        '<div class="name"><a href="/are-there-snakes">Are there snakes?</a></div>'
        '<div class="yes"><div class="count">9</div></div>'
        '<div class="no"><div class="count">0</div></div>'
        '<div class="commentsContainer"><div class="comment"><div class="commentText">'
        "<span>The snake is unharmed.</span>"
        '<div class="tools"><span class="author"><span>bristlemouth</span></span></div>'
        "</div></div></div>"
        "</div>"
    )
    triggers = ddd.parse_media_triggers(html)
    assert len(triggers) == 1
    assert triggers[0].motivation == "The snake is unharmed."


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


def test_normalize_title_strips_punctuation() -> None:
    # Colons and en-dashes make DDD's search return "No results found."
    assert (
        ddd.normalize_title("Mission: Impossible – The Final Reckoning")  # noqa: RUF001
        == "Mission Impossible The Final Reckoning"
    )


def test_normalize_title_deletes_apostrophes() -> None:
    # DDD indexes contractions without apostrophes: "Don't" -> "Dont".
    assert ddd.normalize_title("Don't Look Now") == "Dont Look Now"
    assert ddd.normalize_title("Who's Afraid of Virginia Woolf?") == "Whos Afraid of Virginia Woolf"
    assert ddd.normalize_title("Don’t Look Now") == "Dont Look Now"  # noqa: RUF001


def test_normalize_title_collapses_whitespace() -> None:
    assert ddd.normalize_title("  A   B  ") == "A B"


def test_normalize_title_preserves_non_latin() -> None:
    assert ddd.normalize_title("Здесь был Юра") == "Здесь был Юра"


def test_normalize_title_falls_back_when_only_punctuation() -> None:
    assert ddd.normalize_title("!!!") == "!!!"


def test_search_params_normalises() -> None:
    assert ddd.search_params("Mission: Impossible – The Final Reckoning") == {  # noqa: RUF001
        "q": "Mission Impossible The Final Reckoning"
    }
