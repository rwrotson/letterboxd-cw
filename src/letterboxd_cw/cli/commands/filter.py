"""``filter`` command: select movies by trigger criteria."""

import re
from pathlib import Path
from typing import Annotated

import structlog
import typer
from typer import Argument, Context, Option

from letterboxd_cw.cli._common import is_url, make_fetcher, progress_console
from letterboxd_cw.core.models import AnalysedMovie
from letterboxd_cw.core.paths import output_dir
from letterboxd_cw.core.settings import get_fetcher_config
from letterboxd_cw.io.readers import read_analysed_movies
from letterboxd_cw.io.writers import base_output_name, epoch, write_analysed_split
from letterboxd_cw.scraping.letterboxd import list_slug_from_url
from letterboxd_cw.services import triggers as ts
from letterboxd_cw.services.analyse import scrape_and_analyse
from letterboxd_cw.services.filter import FilterOptions, TriggerOutput, filter_movies
from letterboxd_cw.utils.console import get_console
from letterboxd_cw.utils.output import OutputFormat, render_output

console = get_console()
log = structlog.get_logger()

_SPLIT_RE = re.compile(r"[,\s]+")


def _flatten_tags(values: list[str] | None) -> list[str] | None:
    if not values:
        return None
    tags = [t.lstrip("/") for value in values for t in _SPLIT_RE.split(value) if t]
    return tags or None


def _reject_stray_args(ctx: Context) -> None:
    """Turn Click's opaque "unexpected extra arguments" into a targeted hint.

    A CLI option consumes only one value, so ``--tags a b c`` leaves ``b c`` as
    stray positionals. Point the user at the comma-separated form instead.
    """
    if not ctx.args:
        return
    stray = " ".join(ctx.args)
    msg = (
        f"Unexpected extra arguments: {stray}\n"
        "To pass multiple triggers, comma-separate them without spaces "
        "(e.g. --tags a,b,c) or repeat the flag (--tags a --tags b)."
    )
    raise typer.BadParameter(msg, ctx=ctx)


def _load_movies(path_or_url: str) -> tuple[list[AnalysedMovie], str]:
    """Load analysed movies from a file, or scrape+analyse a list URL."""
    if not is_url(path_or_url):
        path = Path(path_or_url)
        return read_analysed_movies(path), path.stem

    concurrency = get_fetcher_config().concurrency
    category_map = ts.href_to_category(ts.load_triggers())
    fetcher = make_fetcher()
    try:
        with progress_console().status("Analysing movies..."):
            analysed = scrape_and_analyse(
                path_or_url, fetcher, category_map, concurrency=concurrency
            )
    finally:
        fetcher.close()
    return analysed, list_slug_from_url(path_or_url)


def filter_command(
    ctx: Context,
    path_or_url: Annotated[str, Argument(help="Analysed JSON path, or a Letterboxd list URL.")],
    tags: Annotated[
        list[str] | None,
        Option(
            "--tags",
            help="Only consider these triggers. Comma-separate multiple "
            "(--tags a,b,c) or repeat the flag; spaces need quoting.",
        ),
    ] = None,
    tags_exclude: Annotated[
        list[str] | None,
        Option(
            "--tags-exclude",
            help="Consider all triggers except these (comma-separated or repeated).",
        ),
    ] = None,
    include: Annotated[
        bool,
        Option("--include/--exclude", help="Keep movies that match, or that do not match."),
    ] = True,
    min_valuations: Annotated[
        int,
        Option("--min-valuations", help="Minimum yes+no votes for a trigger to count."),
    ] = 10,
    min_positive: Annotated[
        int | None,
        Option("--min-positive", help="Minimum yes votes for a trigger to count."),
    ] = None,
    min_positive_percent: Annotated[
        int,
        Option("--min-positive-percent", min=0, max=100, help="Minimum yes percentage."),
    ] = 51,
    keep_filtered: Annotated[
        bool,
        Option("--keep-filtered/--exclude-filtered", help="Emit filtered-out movies (tagged)."),
    ] = False,
    soft: Annotated[
        bool,
        Option("--soft/--hard", help="Soft emits filtered movies with excluded=true; hard drops."),
    ] = False,
    output_path: Annotated[
        Path | None,
        Option("--output-path", help="Directory for output (default: ./output)."),
    ] = None,
    output_name: Annotated[
        str | None,
        Option("--output-name", help="Output file name without extension."),
    ] = None,
    max_entries: Annotated[
        int | None,
        Option("--max-entries", help="Split output into files of at most N movies."),
    ] = None,
    triggers_output: Annotated[
        TriggerOutput,
        Option(
            "--triggers",
            help="Triggers to keep in output: keep (all), keep_relevant (only "
            "--tags / non --tags-exclude), or delete (none).",
        ),
    ] = TriggerOutput.keep_relevant,
    json_output: Annotated[
        bool,
        Option("--json/--csv", help="Output format (default: json). CSV omits triggers."),
    ] = True,
) -> None:
    """Filter analysed movies by trigger criteria into one or more JSON files."""
    _reject_stray_args(ctx)
    fmt: OutputFormat = ctx.obj.get("output_format", OutputFormat.text)
    movies, stem = _load_movies(path_or_url)

    options = FilterOptions(
        tags=_flatten_tags(tags),
        tags_exclude=_flatten_tags(tags_exclude),
        include=include,
        min_valuations=min_valuations,
        min_positive=min_positive,
        min_positive_percent=min_positive_percent,
        write_filtered=soft or keep_filtered,
        max_entries=max_entries,
        trigger_output=triggers_output,
    )
    outcome = filter_movies(movies, options)

    directory = output_path or output_dir()
    name = output_name or f"{base_output_name(stem)}-filtered-{epoch()}"
    paths = write_analysed_split(
        outcome.movies,
        directory,
        name,
        fmt="json" if json_output else "csv",
        max_entries=max_entries,
    )

    summary = {
        "kept": outcome.kept,
        "filtered": outcome.filtered,
        "written": len(outcome.movies),
        "outputs": [str(p) for p in paths],
    }
    render_output(
        summary,
        fmt,
        text_render=lambda: console.print(
            f"[info]Kept {outcome.kept}[/info], filtered {outcome.filtered} "
            f"-> {', '.join(str(p) for p in paths)}"
        ),
    )
