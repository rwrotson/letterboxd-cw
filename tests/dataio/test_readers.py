import json
from pathlib import Path

from letterboxd_cw.io.readers import read_analysed_movies, read_movie_records

CSV = """Date,Name,Year,Letterboxd URI
2025-10-10,The Cat from Outer Space,1978,https://boxd.it/1Fce
2026-04-23,Marty Supreme,2025,https://boxd.it/Off0
"""


def test_read_csv(tmp_path: Path) -> None:
    path = tmp_path / "list.csv"
    path.write_text(CSV, encoding="utf-8")
    records = read_movie_records(path)

    assert len(records) == 2
    assert records[1].name == "Marty Supreme"
    assert records[1].year == 2025
    assert records[1].letterboxd_uri == "https://boxd.it/Off0"


def test_read_json_snake_case(tmp_path: Path) -> None:
    path = tmp_path / "list.json"
    path.write_text(
        json.dumps([{"date": "2025", "name": "X", "year": 1999, "letterboxd_uri": "u"}]),
        encoding="utf-8",
    )
    records = read_movie_records(path)

    assert records[0].name == "X"
    assert records[0].year == 1999


def test_read_csv_original_name(tmp_path: Path) -> None:
    path = tmp_path / "list.csv"
    path.write_text(
        "Name,Year,Original Name\nYura Was Here,2025,Здесь был Юра\nMarty Supreme,2025,\n",
        encoding="utf-8",
    )
    records = read_movie_records(path)

    assert records[0].original_name == "Здесь был Юра"
    assert records[1].original_name is None


def test_read_csv_bad_year_becomes_none(tmp_path: Path) -> None:
    path = tmp_path / "list.csv"
    path.write_text("Name,Year\nFilm,unknown\n", encoding="utf-8")
    records = read_movie_records(path)

    assert records[0].year is None


def test_read_analysed_movies(tmp_path: Path) -> None:
    path = tmp_path / "a.json"
    payload = [
        {
            "date": "2026-04-23",
            "name": "Marty Supreme",
            "year": 2025,
            "letterboxd_uri": "https://boxd.it/Off0",
            "doesthedogdie_uri": "https://www.doesthedogdie.com/media/1088466",
            "triggers": {
                "/does-a-cat-die": {
                    "href": "/does-a-cat-die",
                    "name": "a cat dies",
                    "category": "Animal Death",
                    "positive": 3,
                    "negative": 1,
                }
            },
        }
    ]
    path.write_text(json.dumps(payload), encoding="utf-8")
    movies = read_analysed_movies(path)

    assert movies[0].triggers["/does-a-cat-die"].positive == 3
