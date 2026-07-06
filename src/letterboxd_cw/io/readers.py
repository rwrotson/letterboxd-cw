"""Read movie datasets (CSV or JSON) into models."""

import csv
import json
from pathlib import Path

from letterboxd_cw.core.models import AnalysedMovie, MovieRecord

# Accepted header spellings mapped to model field names.
_FIELD_ALIASES = {
    "date": "date",
    "name": "name",
    "year": "year",
    "letterboxd uri": "letterboxd_uri",
    "letterboxd_uri": "letterboxd_uri",
    "original name": "original_name",
    "original_name": "original_name",
    "doesthedogdie_uri": "doesthedogdie_uri",
}


def _normalise_keys(row: dict[str, object]) -> dict[str, object]:
    """Map arbitrary header spellings to model field names."""
    out: dict[str, object] = {}
    for key, value in row.items():
        if key is None:
            continue
        field = _FIELD_ALIASES.get(key.strip().lower())
        if field:
            out[field] = value
    return out


def _coerce_year(value: object) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def _record_from_dict(row: dict[str, object]) -> MovieRecord:
    data = _normalise_keys(row)
    original = str(data.get("original_name") or "").strip()
    return MovieRecord(
        date=str(data.get("date") or ""),
        name=str(data.get("name") or "").strip(),
        year=_coerce_year(data.get("year")),
        letterboxd_uri=str(data.get("letterboxd_uri") or "").strip(),
        original_name=original or None,
    )


def read_movie_records(path: Path) -> list[MovieRecord]:
    """Read a CSV or JSON file into ``MovieRecord`` objects.

    Requires at least a ``Name`` column/field; extra columns are ignored.
    """
    if path.suffix.lower() == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, list):
            msg = f"Expected a JSON list of movies in {path}"
            raise TypeError(msg)
        return [_record_from_dict(item) for item in payload]

    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        return [_record_from_dict(row) for row in reader]


def read_analysed_movies(path: Path) -> list[AnalysedMovie]:
    """Read an analysed JSON file (movies with a ``triggers`` mapping)."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        msg = f"Expected a JSON list of analysed movies in {path}"
        raise TypeError(msg)
    return [AnalysedMovie.model_validate(item) for item in payload]
