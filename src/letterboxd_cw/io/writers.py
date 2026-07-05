"""Write command output as CSV or JSON, with output-path/name resolution."""

import csv
import json
import time
from pathlib import Path

from letterboxd_cw.core.models import CSV_HEADERS, AnalysedMovie, MovieRecord
from letterboxd_cw.core.paths import ensure_dir


def epoch() -> int:
    """Return the current Unix time in whole seconds."""
    return int(time.time())


def build_output_path(
    output_dir: Path,
    name: str,
    ext: str,
    *,
    index: int | None = None,
) -> Path:
    """Compose ``<output_dir>/<name>[-<index>].<ext>`` (creating the dir)."""
    ensure_dir(output_dir)
    stem = name if index is None else f"{name}-{index}"
    return output_dir / f"{stem}.{ext.lstrip('.')}"


def _analysed_to_dict(movie: AnalysedMovie) -> dict[str, object]:
    data = movie.model_dump()
    if data.get("excluded") is None:
        data.pop("excluded", None)
    return data


def write_movie_records(records: list[MovieRecord], path: Path) -> Path:
    """Write scrape records as CSV or JSON, inferred from the path suffix."""
    ensure_dir(path.parent)
    if path.suffix.lower() == ".json":
        payload = [r.model_dump() for r in records]
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(CSV_HEADERS))
        writer.writeheader()
        for record in records:
            writer.writerow(record.to_csv_row())
    return path


def write_analysed_movies(movies: list[AnalysedMovie], path: Path) -> Path:
    """Write analysed movies as a JSON list."""
    ensure_dir(path.parent)
    payload = [_analysed_to_dict(m) for m in movies]
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def write_analysed_split(
    movies: list[AnalysedMovie],
    output_dir: Path,
    name: str,
    *,
    max_entries: int | None = None,
) -> list[Path]:
    """Write analysed movies to one or more JSON files.

    When *max_entries* is set and exceeded, output is split into
    ``<name>-1.json``, ``<name>-2.json`` … Otherwise a single ``<name>.json``.
    """
    if not max_entries or len(movies) <= max_entries:
        return [write_analysed_movies(movies, build_output_path(output_dir, name, "json"))]

    paths: list[Path] = []
    for index in range(0, len(movies), max_entries):
        chunk = movies[index : index + max_entries]
        file_index = index // max_entries + 1
        path = build_output_path(output_dir, name, "json", index=file_index)
        paths.append(write_analysed_movies(chunk, path))
    return paths
