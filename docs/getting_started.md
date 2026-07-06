# Getting Started

## Requirements

- Python 3.13+
- [uv](https://docs.astral.sh/uv/getting-started/installation/)

## Installation

```bash
git clone <repo-url>
cd letterboxd-cw
uv sync --all-extras
uv run pre-commit install

# Optional: install the Playwright browser for the fallback fetch engine
uv run playwright install chromium
```

## Running the CLI

```bash
uv run letterboxd-cw --help
uv run letterboxd-cw --version
```

## A full workflow

```bash
# 1. Scrape a Letterboxd list into a CSV
uv run letterboxd-cw scrape \
  https://letterboxd.com/official/list/letterboxds-top-500-films/ --csv \
  --output-path ./output --output-name top-500

# 2. Annotate each movie with DoesTheDogDie triggers
uv run letterboxd-cw analyse ./output/top-500.csv

# 3. Keep only movies WITHOUT confirmed animal abuse
uv run letterboxd-cw filter ./output/top-500-analysed-*.json \
  --tags are-animals-abused --exclude

# Consider several triggers at once (comma-separated — no spaces)
uv run letterboxd-cw filter ./output/top-500-analysed-*.json \
  --tags are-animals-abused,is-there-dog-fighting --min-valuations 2

# Browse the trigger taxonomy at any time
uv run letterboxd-cw triggers animals
uv run letterboxd-cw triggers does-a-cat-die   # shows the description
```

`analyse` also accepts a list URL directly (it scrapes first):

```bash
uv run letterboxd-cw analyse https://letterboxd.com/official/list/letterboxds-top-500-films/
```

### Global flags

These flags work in front of any command:

```bash
uv run letterboxd-cw --verbose analyse ./data/watchlist.csv       # DEBUG logging
uv run letterboxd-cw --output-format json triggers animals        # machine-readable JSON
```

### Shell completion

```bash
uv run letterboxd-cw completion install
uv run letterboxd-cw completion install --shell zsh
uv run letterboxd-cw completion show
```

## Development Commands

Tasks are available via taskipy — run with `uv run task <name>`:

```bash
uv run task lint        # ruff check .
uv run task fmt         # ruff format .
uv run task test        # pytest (parallel, 80% coverage enforced)
uv run task test-fast   # pytest --no-cov -n auto
uv run task audit       # pip-audit dependency audit
```

The unit suite is network-free: parsers run against saved HTML fixtures in `tests/fixtures/`, and
services/commands use the `stub_fetcher` fixture.

## Adding a command

1. Create `src/letterboxd_cw/cli/commands/my_command.py` with a `my_command_command` function
   (do not name the function the same as the module — it shadows the submodule for imports/tests):

```python
from typer import Context

from letterboxd_cw.utils.console import get_console
from letterboxd_cw.utils.output import OutputFormat, render_output

console = get_console()


def my_command_command(ctx: Context, name: str) -> None:
    """Do something."""
    fmt = ctx.obj.get("output_format", OutputFormat.text)
    render_output({"name": name}, fmt, text_render=lambda: console.print(f"Hi {name}"))
```

2. Export it from `commands/__init__.py` and register it in `cli/app.py`:

```python
from letterboxd_cw.cli.commands import my_command_command
app.command(name="my-command")(my_command_command)
```

## Configuration

Behaviour is configured via environment variables or a `.env` file (copy `.env.example`):

| Prefix | Controls |
|--------|----------|
| `LETTERBOXD_CW_FETCH_*` | Engine, proxies, timeout, retries, throttle, concurrency |
| `LETTERBOXD_CW_CONSOLE_*` | Rich console (theme, colors, width) |
| `LETTERBOXD_CW_LOG_*` | Log level, file path, rotation, JSON format |
| `LETTERBOXD_CW_CONFIG_DIR` / `_OUTPUT_DIR` / `_CACHE_*` | Paths and caching |

`CONFIG_DIR` and `CACHE_DIR` default to per-user `platformdirs` locations (so the CLI works from any
directory); `OUTPUT_DIR` defaults to `./output` in the current directory. A trigger-taxonomy snapshot
is bundled in the package, so no `triggers update` is required before first use.

```env
LETTERBOXD_CW_FETCH_ENGINE=curl_cffi
LETTERBOXD_CW_FETCH_PROXY=http://user:pass@host:port
LETTERBOXD_CW_FETCH_MIN_DELAY=1.0
LETTERBOXD_CW_LOG_LEVEL=DEBUG
```
