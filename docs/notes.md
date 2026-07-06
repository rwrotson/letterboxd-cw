# Implementation Notes

## Getting past Cloudflare (no API key)

DoesTheDogDie is fronted by Cloudflare. Plain `curl`/`requests`/`httpx` — even with a full Chrome
header set and HTTP/2 — receive a `403 "Just a moment…"` challenge. The project therefore fetches
with [`curl_cffi`](https://github.com/lexiforest/curl_cffi), which impersonates a real Chrome
**TLS/JA3 fingerprint**; that alone is enough to be served normal HTML. An optional
[Playwright](https://playwright.dev/python/) engine is available as a fallback and is auto-selected
by `AutoFetcher` if a challenge ever slips through.

The site's own **anonymous search** (used by the search box) is `GET /search?q=…` with the header
`X-Requested-With: XMLHttpRequest`, which returns a small server-rendered results fragment. This is
what `analyse` uses to resolve a movie title+year to a `/media/{id}` page — no developer API key.

## What is parsed where

- **Letterboxd list page** — each film is `[data-target-link="/film/{slug}/"]` with the title in the
  poster `img[alt]`. Pagination is discovered from `/page/N/` links.
- **Letterboxd film page** — `meta[property="og:title"]` gives `"Name (Year)"`, and a `boxd.it/…`
  short link is present. Year and the short URI only exist here, so scraping fetches one film page
  per film (concurrent + cached).
- **DDD media page** — `div.topicRowContainer` → trigger name/href, `div.yes/.no div.count` → vote
  counts, `.commentsContainer .comment .commentText` → the top comment used as `motivation` (the
  nested `div.tools`/`span.author` block is stripped so the commenter's username isn't appended).
- **DDD triggers page** — `div.tr-superCategoryGroup` (`.tr-superCategoryName`) → `h3` category →
  `div.topicSearchResult` (name, `data-haystack` = keywords, `.description`, `a.tr-browseLink`).

Parsers are pure `(html) -> models` functions, unit-tested against fixtures in `tests/fixtures/`.

## Caching and politeness

Every fetched URL is cached on disk (`LETTERBOXD_CW_CACHE_*`) with atomic writes, so large scrapes
are cheap to re-run and resume after interruption. Each of the `LETTERBOXD_CW_FETCH_CONCURRENCY`
workers throttles itself independently by `LETTERBOXD_CW_FETCH_MIN_DELAY` (per-worker, so aggregate
throughput scales with the pool size). Proxies can be supplied via `LETTERBOXD_CW_FETCH_PROXY`
(comma-separated) or `LETTERBOXD_CW_FETCH_PROXY_FILE` for rotation.

## Runtime metadata

`src/letterboxd_cw/utils/meta.py` reads the installed distribution's name/version/dependencies via
`importlib.metadata`. For editable installs, it scans `direct_url.json` to map the `letterboxd_cw`
package back to the `letterboxd-cw` distribution.

## Logging

structlog is bridged through stdlib logging. Console output uses `ConsoleRenderer` by default and
switches to JSON when `LETTERBOXD_CW_LOG_USE_JSON_FORMATTER=true`; file output is always JSON.
Progress bars are written to a **stderr** console so `--output-format json` on stdout stays clean.
