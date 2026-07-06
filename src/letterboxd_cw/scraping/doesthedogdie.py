"""Parsers and helpers for scraping DoesTheDogDie search, media and triggers."""

import re
from typing import NamedTuple

from selectolax.parser import HTMLParser, Node

from letterboxd_cw.core.models import TriggerDef

BASE_URL = "https://www.doesthedogdie.com"
SEARCH_URL = f"{BASE_URL}/search"
TRIGGERS_URL = f"{BASE_URL}/triggers"

# The anonymous website search is a jQuery XHR; this header makes the server
# return the results fragment instead of the SPA shell.
SEARCH_HEADERS = {"X-Requested-With": "XMLHttpRequest", "Referer": f"{BASE_URL}/"}

_YEAR_RE = re.compile(r"(\d{4})")
_DIGITS_RE = re.compile(r"\d+")
# Apostrophes are deleted (``Who's`` -> ``Whos``) rather than spaced, because
# DDD indexes contractions without them; every other punctuation mark becomes a
# space (``Mission: Impossible`` -> ``Mission Impossible``).
# straight ', left/right single quotes, modifier-letter apostrophe
_APOSTROPHE_RE = re.compile("['\u2018\u2019\u02bc]")
_PUNCT_RE = re.compile(r"[^\w\s]", re.UNICODE)
_WS_RE = re.compile(r"\s+")


def media_url(media_id: str | int) -> str:
    """Build the media-page URL for a DoesTheDogDie item id."""
    return f"{BASE_URL}/media/{media_id}"


def normalize_title(text: str) -> str:
    r"""Normalise a title for DDD search/matching.

    DDD's search rejects punctuation-heavy queries (``:``, en-dashes) and returns
    "No results found." for titles it would otherwise match. Apostrophes are
    deleted (``Don't`` -> ``Dont``) to match DDD's indexing, and every other
    punctuation mark becomes a space, while letters/digits in any script are kept
    (Unicode ``\\w`` keeps Cyrillic, accented Latin, etc.). Falls back to the
    stripped original when normalisation would leave nothing.
    """
    without_apostrophes = _APOSTROPHE_RE.sub("", text)
    stripped = _PUNCT_RE.sub(" ", without_apostrophes)
    result = _WS_RE.sub(" ", stripped).strip()
    return result or text.strip()


def search_params(query: str) -> dict[str, str]:
    """Query params for the anonymous search endpoint."""
    return {"q": normalize_title(query)}


class SearchResult(NamedTuple):
    """One row from a DoesTheDogDie search."""

    media_id: str
    name: str
    year: int | None
    media_type: str
    uri: str


class RawTrigger(NamedTuple):
    """A trigger row parsed from a media page (category filled in later)."""

    href: str
    name: str
    positive: int
    negative: int
    motivation: str | None


def _to_int(text: str | None) -> int:
    if not text:
        return 0
    match = _DIGITS_RE.search(text)
    return int(match.group()) if match else 0


def parse_search_results(html: str) -> list[SearchResult]:
    """Parse the search-results fragment into structured rows."""
    tree = HTMLParser(html)
    results: list[SearchResult] = []
    for node in tree.css("div.itemSearchResult"):
        media_id = node.attributes.get("data-item-id") or ""
        anchor = node.css_first("a.name")
        if not media_id or anchor is None:
            continue
        name = anchor.text(strip=True)
        uri = anchor.attributes.get("href") or media_url(media_id)
        if uri.startswith("/"):
            uri = BASE_URL + uri
        type_node = node.css_first("span.type")
        media_type = type_node.text(strip=True) if type_node else ""
        year_node = node.css_first("span.releaseYear")
        year_match = _YEAR_RE.search(year_node.text()) if year_node else None
        year = int(year_match.group()) if year_match else None
        results.append(
            SearchResult(
                media_id=media_id,
                name=name,
                year=year,
                media_type=media_type,
                uri=uri,
            )
        )
    return results


def parse_media_canonical(html: str) -> str | None:
    """Return the canonical ``/media/{id}`` URL declared on the page."""
    tree = HTMLParser(html)
    canonical = tree.css_first('link[rel="canonical"]')
    return canonical.attributes.get("href") if canonical else None


def _comment_text(comment_node: Node | None) -> str | None:
    """Extract a comment body, dropping the trailing author/tools block.

    On a media page the comment's ``div.commentText`` nests the poster's username
    inside a ``div.tools > span.author`` sibling of the body text; taking the raw
    text would concatenate it (e.g. ``...unharmed.bristlemouth``). Removing the
    tools subtree first keeps only the comment itself.
    """
    if comment_node is None:
        return None
    tools = comment_node.css_first("div.tools")
    if tools is not None:
        tools.decompose()
    return comment_node.text(strip=True) or None


def parse_media_triggers(html: str) -> list[RawTrigger]:
    """Parse every trigger row (vote counts + top comment) from a media page."""
    tree = HTMLParser(html)
    triggers: list[RawTrigger] = []
    seen: set[str] = set()
    for container in tree.css("div.topicRowContainer"):
        anchor = container.css_first("div.name a")
        if anchor is None:
            continue
        href = anchor.attributes.get("href") or ""
        if not href or href in seen:
            continue
        seen.add(href)
        name = anchor.text(strip=True)

        yes_node = container.css_first("div.yes div.count")
        no_node = container.css_first("div.no div.count")
        positive = _to_int(yes_node.text()) if yes_node else 0
        negative = _to_int(no_node.text()) if no_node else 0

        # The top community comment is the "motivation". Explicitly avoid the
        # blurred scene-alert preview text (.verifiedDescriptionComment).
        comment_node = container.css_first("div.commentsContainer div.comment div.commentText")
        motivation = _comment_text(comment_node)

        triggers.append(
            RawTrigger(
                href=href,
                name=name,
                positive=positive,
                negative=negative,
                motivation=motivation or None,
            )
        )
    return triggers


def parse_triggers_taxonomy(html: str) -> list[TriggerDef]:
    """Parse the full supercategory > category > trigger taxonomy."""
    tree = HTMLParser(html)
    defs: list[TriggerDef] = []
    for group in tree.css("div.tr-superCategoryGroup"):
        super_node = group.css_first(".tr-superCategoryName")
        supercategory = super_node.text(strip=True).lower() if super_node else ""
        for cat_group in group.css("div.tr-categoryGroup"):
            cat_node = cat_group.css_first("h3")
            category = cat_node.text(strip=True).lower() if cat_node else ""
            for result in cat_group.css("div.topicSearchResult"):
                link = result.css_first("a.tr-browseLink")
                href = (link.attributes.get("href") or "").lstrip("/") if link else ""
                if not href:
                    continue
                name_node = result.css_first("span.name")
                desc_node = result.css_first("div.description")
                defs.append(
                    TriggerDef(
                        href=href,
                        name=name_node.text(strip=True) if name_node else "",
                        category=category,
                        supercategory=supercategory,
                        description=desc_node.text(strip=True) if desc_node else "",
                        keywords=result.attributes.get("data-haystack") or "",
                    )
                )
    return defs
