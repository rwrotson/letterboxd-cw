"""Parsers and helpers for scraping Letterboxd lists and film pages."""

import re
from typing import NamedTuple
from urllib.parse import urlparse

from selectolax.parser import HTMLParser

BASE_URL = "https://letterboxd.com"

_PAGE_RE = re.compile(r"/page/(\d+)/")
_OG_TITLE_RE = re.compile(r"^(?P<name>.*?)\s*\((?P<year>\d{4})\)\s*$")
_BOXD_RE = re.compile(r"boxd\.it/[A-Za-z0-9]+")


class FilmStub(NamedTuple):
    """A film as it appears on a list page (before enrichment)."""

    slug: str
    name: str
    target_link: str


class FilmDetail(NamedTuple):
    """Details resolved from an individual film page."""

    name: str | None
    year: int | None
    letterboxd_uri: str | None
    original_name: str | None = None


def normalise_list_url(url: str) -> str:
    """Strip a trailing ``/page/N/`` and ensure a trailing slash."""
    url = _PAGE_RE.sub("/", url)
    return url if url.endswith("/") else url + "/"


def list_page_url(list_url: str, page: int) -> str:
    """Build the URL for page *page* of a list."""
    base = normalise_list_url(list_url)
    if page <= 1:
        return base
    return f"{base}page/{page}/"


def film_url(slug: str) -> str:
    """Build the canonical film-page URL for a slug."""
    return f"{BASE_URL}/film/{slug}/"


# Personal collections (e.g. /<user>/watchlist/) share a generic last segment,
# so the owner is appended to make the output name meaningful and unique.
_GENERIC_COLLECTIONS = frozenset({"watchlist", "films", "likes", "diary"})
_MIN_OWNED_SEGMENTS = 2  # <owner>/<collection>


def list_slug_from_url(url: str) -> str:
    """Derive an output-file base name from a list URL.

    Named lists use their slug (``.../list/letterboxds-top-500-films/`` →
    ``letterboxds-top-500-films``). Personal collections keyed by a generic last
    segment include the owner (``/katya__lopatina/watchlist/`` →
    ``watchlist-katya__lopatina``).
    """
    path = urlparse(normalise_list_url(url)).path.strip("/")
    segments = [s for s in path.split("/") if s and s != "page"]
    if not segments:
        return "letterboxd-list"
    last = segments[-1]
    if last in _GENERIC_COLLECTIONS and len(segments) >= _MIN_OWNED_SEGMENTS:
        owner = segments[0]
        return f"{last}-{owner}"
    return last


def parse_list_page(html: str) -> list[FilmStub]:
    """Extract every film stub (slug + title) from a list page."""
    tree = HTMLParser(html)
    films: list[FilmStub] = []
    seen: set[str] = set()
    for node in tree.css("[data-target-link]"):
        target = node.attributes.get("data-target-link") or ""
        if not target.startswith("/film/") or target in seen:
            continue
        seen.add(target)
        slug = target.strip("/").split("/")[-1]
        img = node.css_first("img")
        name = (img.attributes.get("alt") or "").strip() if img else ""
        films.append(FilmStub(slug=slug, name=name, target_link=target))
    return films


def find_last_page(html: str) -> int:
    """Return the highest page number referenced by the list pagination."""
    pages = [int(n) for n in _PAGE_RE.findall(html)]
    return max(pages) if pages else 1


def parse_film_page(html: str) -> FilmDetail:
    """Extract the canonical name, release year and boxd.it URI from a film page."""
    tree = HTMLParser(html)
    name: str | None = None
    year: int | None = None

    og = tree.css_first('meta[property="og:title"]')
    if og is not None:
        content = (og.attributes.get("content") or "").strip()
        match = _OG_TITLE_RE.match(content)
        if match:
            name = match.group("name").strip()
            year = int(match.group("year"))
        elif content:
            name = content

    # Foreign-language films expose their original title here; it is absent for
    # English-language films. DDD often indexes such films only under the
    # original title, so this becomes a search fallback in ``analyse``.
    original_name: str | None = None
    orig_node = tree.css_first("h2.originalname")
    if orig_node is not None:
        original = orig_node.text(strip=True)
        if original and original != name:
            original_name = original

    boxd_match = _BOXD_RE.search(html)
    uri = f"https://{boxd_match.group(0)}" if boxd_match else None
    return FilmDetail(name=name, year=year, letterboxd_uri=uri, original_name=original_name)
