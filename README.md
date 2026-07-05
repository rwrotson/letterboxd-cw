# letterboxd-cw

A command-line tool that scrapes movie lists from [Letterboxd](https://letterboxd.com/) and
annotates each film with content-warning **triggers** from
[DoesTheDogDie](https://www.doesthedogdie.com/) — so you can find, or avoid, movies by the things
they depict.

## What it does

1. **`scrape`** a Letterboxd list into a `Date,Name,Year,Letterboxd URI` dataset (CSV or JSON).
2. **`analyse`** that dataset, attaching every DoesTheDogDie trigger (with community yes/no votes and
   a top comment) to each movie.
3. **`filter`** analysed movies by trigger criteria (e.g. "keep everything without an on-screen dog
   death that ≥51% of voters confirmed").
4. **`triggers`** browse the full trigger taxonomy, or refresh it from the website.

DoesTheDogDie sits behind Cloudflare, so scraping uses [`curl_cffi`](https://github.com/lexiforest/curl_cffi)
(Chrome TLS impersonation) with an optional [Playwright](https://playwright.dev/python/) fallback and
proxy support. No API key is required.

## Stack

- **[Typer](https://typer.tiangolo.com/)** — CLI framework
- **[Rich](https://rich.readthedocs.io/)** — terminal output and progress bars
- **[curl_cffi](https://github.com/lexiforest/curl_cffi)** — Cloudflare-capable HTTP via TLS impersonation
- **[selectolax](https://github.com/rushter/selectolax)** — fast HTML parsing
- **[structlog](https://www.structlog.org/)** — structured logging
- **[Pydantic Settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)** — env-based configuration
- **[uv](https://docs.astral.sh/uv/)** — package management
- **[Ruff](https://docs.astral.sh/ruff/)** — linting and formatting
- **[pytest](https://docs.pytest.org/)** + **[pytest-xdist](https://github.com/pytest-dev/pytest-xdist)** — parallel testing with coverage enforcement

## Requirements

- Python 3.13+
- uv

## Getting Started

```bash
# Install dependencies
uv sync --all-extras

# (optional) install the Playwright browser for the fallback engine
uv run playwright install chromium

# Run the CLI
uv run letterboxd-cw --help
```

## Commands

### `scrape` — Letterboxd list → dataset

```bash
uv run letterboxd-cw scrape https://letterboxd.com/official/list/letterboxds-top-500-films/ --csv
uv run letterboxd-cw scrape <list-url> --json --output-path ./data --output-name top-500
```

| Option | Default | Description |
|--------|---------|-------------|
| `--json` / `--csv` | `csv` | Output format |
| `--output-path` | `./output` | Directory for the output file |
| `--output-name` | `<list-slug>-<epoch>` | Output file name (no extension) |
| `--limit` | all | Only scrape the first N films |
| `--proxy` / `--engine` / `--no-cache` | — | Fetch overrides |

Output columns: `Date,Name,Year,Letterboxd URI` (Date is the scrape date). Year and the `boxd.it`
short link come from each film page, so scraping fetches one page per film (cached and concurrent).

### `analyse` — attach content warnings

```bash
uv run letterboxd-cw analyse ./data/watchlist.csv
uv run letterboxd-cw analyse https://letterboxd.com/official/list/letterboxds-top-500-films/
```

Accepts a CSV/JSON file (with at least `Name`, ideally `Date,Name,Year,Letterboxd URI`) **or** a
Letterboxd list URL (which is scraped first). Produces a JSON list where each movie gains a
`doesthedogdie_uri` and a `triggers` map:

```json
{
  "name": "Marty Supreme",
  "year": 2025,
  "letterboxd_uri": "https://boxd.it/Off0",
  "doesthedogdie_uri": "https://www.doesthedogdie.com/media/1088466",
  "triggers": {
    "/is-a-child-abandoned-by-a-parent": {
      "href": "/is-a-child-abandoned-by-a-parent",
      "name": "Is a child abandoned by a parent?",
      "category": "Abandonment",
      "motivation": "There is a moment where Marty says his dad left them...",
      "positive": 10,
      "negative": 17
    }
  }
}
```

### `filter` — select by trigger criteria

```bash
# Keep movies that show animal abuse (≥60% of voters agree)
uv run letterboxd-cw filter watchlist-analysed.json --tags are-animals-abused --min-positive-percent 60

# Keep movies WITHOUT a confirmed dog death; split into files of 50
uv run letterboxd-cw filter watchlist-analysed.json --tags does-the-dog-die --exclude --max-entries 50
```

| Option | Default | Description |
|--------|---------|-------------|
| `--tags` | all | Only consider these triggers (repeatable or comma/space separated) |
| `--tags-exclude` | — | Consider all triggers except these |
| `--include` / `--exclude` | `include` | Keep movies that match, or that do not match |
| `--min-valuations` | `10` | Minimum yes+no votes for a trigger to count |
| `--min-positive` | — | Minimum yes votes for a trigger to count |
| `--min-positive-percent` | `51` | Minimum yes percentage for a trigger to count |
| `--soft` / `--hard` | `hard` | Soft emits filtered movies with `"excluded": true`; hard drops them |
| `--keep-filtered` / `--exclude-filtered` | `exclude-filtered` | Alias of soft/hard |
| `--max-entries` | — | Split output into files of at most N movies |

A movie *matches* when it has at least one considered trigger that passes the validity thresholds.

### `triggers` — browse or update the taxonomy

```bash
uv run letterboxd-cw triggers                       # list the whole taxonomy
uv run letterboxd-cw triggers animals neck does-a-cat-die   # filter + show descriptions
uv run letterboxd-cw triggers update                # refresh config/triggers.json from the website
```

## Global flags

| Flag | Short | Effect |
|------|-------|--------|
| `--verbose` | `-V` | Set log level to DEBUG |
| `--output-format` | `-f` | `text` (Rich) or `json` (machine-readable) |
| `--version` | `-v` | Print version and dependencies |
| `--authors` | `-A` | Print author contacts |

## Configuration

All settings are read from environment variables or a `.env` file (copy `.env.example`):

| Prefix | Controls |
|--------|----------|
| `LETTERBOXD_CW_FETCH_*` | Engine, proxies, timeout, retries, throttle, concurrency |
| `LETTERBOXD_CW_CONSOLE_*` | Rich console (theme, colors, width) |
| `LETTERBOXD_CW_LOG_*` | Log level, file rotation, JSON output |
| `LETTERBOXD_CW_CONFIG_DIR` / `_OUTPUT_DIR` / `_CACHE_*` | Paths and caching |

## Development

```bash
uv run task lint        # ruff check
uv run task fmt         # ruff format
uv run task test        # pytest (parallel, 80% coverage enforced)
uv run task test-fast   # pytest --no-cov -n auto
uv run task audit       # pip-audit
uv run pre-commit install
```

Parsers are pure functions tested against saved HTML fixtures in `tests/fixtures/` — the unit suite
never touches the network.

## Docs

```bash
uv run --group docs mkdocs serve      # live preview at http://127.0.0.1:8000
uv run --group docs mkdocs build      # build static site to site/
```

## Project structure

```
src/letterboxd_cw/
├── main.py                 # entry point
├── cli/                    # Typer app + commands (triggers, scrape, analyse, filter)
├── core/                   # models, settings, path resolution
├── scraping/               # fetcher (curl_cffi + playwright), cache, letterboxd/ddd parsers
├── services/               # scrape, analyse, filter, triggers orchestration
├── io/                     # CSV/JSON readers and writers
└── utils/                  # console, logging, output, concurrency, ...

config/triggers.json        # trigger taxonomy (created/refreshed by `triggers update`)
```

## Notes on scraping etiquette

Requests are throttled (`LETTERBOXD_CW_FETCH_MIN_DELAY`) and cached on disk so re-runs are cheap and
resumable. Use `--proxy` and a lower concurrency for large lists, and be respectful of both sites.

## Author

Igor Lashkov — rwrotson@yandex.ru
