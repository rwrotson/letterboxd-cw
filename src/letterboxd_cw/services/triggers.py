"""Load, group, query and update the DoesTheDogDie trigger taxonomy."""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from letterboxd_cw.core.models import TriggerDef
from letterboxd_cw.core.paths import atomic_write_text, config_triggers_path, resolve_triggers_path
from letterboxd_cw.scraping import doesthedogdie as ddd
from letterboxd_cw.scraping.fetcher import Fetcher

_SLUG_STRIP_RE = re.compile(r"[^a-z0-9\s-]")
_SLUG_SPACE_RE = re.compile(r"[\s_]+")


def slugify(text: str) -> str:
    """Turn a display name into a lowercase hyphenated slug (``Children & Babies`` → ``children-and-babies``)."""  # noqa: E501
    text = text.lower().replace("&", " and ")
    text = _SLUG_STRIP_RE.sub("", text)
    return _SLUG_SPACE_RE.sub("-", text.strip()).strip("-")


@dataclass
class CategoryView:
    """A category slug plus the trigger hrefs it contains."""

    slug: str
    display: str
    hrefs: list[str] = field(default_factory=list)


@dataclass
class SuperCategoryView:
    """A supercategory slug plus its categories."""

    slug: str
    display: str
    categories: list[CategoryView] = field(default_factory=list)


@dataclass
class TaxonomyQueryResult:
    """The outcome of selecting parts of the taxonomy by argument tokens."""

    groups: list[SuperCategoryView]
    descriptions: list[TriggerDef]
    unknown: list[str]


def load_triggers(path: Path | None = None) -> list[TriggerDef]:
    """Load trigger definitions from ``config/triggers.json``."""
    source = path or resolve_triggers_path()
    if not source.exists():
        # The bundled taxonomy ships with the package, so this only triggers if a
        # caller passes an explicit missing *path*.
        msg = f"Triggers file not found at {source}."
        raise FileNotFoundError(msg)
    payload = json.loads(source.read_text(encoding="utf-8"))
    return [TriggerDef.model_validate(item) for item in payload]


def href_to_category(defs: list[TriggerDef]) -> dict[str, str]:
    """Map each trigger href (no leading slash) to its category display name."""
    return {d.href.lstrip("/"): d.category for d in defs}


def index_by_href(defs: list[TriggerDef]) -> dict[str, TriggerDef]:
    """Map each trigger href (no leading slash) to its definition."""
    return {d.href.lstrip("/"): d for d in defs}


def group_taxonomy(defs: list[TriggerDef]) -> list[SuperCategoryView]:
    """Group definitions into ordered supercategory → category → hrefs."""
    supers: dict[str, SuperCategoryView] = {}
    cats: dict[tuple[str, str], CategoryView] = {}
    for d in defs:
        super_slug = slugify(d.supercategory) or "uncategorised"
        cat_slug = slugify(d.category) or "uncategorised"
        sview = supers.get(super_slug)
        if sview is None:
            sview = SuperCategoryView(slug=super_slug, display=d.supercategory)
            supers[super_slug] = sview
        key = (super_slug, cat_slug)
        cview = cats.get(key)
        if cview is None:
            cview = CategoryView(slug=cat_slug, display=d.category)
            cats[key] = cview
            sview.categories.append(cview)
        cview.hrefs.append(d.href.lstrip("/"))
    return list(supers.values())


def query_taxonomy(defs: list[TriggerDef], args: list[str]) -> TaxonomyQueryResult:
    """Select supercategories/categories/triggers matching *args*.

    A token may name a supercategory slug (shows all its categories), a category
    slug (shows just that category), or a trigger href (adds its description).
    """
    groups = group_taxonomy(defs)
    by_href = index_by_href(defs)
    super_slugs = {g.slug for g in groups}
    cat_slugs = {c.slug for g in groups for c in g.categories}

    tokens = [a.lstrip("/") for a in args]
    wanted_supers = {t for t in tokens if t in super_slugs}
    wanted_cats = {t for t in tokens if t in cat_slugs}
    wanted_triggers = [t for t in tokens if t in by_href]
    unknown = [
        a
        for a, t in zip(args, tokens, strict=True)
        if t not in super_slugs and t not in cat_slugs and t not in by_href
    ]

    selected: list[SuperCategoryView] = []
    for group in groups:
        if group.slug in wanted_supers:
            selected.append(group)
        elif any(c.slug in wanted_cats for c in group.categories):
            selected.append(
                SuperCategoryView(
                    slug=group.slug,
                    display=group.display,
                    categories=[c for c in group.categories if c.slug in wanted_cats],
                )
            )

    descriptions = [by_href[t] for t in dict.fromkeys(wanted_triggers)]
    return TaxonomyQueryResult(groups=selected, descriptions=descriptions, unknown=unknown)


def update_triggers(fetcher: Fetcher, path: Path | None = None) -> list[TriggerDef]:
    """Scrape the live triggers page and persist it to the config file."""
    html = fetcher.get(ddd.TRIGGERS_URL)
    defs = ddd.parse_triggers_taxonomy(html)
    target = path or config_triggers_path()
    payload = [d.model_dump() for d in defs]
    atomic_write_text(target, json.dumps(payload, indent=2, ensure_ascii=False))
    return defs
