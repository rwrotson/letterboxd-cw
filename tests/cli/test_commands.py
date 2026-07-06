import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from letterboxd_cw.cli.app import app
from letterboxd_cw.core.models import AnalysedMovie, MovieRecord, TriggerStat

runner = CliRunner()

LIST_URL = "https://letterboxd.com/official/list/letterboxds-top-500-films/"


def test_scrape_writes_csv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    records = [MovieRecord(date="2026-01-01", name="A", year=1999, letterboxd_uri="u")]
    monkeypatch.setattr(
        "letterboxd_cw.cli.commands.scrape.scrape_list",
        lambda *a, **k: records,  # noqa: ARG005
    )
    result = runner.invoke(
        app, ["scrape", LIST_URL, "--output-path", str(tmp_path), "--output-name", "out"]
    )
    assert result.exit_code == 0

    content = (tmp_path / "out.csv").read_text(encoding="utf-8")

    assert "Date,Name,Year,Letterboxd URI" in content
    assert "A" in content


def test_scrape_json_output_format(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    records = [MovieRecord(name="A", year=1999)]
    monkeypatch.setattr(
        "letterboxd_cw.cli.commands.scrape.scrape_list",
        lambda *a, **k: records,  # noqa: ARG005
    )
    result = runner.invoke(
        app,
        [
            "-f",
            "json",
            "scrape",
            LIST_URL,
            "--json",
            "--output-path",
            str(tmp_path),
            "--output-name",
            "o",
        ],
    )

    assert result.exit_code == 0
    assert json.loads(result.output)["films"] == 1
    assert (tmp_path / "o.json").exists()


def test_analyse_writes_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = tmp_path / "in.csv"
    source.write_text("Name,Year\nMarty Supreme,2025\n", encoding="utf-8")
    analysed = [
        AnalysedMovie(
            name="Marty Supreme",
            year=2025,
            doesthedogdie_uri="https://www.doesthedogdie.com/media/1088466",
            triggers={"/x": TriggerStat(href="/x", name="x", positive=3, negative=1)},
        )
    ]
    monkeypatch.setattr(
        "letterboxd_cw.cli.commands.analyse.analyse_movies",
        lambda *a, **k: analysed,  # noqa: ARG005
    )
    result = runner.invoke(
        app, ["analyse", str(source), "--output-path", str(tmp_path), "--output-name", "out"]
    )

    assert result.exit_code == 0

    data = json.loads((tmp_path / "out.json").read_text(encoding="utf-8"))

    assert data[0]["name"] == "Marty Supreme"
    assert data[0]["triggers"]["/x"]["positive"] == 3


def _analysed_file(path: Path) -> Path:
    payload = [
        {
            "name": "Has warning",
            "triggers": {"/dog": {"href": "/dog", "name": "dog", "positive": 30, "negative": 5}},
        },
        {
            "name": "No warning",
            "triggers": {"/dog": {"href": "/dog", "name": "dog", "positive": 1, "negative": 1}},
        },
    ]
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_filter_include(tmp_path: Path) -> None:
    source = _analysed_file(tmp_path / "a.json")
    result = runner.invoke(
        app,
        [
            "filter",
            str(source),
            "--tags",
            "dog",
            "--output-path",
            str(tmp_path),
            "--output-name",
            "f",
        ],
    )

    assert result.exit_code == 0

    data = json.loads((tmp_path / "f.json").read_text(encoding="utf-8"))

    assert [m["name"] for m in data] == ["Has warning"]


def test_filter_auto_name_replaces_prior_suffix(tmp_path: Path) -> None:
    # An input whose stem already carries a scrape epoch + analysed tag/epoch must
    # collapse back to the base slug, not accumulate another suffix.
    source = _analysed_file(tmp_path / "watchlist-owner-1783333765-analysed-1783337157.json")
    result = runner.invoke(
        app,
        ["filter", str(source), "--tags", "dog", "--output-path", str(tmp_path)],
    )

    assert result.exit_code == 0

    outputs = [p.name for p in tmp_path.glob("*-filtered-*.json")]
    assert len(outputs) == 1
    name = outputs[0]
    assert name.startswith("watchlist-owner-filtered-")
    assert "analysed" not in name
    assert "1783333765" not in name and "1783337157" not in name


def test_filter_triggers_delete(tmp_path: Path) -> None:
    source = _analysed_file(tmp_path / "a.json")
    result = runner.invoke(
        app,
        [
            "filter",
            str(source),
            "--tags",
            "dog",
            "--triggers",
            "delete",
            "--output-path",
            str(tmp_path),
            "--output-name",
            "f",
        ],
    )

    assert result.exit_code == 0

    data = json.loads((tmp_path / "f.json").read_text(encoding="utf-8"))
    assert [m["name"] for m in data] == ["Has warning"]
    assert all(m["triggers"] == {} for m in data)


def test_filter_stray_tag_args_give_hint(tmp_path: Path) -> None:
    # `--tags a b c` (unquoted spaces) leaves b, c as stray positionals; the
    # command should fail with a hint toward the comma-separated form.
    source = _analysed_file(tmp_path / "a.json")
    result = runner.invoke(app, ["filter", str(source), "--tags", "dog", "cat", "bird"])

    assert result.exit_code != 0
    assert "comma-separate" in result.output
    assert "cat" in result.output and "bird" in result.output


def test_filter_tags_comma_separated(tmp_path: Path) -> None:
    source = _analysed_file(tmp_path / "a.json")
    result = runner.invoke(
        app,
        [
            "filter",
            str(source),
            "--tags",
            "dog,cat",
            "--output-path",
            str(tmp_path),
            "--output-name",
            "f",
        ],
    )

    assert result.exit_code == 0
    data = json.loads((tmp_path / "f.json").read_text(encoding="utf-8"))
    assert [m["name"] for m in data] == ["Has warning"]


def test_filter_csv_output_omits_triggers(tmp_path: Path) -> None:
    source = _analysed_file(tmp_path / "a.json")
    result = runner.invoke(
        app,
        [
            "filter",
            str(source),
            "--tags",
            "dog",
            "--csv",
            "--output-path",
            str(tmp_path),
            "--output-name",
            "f",
        ],
    )

    assert result.exit_code == 0

    content = (tmp_path / "f.csv").read_text(encoding="utf-8")
    assert "Date,Name,Year,Letterboxd URI,Original Name" in content
    assert "Has warning" in content
    assert "triggers" not in content
    assert not (tmp_path / "f.json").exists()


def test_filter_soft_marks_excluded(tmp_path: Path) -> None:
    source = _analysed_file(tmp_path / "a.json")
    result = runner.invoke(
        app,
        [
            "filter",
            str(source),
            "--tags",
            "dog",
            "--soft",
            "--output-path",
            str(tmp_path),
            "--output-name",
            "f",
        ],
    )

    assert result.exit_code == 0

    data = json.loads((tmp_path / "f.json").read_text(encoding="utf-8"))
    by_name = {m["name"]: m for m in data}

    assert by_name["No warning"]["excluded"] is True
    assert "excluded" not in by_name["Has warning"]
