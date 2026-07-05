# API Reference

Auto-generated from source docstrings. Each page corresponds to a module in `src/letterboxd_cw/`.

| Module | Purpose |
|--------|---------|
| `letterboxd_cw.main` | Entry point — wires logging, console, and CLI app |
| `letterboxd_cw.cli.app` | Root Typer app; registers commands and global options |
| `letterboxd_cw.cli.commands.scrape` | `scrape` command — Letterboxd list → dataset |
| `letterboxd_cw.cli.commands.analyse` | `analyse` command — attach DDD triggers |
| `letterboxd_cw.cli.commands.filter` | `filter` command — select movies by criteria |
| `letterboxd_cw.cli.commands.triggers` | `triggers` command — browse/update the taxonomy |
| `letterboxd_cw.core.models` | Pydantic models (MovieRecord, TriggerStat, AnalysedMovie, TriggerDef) |
| `letterboxd_cw.core.settings` | FetcherConfig, PathsConfig |
| `letterboxd_cw.core.paths` | Config/output/cache/triggers-file resolution |
| `letterboxd_cw.scraping.fetcher` | Fetcher protocol; curl_cffi + Playwright engines |
| `letterboxd_cw.scraping.cache` | On-disk response cache |
| `letterboxd_cw.scraping.letterboxd` | Letterboxd list/film parsers |
| `letterboxd_cw.scraping.doesthedogdie` | DDD search/media/taxonomy parsers |
| `letterboxd_cw.services.scrape_service` | Scrape orchestration |
| `letterboxd_cw.services.analyse_service` | Analyse orchestration + matching |
| `letterboxd_cw.services.filter_service` | Pure filtering logic |
| `letterboxd_cw.services.triggers_service` | Taxonomy load/group/query/update |
| `letterboxd_cw.io.readers` | CSV/JSON readers |
| `letterboxd_cw.io.writers` | CSV/JSON writers, naming, splitting |
| `letterboxd_cw.utils.concurrency` | Order-preserving concurrent map |
