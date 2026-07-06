"""Resolution of config, output, cache and bundled-data locations."""

import os
import tempfile
from importlib.resources import files
from pathlib import Path

from letterboxd_cw.core.settings import get_paths_config

TRIGGERS_FILENAME = "triggers.json"


def ensure_dir(path: Path) -> Path:
    """Create *path* (and parents) if missing and return it."""
    path.mkdir(parents=True, exist_ok=True)
    return path


def atomic_write_text(path: Path, text: str, *, encoding: str = "utf-8") -> Path:
    """Write *text* to *path* atomically (temp file in the same dir + ``os.replace``).

    Prevents readers from observing a half-written file and avoids corruption if
    the process dies mid-write — important for the cache, whose writes come from
    several fetcher threads.
    """
    ensure_dir(path.parent)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding=encoding) as handle:
            handle.write(text)
        tmp.replace(path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return path


def config_dir() -> Path:
    """Directory holding the user-writable ``triggers.json``."""
    return get_paths_config().config_dir


def output_dir() -> Path:
    """Default directory for command output files."""
    return get_paths_config().output_dir


def cache_dir() -> Path:
    """Directory for cached HTTP responses."""
    return get_paths_config().cache_dir


def config_triggers_path() -> Path:
    """Return the user-writable triggers file (target of ``triggers update``)."""
    return config_dir() / TRIGGERS_FILENAME


def bundled_triggers_path() -> Path:
    """Return the read-only triggers taxonomy shipped inside the package."""
    return Path(str(files("letterboxd_cw.data") / TRIGGERS_FILENAME))


def resolve_triggers_path() -> Path:
    """Return the triggers file to read: the user's updated copy if present, else bundled."""
    user_copy = config_triggers_path()
    return user_copy if user_copy.exists() else bundled_triggers_path()
