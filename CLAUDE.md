# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A Python CLI that scrapes Letterboxd lists and annotates movies with DoesTheDogDie content-warning
triggers. Built on [Typer](https://typer.tiangolo.com/) with Rich output, structlog logging, and
Pydantic Settings. DoesTheDogDie is Cloudflare-protected, so scraping uses `curl_cffi` (Chrome TLS
impersonation) with an optional Playwright fallback and proxy support — **no API key**.

Distribution name: `letterboxd-cw` | Python package: `letterboxd_cw` | Entry point: `letterboxd-cw`

Commands: `scrape` (list → CSV/JSON), `analyse` (attach triggers), `filter` (select by criteria),
`triggers` (browse/update the taxonomy).

## Commands

This project uses [uv](https://docs.astral.sh/uv/) for package management.

```bash
# Install dependencies
uv sync --all-extras

# Run the CLI
uv run letterboxd-cw --help

# Tasks via taskipy (uv run task <name>)
uv run task lint        # ruff check .
uv run task fmt         # ruff format .
uv run task test        # pytest (parallel, 80% coverage enforced)
uv run task test-fast   # pytest --no-cov -n auto
uv run task audit       # pip-audit

# Or run tools directly
uv run ruff check .
uv run ruff format .
uv run pytest
uv run pytest --no-cov

# Install pre-commit hooks
uv run pre-commit install

# Run pre-commit on all files
uv run pre-commit run --all-files

# Versioning
uv run cz bump           # bump version, update CHANGELOG, tag
uv run cz changelog      # update CHANGELOG only

# Serve docs locally (live reload)
uv run --group docs mkdocs serve

# Build static docs site (CI deploys this to GitHub Pages via actions/deploy-pages)
uv run --group docs mkdocs build
```

## CI/CD

`.github/workflows/ci.yml` triggers on push/PR to `main` and `dev`. One job:

- **`ci`** — ruff format check → ruff lint → pytest → pip-audit → trivy (CRITICAL/HIGH CVE scan).

`.github/workflows/release.yml` triggers on version tags (`v*`) and manual `workflow_dispatch`. One job:

- **`docs`** — builds the site with `mkdocs build` and deploys it to **GitHub Pages** via
  `actions/upload-pages-artifact` + `actions/deploy-pages` (the `github-pages` environment).
  Permissions: `pages: write`, `id-token: write`, `contents: read`. There is **no PyPI publish**.

Pages Source must be set to **"GitHub Actions"** (Settings → Pages), and the `github-pages`
environment must allow the `v*` tag (Settings → Environments → Deployment branches and tags → no
restriction, or a `v*` rule) — otherwise the tag-triggered deploy is blocked. Site:
https://rwrotson.github.io/letterboxd-cw/

Dependabot opens weekly PRs for pip packages and GitHub Actions (`.github/dependabot.yml`).

## Architecture

### Package Layout & Build

Source lives in `src/letterboxd_cw/` — the standard `src/` layout. The uv build backend is configured in `pyproject.toml`:

```toml
[tool.uv.build-backend]
module-name = "letterboxd_cw"
module-root = "src"
```

All internal imports are **absolute**, using the `letterboxd_cw.` prefix:

```python
from letterboxd_cw.cli.app import app
from letterboxd_cw.utils.console import get_console
```

### Entry Point & Startup

`src/letterboxd_cw/main.py` is minimal: calls `setup_logging()`, `get_console()`, then `app()`. The console script entry point is `letterboxd_cw.main:main`.

### CLI Structure

```
src/letterboxd_cw/cli/app.py          — Root Typer app; registers top-level commands + global options
src/letterboxd_cw/cli/callbacks/      — Eager option callbacks that print metadata and exit
src/letterboxd_cw/cli/commands/       — One module per command (triggers, scrape, analyse, filter)
src/letterboxd_cw/cli/_common.py      — make_fetcher(), is_url(), cached stderr progress console
```

Each command is a plain function (e.g. `scrape_command`) registered on the root app via
`app.command(name="scrape")(scrape_command)`. Command modules are thin: they parse options,
build a fetcher, call a service, and write output. The root callback (`app.py`) sets
`ctx.obj["output_format"]` and adjusts the root logger level when `--verbose` is passed.

Commands emit their stdout summary through `utils.output.render_output(summary, fmt, text_render=…)`
— it prints JSON when `-f json` is set, otherwise runs the Rich `text_render` callback. The `filter`
command is registered with `context_settings={"allow_extra_args": True}` so it can turn a stray
`--tags a b c` (space-separated) into a helpful "comma-separate them" hint instead of Click's opaque
error.

To add a command: create `src/letterboxd_cw/cli/commands/<name>.py` with a `<name>_command`
function, export it from `commands/__init__.py`, and register it in `app.py`. **Do not** name the
function the same as its module (it shadows the submodule for `monkeypatch`/imports).

### Layers

- `scraping/` — network isolated behind the `Fetcher` protocol (`fetcher.py`): `CurlCffiFetcher`
  (default, thread-local sessions, retries, proxy rotation, challenge detection), `PlaywrightFetcher`
  (optional fallback), `AutoFetcher` (escalates on Cloudflare block). `cache.py` is an on-disk
  response cache. `letterboxd.py` / `doesthedogdie.py` are **pure** `(html) -> models` parsers.
- `services/` — orchestration: `scrape.py`, `analyse.py` (also `scrape_and_analyse()`), `filter.py`
  (pure), `triggers.py`. Concurrency via `utils/concurrency.map_concurrent`.
- `io/` — `readers.py` (CSV/JSON → models, tolerant of extra columns) and `writers.py` (CSV/JSON
  output, naming, file splitting). File writes go through `core.paths.atomic_write_text`
  (temp file + `os.replace`) so concurrent cache writes and interrupted runs never corrupt a file.
- `core/` — `models.py` (Pydantic), `settings.py` (`FetcherConfig`, `PathsConfig`), `paths.py`.
- **Trigger taxonomy** — a snapshot ships in the package at `src/letterboxd_cw/data/triggers.json`
  (read-only fallback, so `triggers`/`analyse` work on a fresh install). `triggers update` scrapes
  the live site and writes to the user config dir (`config_triggers_path()`, under `platformdirs`);
  `resolve_triggers_path()` prefers that user copy, else the bundled file. Categories and
  supercategories are stored **lowercase**.

### Configuration via Environment Variables

`ConsoleConfig` (`src/letterboxd_cw/utils/console.py`) and `LogConfig` (`src/letterboxd_cw/utils/log.py`) are Pydantic `BaseSettings` classes that read from environment variables and `.env` files:

- Console: `LETTERBOXD_CW_CONSOLE_*`
- Logging: `LETTERBOXD_CW_LOG_*`

`get_console()` and `get_project_meta()` are `@cache`-decorated — call them anywhere without performance concern.

### Logging (structlog)

`setup_logging()` configures structlog bridged through stdlib via `ProcessorFormatter`. Both first-party (`structlog.get_logger()`) and third-party stdlib loggers share the same handler chain. Console output uses `ConsoleRenderer` by default; set `LETTERBOXD_CW_LOG_USE_JSON_FORMATTER=true` for JSON. File output is always JSON.

Use `structlog.contextvars.bind_contextvars(key=value)` to attach context that appears on every log line.

Before `setup_logging()` is called (e.g. in tests), structlog defaults to stderr output so it never pollutes stdout.

### Utilities

| Module | Purpose |
|--------|---------|
| `src/letterboxd_cw/utils/console.py` | Singleton Rich `Console` with theming |
| `src/letterboxd_cw/utils/log.py` | structlog setup; file + console handlers; `LogConfig` Pydantic settings |
| `src/letterboxd_cw/utils/output.py` | `OutputFormat` enum; `render_output()` and `echo_json()` helpers |
| `src/letterboxd_cw/utils/stdin.py` | `is_stdin_piped()`, `read_stdin_if_piped()`, `iter_stdin_lines()` |
| `src/letterboxd_cw/utils/meta.py` | Reads distribution metadata at runtime; scans `direct_url.json` for editable-install compat |
| `src/letterboxd_cw/utils/format.py` | Rich `Theme` with `info`/`warning`/`danger` styles |
| `src/letterboxd_cw/utils/emoji.py` | `Emoji` StrEnum for consistent emoji usage |
| `src/letterboxd_cw/utils/progress.py` | Rich `Progress` bar wired to the project console |
| `src/letterboxd_cw/utils/misc.py` | `find_project_root()` helper |

### Types & Style

There is **no mypy** in this project. Ruff enforces annotations (ANN) and docstrings (D), so all
new code must still be fully type-annotated. Python 3.13+ syntax is used throughout: `X | Y` unions
(not `Optional[X]`) and PEP 695 generics (`def f[T](...)`).

### Testing

Parsers are pure and tested against saved HTML fixtures in `tests/fixtures/` — the unit suite never
hits the network. Use the `StubFetcher` (exposed via the `stub_fetcher` conftest fixture) to test
services and commands offline. Note: a test directory must not be named after a stdlib module
(the DDD/Letterboxd I/O tests live under `tests/dataio/`, not `tests/io/`, to avoid shadowing
stdlib `io`).
