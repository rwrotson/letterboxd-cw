"""Write command output as CSV or JSON, with output-path/name resolution."""

import csv
import io
import json
import re
import time
from pathlib import Path
from typing import Literal

from letterboxd_cw.core.models import CSV_HEADERS, AnalysedMovie, MovieRecord
from letterboxd_cw.core.paths import atomic_write_text, ensure_dir

# Tags appended by the pipeline stages that produce output files.
STAGE_TAGS = ("analysed", "filtered")

# Matches a trailing pipeline suffix: the scrape epoch followed by any number of
# ``-<tag>-<epoch>`` pairs, e.g. ``-1783333765-analysed-1783337157-filtered-1783337329``.
# Used to strip accumulated suffixes so each stage *replaces* rather than appends.
_STAGE_SUFFIX_RE = re.compile(rf"-\d+(?:-(?:{'|'.join(STAGE_TAGS)})-\d+)*$")


def epoch() -> int:
    """Return the current Unix time in whole seconds."""
    return int(time.time())


def base_output_name(name: str) -> str:
    """Strip any accumulated pipeline suffix from an input file's stem.

    Pipeline stages name their output ``<base>-<epoch>`` (scrape) and
    ``<stem>-<tag>-<epoch>`` (analyse/filter). Feeding one stage's output into the
    next would otherwise accumulate suffixes; this reduces a stem back to its base
    slug so the next stage's tag/epoch replaces the old ones::

        watchlist-owner-1783333765-analysed-1783337157  ->  watchlist-owner

    Names without a pipeline suffix (e.g. a fresh URL slug) are returned unchanged.
    """
    return _STAGE_SUFFIX_RE.sub("", name)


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


def _write_csv(records: list[MovieRecord], path: Path) -> Path:
    """Write movie records as CSV using the flat ``CSV_HEADERS`` columns."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(CSV_HEADERS))
    writer.writeheader()
    for record in records:
        writer.writerow(record.to_csv_row())
    return atomic_write_text(path, buffer.getvalue())


def write_movie_records(records: list[MovieRecord], path: Path) -> Path:
    """Write scrape records as CSV or JSON, inferred from the path suffix."""
    if path.suffix.lower() == ".json":
        payload = [r.model_dump() for r in records]
        return atomic_write_text(path, json.dumps(payload, indent=2, ensure_ascii=False))
    return _write_csv(records, path)


def write_analysed_movies(movies: list[AnalysedMovie], path: Path) -> Path:
    """Write analysed movies as a JSON list."""
    payload = [_analysed_to_dict(m) for m in movies]
    return atomic_write_text(path, json.dumps(payload, indent=2, ensure_ascii=False))


def write_analysed_csv(movies: list[AnalysedMovie], path: Path) -> Path:
    """Write analysed movies as flat CSV (the ``triggers`` map is omitted)."""
    return _write_csv(movies, path)


def write_analysed_split(
    movies: list[AnalysedMovie],
    output_dir: Path,
    name: str,
    *,
    fmt: Literal["json", "csv"] = "json",
    max_entries: int | None = None,
) -> list[Path]:
    """Write analysed movies to one or more files in *fmt* (``json`` or ``csv``).

    CSV output uses the flat movie columns and omits the ``triggers`` map. When
    *max_entries* is set and exceeded, output is split into ``<name>-1.<ext>``,
    ``<name>-2.<ext>`` … otherwise a single ``<name>.<ext>``.
    """
    write = write_analysed_movies if fmt == "json" else write_analysed_csv
    if not max_entries or len(movies) <= max_entries:
        return [write(movies, build_output_path(output_dir, name, fmt))]

    paths: list[Path] = []
    for index in range(0, len(movies), max_entries):
        chunk = movies[index : index + max_entries]
        file_index = index // max_entries + 1
        path = build_output_path(output_dir, name, fmt, index=file_index)
        paths.append(write(chunk, path))
    return paths
