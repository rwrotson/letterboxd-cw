# Changelog

All notable changes to this project will be documented in this file.

## 0.1.0 (2026-07-06)

First public release.

### Features

- **`scrape`** — turn a Letterboxd list URL into a `Date,Name,Year,Letterboxd URI,Original Name`
  dataset (CSV or JSON), resolving each film's year, `boxd.it` link and original-language title.
- **`analyse`** — annotate each movie with DoesTheDogDie triggers (community yes/no votes plus the
  top comment as a motivation). Title matching tolerates punctuation (colons, en-dashes) and falls
  back to a film's original-language title for foreign releases.
- **`filter`** — select movies by trigger criteria: `--tags` / `--tags-exclude`, vote/percentage
  thresholds, `--include` / `--exclude`, soft/hard emission, output splitting, JSON or CSV output
  (`--json` / `--csv`), and `--triggers keep|keep_relevant|delete` to control the emitted trigger map.
- **`triggers`** — browse the content-warning taxonomy or refresh it from the site; a taxonomy
  snapshot ships with the package, so it works out of the box.
- **Cloudflare-capable fetching** — `curl_cffi` Chrome TLS impersonation with an optional Playwright
  fallback (`AutoFetcher` escalates only on a challenge), proxy rotation, on-disk response cache with
  atomic writes, and per-worker request throttling. No API key required.
- Rich terminal output, structlog logging (console or JSON), and environment/`.env` configuration via
  Pydantic Settings.

## v0.1.1 (2026-07-06)

### Refactor

- new flow for docs deploy

## v0.1.0 (2026-07-06)

### Feat

- fully working build
- first sketch implemented
