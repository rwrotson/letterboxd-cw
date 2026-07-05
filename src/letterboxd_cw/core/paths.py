"""Resolution of config, output, cache and bundled-data locations."""

from pathlib import Path

from letterboxd_cw.core.settings import get_paths_config

TRIGGERS_FILENAME = "triggers.json"


def ensure_dir(path: Path) -> Path:
    """Create *path* (and parents) if missing and return it."""
    path.mkdir(parents=True, exist_ok=True)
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
    """Path to the triggers file under the config dir (``config/triggers.json``)."""
    return config_dir() / TRIGGERS_FILENAME


def resolve_triggers_path() -> Path:
    """Return the triggers file to read from (the config-dir copy)."""
    return config_triggers_path()
