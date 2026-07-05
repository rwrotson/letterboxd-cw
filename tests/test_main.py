from unittest.mock import patch

from letterboxd_cw.main import main


def test_main_calls_startup_sequence() -> None:
    with (
        patch("letterboxd_cw.main.setup_logging") as mock_logging,
        patch("letterboxd_cw.main.get_console") as mock_console,
        patch("letterboxd_cw.main.app") as mock_app,
    ):
        main()
        mock_logging.assert_called_once()
        mock_console.assert_called_once()
        mock_app.assert_called_once()
