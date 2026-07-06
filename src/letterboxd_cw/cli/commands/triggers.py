"""``triggers`` command: browse the trigger taxonomy or refresh it."""

from typing import Annotated, Any

import structlog
from typer import Argument, Context

from letterboxd_cw.cli._common import make_fetcher
from letterboxd_cw.services import triggers as ts
from letterboxd_cw.utils.console import get_console
from letterboxd_cw.utils.output import OutputFormat, render_output

console = get_console()
log = structlog.get_logger()

UPDATE_KEYWORD = "update"


def _render_text(result: ts.TaxonomyQueryResult) -> None:
    for group in result.groups:
        console.print(f"[warning]{group.slug}[/warning]:")
        for category in group.categories:
            hrefs = ", ".join(category.hrefs)
            console.print(f"    [info]{category.slug}[/info]: {hrefs}")
    if result.descriptions:
        console.print("")
        for definition in result.descriptions:
            console.print(f"[info]{definition.href}[/info]: {definition.description}")
    if result.unknown:
        console.print(f"[danger]Unknown terms ignored:[/danger] {', '.join(result.unknown)}")


def _to_json(result: ts.TaxonomyQueryResult) -> dict[str, Any]:
    return {
        "groups": {
            group.slug: {category.slug: category.hrefs for category in group.categories}
            for group in result.groups
        },
        "descriptions": {d.href: d.description for d in result.descriptions},
        "unknown": result.unknown,
    }


def _run_update(fmt: OutputFormat) -> None:
    fetcher = make_fetcher()
    try:
        defs = ts.update_triggers(fetcher)
    finally:
        fetcher.close()
    path = ts.config_triggers_path()
    render_output(
        {"updated": len(defs), "path": str(path)},
        fmt,
        text_render=lambda: console.print(f"[info]Updated {len(defs)} triggers[/info] -> {path}"),
    )


def triggers_command(
    ctx: Context,
    args: Annotated[
        list[str] | None,
        Argument(
            help="Filter by supercategory, category or trigger. "
            f"Use '{UPDATE_KEYWORD}' to refresh triggers.json from the website.",
        ),
    ] = None,
) -> None:
    """List content-warning triggers, or refresh them from DoesTheDogDie."""
    fmt: OutputFormat = ctx.obj.get("output_format", OutputFormat.text)
    args = list(args or [])

    if args and args[0] == UPDATE_KEYWORD:
        _run_update(fmt)
        return

    defs = ts.load_triggers()
    if args:
        result = ts.query_taxonomy(defs, args)
    else:
        result = ts.TaxonomyQueryResult(groups=ts.group_taxonomy(defs), descriptions=[], unknown=[])

    render_output(_to_json(result), fmt, text_render=lambda: _render_text(result))
