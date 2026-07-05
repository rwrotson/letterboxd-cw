"""``analyse`` command: enrich a movie dataset with DDD content warnings."""

from pathlib import Path
from typing import Annotated

import structlog
import typer
from rich.progress import BarColumn, MofNCompleteColumn, Progress, SpinnerColumn, TextColumn
from typer import Argument, Context, Option

from letterboxd_cw.cli._common import make_fetcher, progress_console
from letterboxd_cw.core.models import MovieRecord
from letterboxd_cw.core.paths import output_dir
from letterboxd_cw.core.settings import FetchEngine, get_fetcher_config
from letterboxd_cw.io.readers import read_movie_records
from letterboxd_cw.io.writers import build_output_path, epoch, write_analysed_movies
from letterboxd_cw.scraping.letterboxd import list_slug_from_url
from letterboxd_cw.services import triggers_service as ts
from letterboxd_cw.services.analyse_service import analyse_movies
from letterboxd_cw.services.scrape_service import scrape_list
from letterboxd_cw.utils.console import get_console
from letterboxd_cw.utils.output import OutputFormat, echo_json

console = get_console()
log = structlog.get_logger()


def _is_url(value: str) -> bool:
    return value.startswith(("http://", "https://"))


def _load_records(
    path_or_url: str,
    fetcher: object,
    concurrency: int,
) -> tuple[list[MovieRecord], str]:
    """Return (records, source stem) from either a file path or a list URL."""
    if _is_url(path_or_url):
        records = scrape_list(path_or_url, fetcher, concurrency=concurrency)  # type: ignore[arg-type]
        return records, list_slug_from_url(path_or_url)
    path = Path(path_or_url)
    return read_movie_records(path), path.stem


def analyse_command(
    ctx: Context,
    path_or_url: Annotated[str, Argument(help="CSV/JSON dataset path, or a Letterboxd list URL.")],
    output_path: Annotated[
        Path | None,
        Option("--output-path", help="Directory for the output file (default: ./output)."),
    ] = None,
    output_name: Annotated[
        str | None,
        Option("--output-name", help="Output file name without extension."),
    ] = None,
    proxy: Annotated[str | None, Option("--proxy", help="Proxy URL(s), comma-separated.")] = None,
    engine: Annotated[
        FetchEngine | None,
        Option("--engine", help="Fetch engine override (auto/curl_cffi/playwright)."),
    ] = None,
    no_cache: Annotated[bool, Option("--no-cache", help="Bypass the HTTP cache.")] = False,
) -> None:
    """Annotate each movie with DoesTheDogDie trigger statistics."""
    fmt: OutputFormat = ctx.obj.get("output_format", OutputFormat.text)
    directory = output_path or output_dir()
    concurrency = get_fetcher_config().concurrency
    category_map = ts.href_to_category(ts.load_triggers())

    fetcher = make_fetcher(proxy=proxy, engine=engine, no_cache=no_cache)
    try:
        records, stem = _load_records(path_or_url, fetcher, concurrency)
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            MofNCompleteColumn(),
            console=progress_console(),
            transient=True,
        ) as progress:
            task = progress.add_task("Analysing movies", total=len(records))
            analysed = analyse_movies(
                records,
                fetcher,  # type: ignore[arg-type]
                category_map,
                concurrency=concurrency,
                on_progress=lambda: progress.advance(task),
            )
    finally:
        fetcher.close()

    name = output_name or f"{stem}-analysed-{epoch()}"
    path = build_output_path(directory, name, "json")
    write_analysed_movies(analysed, path)

    with_triggers = sum(1 for m in analysed if m.triggers)
    if fmt == OutputFormat.json:
        echo_json({"movies": len(analysed), "with_triggers": with_triggers, "output": str(path)})
    else:
        console.print(
            f"[info]Analysed {len(analysed)} movies[/info] "
            f"({with_triggers} with triggers) -> {path}"
        )
    raise typer.Exit(0)
