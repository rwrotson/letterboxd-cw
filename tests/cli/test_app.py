import json

import pytest
from typer.testing import CliRunner

from letterboxd_cw.cli.app import app

runner = CliRunner()


def test_version_output_contains_app_name() -> None:
    result = runner.invoke(app, ["--version"])

    assert result.exit_code == 0
    assert "letterboxd-cw" in result.output


@pytest.mark.parametrize("flag", ["--authors", "-A"])
def test_authors_flag_shows_author_name(flag: str) -> None:
    result = runner.invoke(app, [flag])

    assert result.exit_code == 0
    assert "Igor Lashkov" in result.output


def test_commands_are_registered() -> None:
    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0

    for command in ("triggers", "scrape", "analyse", "filter"):
        assert command in result.output


def test_triggers_lists_supercategory() -> None:
    result = runner.invoke(app, ["triggers", "animals"])

    assert result.exit_code == 0
    assert "animals:" in result.output
    assert "does-a-cat-die" in result.output


@pytest.mark.parametrize("flag", ["--verbose", "-V"])
def test_verbose_flag_exits_zero(flag: str) -> None:
    result = runner.invoke(app, [flag, "triggers", "animals"])

    assert result.exit_code == 0


def test_output_format_json_produces_valid_json() -> None:
    result = runner.invoke(app, ["--output-format", "json", "triggers", "animals"])

    assert result.exit_code == 0

    data = json.loads(result.output)

    assert "animals" in data["groups"]


def test_output_format_invalid_value_fails() -> None:
    result = runner.invoke(app, ["--output-format", "xml", "triggers"])

    assert result.exit_code != 0
