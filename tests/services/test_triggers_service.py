from collections.abc import Callable

import pytest

from letterboxd_cw.scraping import doesthedogdie as ddd
from letterboxd_cw.services import triggers_service as ts


@pytest.fixture
def defs(fixture_text: Callable[[str], str]) -> list:
    return ddd.parse_triggers_taxonomy(fixture_text("ddd_triggers.html"))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Animals", "animals"),
        ("Animal Death", "animal-death"),
        ("Children & Babies", "children-and-babies"),
        ("LGBTQ+", "lgbtq"),
    ],
)
def test_slugify(text: str, expected: str) -> None:
    assert ts.slugify(text) == expected


def test_bundled_triggers_load() -> None:
    loaded = ts.load_triggers()
    assert len(loaded) > 100
    assert any(d.href == "does-a-cat-die" for d in loaded)


def test_group_taxonomy(defs: list) -> None:
    groups = ts.group_taxonomy(defs)
    animals = next(g for g in groups if g.slug == "animals")
    assert [c.slug for c in animals.categories] == [
        "animal-death",
        "animal-distress",
        "animal-phobia",
    ]
    assert "does-a-cat-die" in animals.categories[0].hrefs


def test_query_taxonomy_matches_spec_example(defs: list) -> None:
    result = ts.query_taxonomy(defs, ["animals", "neck", "does-a-cat-die"])
    slugs = {g.slug: [c.slug for c in g.categories] for g in result.groups}
    assert slugs["animals"] == ["animal-death", "animal-distress", "animal-phobia"]
    assert slugs["bodily-harm"] == ["neck"]
    assert [d.href for d in result.descriptions] == ["does-a-cat-die"]
    assert result.unknown == []


def test_query_taxonomy_unknown_terms(defs: list) -> None:
    result = ts.query_taxonomy(defs, ["not-a-real-thing"])
    assert result.unknown == ["not-a-real-thing"]
    assert result.groups == []


def test_href_to_category(defs: list) -> None:
    mapping = ts.href_to_category(defs)
    assert mapping["does-a-cat-die"] == "animal death"
