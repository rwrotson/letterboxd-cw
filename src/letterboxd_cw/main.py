from letterboxd_cw.cli.app import app
from letterboxd_cw.utils.console import get_console
from letterboxd_cw.utils.log import setup_logging


def main() -> None:
    setup_logging()
    get_console()
    app()
