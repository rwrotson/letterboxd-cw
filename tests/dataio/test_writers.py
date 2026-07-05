import csv
import json
from pathlib import Path

from letterboxd_cw.core.models import AnalysedMovie, MovieRecord, TriggerStat
from letterboxd_cw.io.writers import (
    build_output_path,
    write_analysed_movies,
    write_analysed_split,
    write_movie_records,
)


def _records() -> list[MovieRecord]:
    return [
        MovieRecord(date="2025-10-10", name="A", year=1978, letterboxd_uri="u1"),
        MovieRecord(date="2025-10-10", name="B", year=1990, letterboxd_uri="u2"),
    ]


def test_write_csv(tmp_path: Path) -> None:
    path = build_output_path(tmp_path, "out", "csv")
    write_movie_records(_records(), path)
    rows = list(csv.DictReader(path.open(encoding="utf-8")))

    assert list(rows[0].keys()) == ["Date", "Name", "Year", "Letterboxd URI"]
    assert rows[0]["Name"] == "A"
    assert rows[0]["Year"] == "1978"


def test_write_json(tmp_path: Path) -> None:
    path = build_output_path(tmp_path, "out", "json")
    write_movie_records(_records(), path)
    data = json.loads(path.read_text(encoding="utf-8"))

    assert data[0] == {"date": "2025-10-10", "name": "A", "year": 1978, "letterboxd_uri": "u1"}


def test_write_analysed_omits_none_excluded(tmp_path: Path) -> None:
    movie = AnalysedMovie(
        name="M",
        triggers={"/x": TriggerStat(href="/x", name="x", positive=1, negative=0)},
    )
    path = write_analysed_movies([movie], tmp_path / "a.json")
    data = json.loads(path.read_text(encoding="utf-8"))

    assert "excluded" not in data[0]
    assert data[0]["triggers"]["/x"]["positive"] == 1


def test_write_split_single_file(tmp_path: Path) -> None:
    movies = [AnalysedMovie(name=str(i)) for i in range(3)]
    paths = write_analysed_split(movies, tmp_path, "f", max_entries=None)

    assert len(paths) == 1
    assert paths[0].name == "f.json"


def test_write_split_multiple_files(tmp_path: Path) -> None:
    movies = [AnalysedMovie(name=str(i)) for i in range(5)]
    paths = write_analysed_split(movies, tmp_path, "f", max_entries=2)

    assert [p.name for p in paths] == ["f-1.json", "f-2.json", "f-3.json"]

    first = json.loads(paths[0].read_text(encoding="utf-8"))

    assert len(first) == 2
