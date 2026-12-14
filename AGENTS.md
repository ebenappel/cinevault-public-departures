# AGENTS.md — CineVault Public Departures (`ebenappel/cinevault-public-departures`)

## Overview
Automated collector and GitHub Pages publisher for titles leaving **Australian** streaming services. Publishes a single static JSON feed at:
`https://ebenappel.github.io/cinevault-public-departures/departures.json`

### Related Repositories
- `ebenappel/cinevault`: Primary consumer (`P27_DEFAULT_URL` in `cinevault/index.html`). Validates `schema: 1`, `country: "AU"`, ≤ 5,000 items, ≤ 100 sources, `redirect: 'error'`, 6 MB cap, and treats feeds older than 36 hours as stale.

### Privacy Boundary
This repository is **strictly public**. Never put personal CineVault HTML, family profiles, backups, watch history, chat data, or API keys in code, diagnostics, commits, or published artifacts.

## Tech Stack & Layout
- **Runtime**: Python **3.12** (CI uses `3.12`).
- **Dependencies**: Single pinned dependency in `requirements.txt` (`beautifulsoup4==4.14.2`); everything else uses Python stdlib (`urllib`, `zoneinfo`, `unittest`, etc.).
- **Files**:
  - `collect.py`: Main collector, allowlisted HTTPS fetcher (`ALLOWED`), `robots.txt` checker, HTML parsers (`parse_rows`, `parse_ids`, fallback), throttling/freshness/mass-drop guards, expiry pruning, and `site/` static generator (`departures.json`, `.nojekyll`, `index.html`).
  - `motn.py`: Movie of the Night Streaming Availability API v4 client (`https://api.movieofthenight.com/v4/changes`), pagination, ±60-day Sydney date validation, deep-link host validation, and error-body redaction.
  - `sources.json`: Declarative source registry (currently 4 live AU sources: `prime-au-leaving-soon`, `netflix-au-isitonnetflix`, `motn-hbo-au`, `motn-paramount-au`) with safety flags, selectors, intervals, and attribution credits.
  - `tests/`: Unit test suites (`test_collector.py`, `test_motn.py`, `test_netflix.py`).
  - `diagnostics/`: Historical coverage/structure check JSONs (counts only; never deployed).
  - `.github/workflows/departures.yml`: Runs tests, executes `collect.py`, and deploys `site/` to GitHub Pages.
  - `.github/workflows/keepalive.yml`: Monthly empty commit (if latest commit is ≥ 20 days old) to keep scheduled workflows active without triggering `departures.yml`.
  - `DEPLOYMENT.md`, `README.md`: Source onboarding rules, attribution requirements, and operational docs.

## Commands
There is no build, linter, formatter, or typechecker configured.

```bash
# Install the single pinned dependency (required before running tests or collect.py)
pip install -r requirements.txt

# Run all unit tests (exact CI command; gates deployment)
python -m unittest discover -s tests -v

# Run collector locally (fetches live previous feed + enabled sources, writes to site/)
MOTN_API_KEY=... python collect.py
```

## CI / Workflows & Secrets
- **`departures.yml`**:
  - Runs on `push` to `main` touching `.github/workflows/departures.yml`, `collect.py`, `motn.py`, `requirements.txt`, `sources.json`, or `tests/**`; on `workflow_dispatch`; and twice daily at `02:23` and `14:23 UTC` (`cron: '23 2,14 * * *'`).
  - Must pass `python -m unittest discover -s tests -v` before running `collect.py` and deploying `site/` to `github-pages`.
- **Secrets**:
  - `MOTN_API_KEY`: Passed only to `collect.py` and sent only in the `X-API-Key` header to `https://api.movieofthenight.com/v4/changes`. Free plan is 1,000 requests/month; quota headers (`x-quota-used`, `x-quota-granted`) are surfaced in the source `note`.

## Feed Schema (`site/departures.json`)
Top-level keys: `schema` (`1`), `country` (`"AU"`), `generatedAt` (ISO-8601 UTC), `coverage`, `sources[]`, `items[]` (capped at 5,000).
- Each source: `{ id, name, url, status ("ok"|"error"|"unverified"), checkedAt, note }`.
- Each item: `{ title, year, type ("movie"|"tv"|"unknown"), service, scope, dateKind ("exact"|"relative"|"unknown"), date ("YYYY-MM-DD"|null), reportedText, sourceId, sourceUrl, observedAt }` plus optional `relativeDays` and `serviceUrl`.

## Conventions & Critical Invariants
1. **Three-flag activation gate**: A source in `sources.json` must NEVER make network requests unless `enabled`, `reviewed_reuse`, and `verified_parser` are all strictly `true`. Otherwise it stays `status: "unverified"` and preserves prior items.
2. **Two-commit source onboarding** (see `DEPLOYMENT.md`): Commit 1 adds the source disabled with parser logic and unit tests; Commit 2 (after review) flips the three flags to `true`.
3. **Strict network & robots safety**:
   - `collect.read()` only allows HTTPS URLs whose host is in `ALLOWED` with no query string, fragment, port, or credentials, disables redirects (`NoRedirect`), and enforces a 3 MB response cap. Adding a scraped host requires updating `ALLOWED` (and `SERVICE_HOSTS` for deep links).
   - `robots(url)` must pass and must not have `Crawl-delay > 0`.
4. **Never wipe feed data on failure**:
   - Failing sources keep their previous items, set `status: "error"`, and retain their prior `checkedAt`.
   - Mass-drop protection refuses updates where `len(old) >= 10` and `len(rows) < 0.4 * len(old)`.
   - An unreadable prior live feed (HTTP status other than 404) must abort `main()` rather than publish an empty feed.
5. **Secret hygiene**: `motn.py` strips upstream HTTP error bodies (raising `'API error HTTP ' + str(e.code)`) so `MOTN_API_KEY` can never leak into `departures.json` or logs. Preserve this behavior.
6. **Timezone & throttling**:
   - All expiry pruning and MOTN date conversions use `ZoneInfo('Australia/Sydney')`.
   - `min_interval_hours` (e.g., `20` on Netflix and MOTN) prevents redundant scrapes across the twice-daily cron, while still retrying immediately after an `'error'` status.
7. **Attribution**: Preserve required credits in `sources.json` and `site/index.html` (Movie of the Night API attribution + link; Is It On Netflix / JustWatch via TMDB credit).
8. **Code style**: `collect.py`, `motn.py`, and `tests/*.py` use compact 1-space indentation and semicolon-joined lines. Keep existing function signatures and test imports compatible.
9. **Never commit `site/`**: Generated at runtime and deployed via Pages artifact (note: there is no `.gitignore`, so clean up `site/` after local runs).
