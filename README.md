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

Output columns: `Date,Name,Year,Letterboxd URI,Original Name` (Date is the scrape date). Year, the
`boxd.it` short link, and the original-language title (for foreign films) come from each film page,
so scraping fetches one page per film (cached and concurrent). `Original Name` is used later by
`analyse` as a search fallback when a film is indexed on DoesTheDogDie under its original title.

### `analyse` — attach content warnings

```bash
uv run letterboxd-cw analyse ./data/watchlist.csv
uv run letterboxd-cw analyse https://letterboxd.com/official/list/letterboxds-top-500-films/
```

Accepts a CSV/JSON file (with at least `Name`, ideally `Date,Name,Year,Letterboxd URI,Original Name`)
**or** a Letterboxd list URL (which is scraped first). Produces a JSON list where each movie gains a
`doesthedogdie_uri` and a `triggers` map:

```json
{
  "date": "2025-10-10",
  "name": "Marty Supreme",
  "year": 2025,
  "letterboxd_uri": "https://boxd.it/Off0",
  "original_name": null,
  "doesthedogdie_uri": "https://www.doesthedogdie.com/media/1088466",
  "triggers": {
    "/is-a-child-abandoned-by-a-parent": {
      "href": "/is-a-child-abandoned-by-a-parent",
      "name": "Is a child abandoned by a parent?",
      "category": "abandonment",
      "motivation": "There is a moment where Marty says his dad left them...",
      "positive": 10,
      "negative": 17
    }
  }
}
```

Title matching normalises punctuation (a colon or en-dash won't break the search), and foreign-language
films fall back to their `original_name` — so e.g. *Yura Was Here* resolves via its Russian title.

### `filter` — select by trigger criteria

```bash
# Keep movies that show animal abuse (≥60% of voters agree)
uv run letterboxd-cw filter watchlist-analysed.json --tags are-animals-abused --min-positive-percent 60

# Consider several triggers at once (comma-separated — no spaces)
uv run letterboxd-cw filter watchlist-analysed.json \
  --tags are-animals-abused,is-there-dog-fighting --min-valuations 2

# Keep movies WITHOUT confirmed animal abuse; split into files of 50
uv run letterboxd-cw filter watchlist-analysed.json --tags are-animals-abused --exclude --max-entries 50

# Emit a flat CSV (triggers omitted)
uv run letterboxd-cw filter watchlist-analysed.json --tags are-animals-abused --csv
```

| Option | Default | Description |
|--------|---------|-------------|
| `--tags` | all | Only consider these triggers. **Comma-separate** multiple (`--tags a,b,c`) or repeat the flag; spaces need quoting |
| `--tags-exclude` | — | Consider all triggers except these (comma-separated or repeated) |
| `--include` / `--exclude` | `include` | Keep movies that match, or that do not match |
| `--min-valuations` | `10` | Minimum yes+no votes for a trigger to count |
| `--min-positive` | — | Minimum yes votes for a trigger to count |
| `--min-positive-percent` | `51` | Minimum yes percentage for a trigger to count |
| `--triggers` | `keep_relevant` | Triggers kept in output: `keep` (all), `keep_relevant` (only `--tags` / non-`--tags-exclude`), or `delete` (none) |
| `--json` / `--csv` | `json` | Output format. CSV is flat (movie columns only) and omits the `triggers` map |
| `--soft` / `--hard` | `hard` | Soft emits filtered movies with `"excluded": true`; hard drops them |
| `--keep-filtered` / `--exclude-filtered` | `exclude-filtered` | Alias of soft/hard |
| `--max-entries` | — | Split output into files of at most N movies |

A movie *matches* when it has at least one considered trigger that passes the validity thresholds.
To pass several triggers in one flag, **comma-separate** them (`--tags a,b,c`) — a bare
`--tags a b c` leaves `b c` as stray arguments (the command prints a hint if you do).

### `triggers` — browse or update the taxonomy

```bash
uv run letterboxd-cw triggers                       # list the whole taxonomy
uv run letterboxd-cw triggers animals neck does-a-cat-die   # filter + show descriptions
uv run letterboxd-cw triggers update                # refresh the taxonomy from the website
```

A taxonomy snapshot ships **inside the package**, so `triggers`/`analyse` work out of the box.
`triggers update` scrapes the live site and saves the refreshed copy to your user config directory
(via `platformdirs`), which then takes precedence over the bundled one.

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

`CONFIG_DIR` (where `triggers update` writes) and `CACHE_DIR` default to per-user platform
directories (`platformdirs`), so the CLI works from any working directory. `OUTPUT_DIR` defaults to
`./output` relative to where you run the command. All are overridable via the env vars above or
`--output-path`.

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
├── services/               # scrape.py, analyse.py, filter.py, triggers.py orchestration
├── io/                     # CSV/JSON readers and writers
├── data/triggers.json      # bundled trigger taxonomy (fallback; `triggers update` writes a user copy)
└── utils/                  # console, logging, output, concurrency, ...
```

## Notes on scraping etiquette

Requests are throttled (`LETTERBOXD_CW_FETCH_MIN_DELAY`) and cached on disk so re-runs are cheap and
resumable. Use `--proxy` and a lower concurrency for large lists, and be respectful of both sites.

## Author

Igor Lashkov — rwrotson@yandex.ru
