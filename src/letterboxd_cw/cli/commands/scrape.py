"""``scrape`` command: turn a Letterboxd list URL into a CSV/JSON dataset."""

from pathlib import Path
from typing import Annotated

import structlog
import typer
from rich.progress import BarColumn, MofNCompleteColumn, Progress, SpinnerColumn, TextColumn
from typer import Argument, Context, Option

from letterboxd_cw.cli._common import make_fetcher, progress_console
from letterboxd_cw.core.paths import output_dir
from letterboxd_cw.core.settings import FetchEngine, get_fetcher_config
from letterboxd_cw.io.writers import build_output_path, epoch, write_movie_records
from letterboxd_cw.scraping.letterboxd import list_slug_from_url
from letterboxd_cw.services.scrape_service import scrape_list
from letterboxd_cw.utils.console import get_console
from letterboxd_cw.utils.output import OutputFormat, echo_json

console = get_console()
log = structlog.get_logger()


def scrape_command(
    ctx: Context,
    letterboxd_url: Annotated[str, Argument(help="URL of the Letterboxd list to scrape.")],
    json_output: Annotated[
        bool,
        Option("--json/--csv", help="Output format (default: csv)."),
    ] = False,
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
    limit: Annotated[
        int | None,
        Option("--limit", help="Only scrape the first N films."),
    ] = None,
    no_cache: Annotated[bool, Option("--no-cache", help="Bypass the HTTP cache.")] = False,
) -> None:
    """Scrape a Letterboxd list into a Date,Name,Year,Letterboxd URI dataset."""
    fmt: OutputFormat = ctx.obj.get("output_format", OutputFormat.text)
    ext = "json" if json_output else "csv"
    directory = output_path or output_dir()
    name = output_name or f"{list_slug_from_url(letterboxd_url)}-{epoch()}"
    concurrency = get_fetcher_config().concurrency

    fetcher = make_fetcher(proxy=proxy, engine=engine, no_cache=no_cache)
    try:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            MofNCompleteColumn(),
            console=progress_console(),
            transient=True,
        ) as progress:
            task = progress.add_task("Scraping films", total=None)
            records = scrape_list(
                letterboxd_url,
                fetcher,
                concurrency=concurrency,
                limit=limit,
                on_start=lambda total: progress.update(task, total=total),
                on_progress=lambda: progress.advance(task),
            )
    finally:
        fetcher.close()

    path = build_output_path(directory, name, ext)
    write_movie_records(records, path)

    if fmt == OutputFormat.json:
        echo_json({"films": len(records), "output": str(path)})
    else:
        console.print(f"[info]Scraped {len(records)} films[/info] -> {path}")
    raise typer.Exit(0)
