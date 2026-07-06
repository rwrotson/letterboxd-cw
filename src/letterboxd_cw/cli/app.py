import logging
from typing import Annotated

from typer import Context, Option, Typer

from letterboxd_cw.cli.callbacks import meta as meta_callbacks
from letterboxd_cw.cli.commands import (
    analyse_command,
    completion_app,
    filter_command,
    scrape_command,
    triggers_command,
)
from letterboxd_cw.utils.console import get_console
from letterboxd_cw.utils.output import OutputFormat

app = Typer(no_args_is_help=True)

app.command(name="triggers")(triggers_command)
app.command(name="scrape")(scrape_command)
app.command(name="analyse")(analyse_command)
# allow_extra_args lets the filter command catch stray positional tags (from
# `--tags a b c` instead of `--tags a,b,c`) and print a targeted hint.
app.command(name="filter", context_settings={"allow_extra_args": True})(filter_command)

app.add_typer(completion_app, name="completion")

console = get_console()


@app.callback()
def main(
    ctx: Context,
    version: Annotated[  # noqa: ARG001
        bool,
        Option(
            "--version",
            "-v",
            help="Show the application's version and exit.",
            callback=meta_callbacks.version_cb,
            is_eager=True,
        ),
    ] = False,
    authors: Annotated[  # noqa: ARG001
        bool,
        Option(
            "--authors",
            "-A",
            help="Show the application's authors contacts and exit.",
            callback=meta_callbacks.authors_cb,
            is_eager=True,
        ),
    ] = False,
    verbose: Annotated[
        bool,
        Option(
            "--verbose",
            "-V",
            help="Enable verbose (DEBUG) logging.",
        ),
    ] = False,
    output_format: Annotated[
        OutputFormat,
        Option(
            "--output-format",
            "-f",
            help="Output format.",
        ),
    ] = OutputFormat.text,
) -> None:
    """Manage the main application state and top-level options like --version."""
    ctx.ensure_object(dict)
    ctx.obj["output_format"] = output_format
    if verbose:
        root = logging.getLogger()
        root.setLevel(logging.DEBUG)
        for handler in root.handlers:
            handler.setLevel(logging.DEBUG)
