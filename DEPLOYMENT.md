# Deployment and operations

This repository publishes only public departure reports and source status for Australia. Never upload the local CineVault HTML file, profiles, backups, watch history, chat or keys.

Feed URL: https://ebenappel.github.io/cinevault-public-departures/departures.json

## Live sources (see sources.json)

| Source id | Service | Where the data comes from | Dates |
|---|---|---|---|
| prime-au-leaving-soon | Prime Video | leaving-soon.sree.io (HTML page) | Relative ("in N days") or undated, quoted as reported |
| netflix-au-isitonnetflix | Netflix | isitonnetflix.com (HTML page, Australia rows only) | Exact; coverage is partial |
| motn-hbo-au | HBO Max | Movie of the Night, Streaming Availability API | Exact (last day, Sydney date) |
| motn-paramount-au | Paramount+ | Movie of the Night, Streaming Availability API | Exact (last day, Sydney date) |

No source exists for Binge. The Movie of the Night API returned no expiring titles for Disney+ and Stan when checked on 2026-11-28, so an empty list for them does not mean nothing is leaving.

## Movie of the Night API

- The key is the repository secret MOTN_API_KEY. It is passed only to the collection step of the publish workflow and is sent only to api.movieofthenight.com. Never commit it or paste it into a file.
- The free plan allows 1,000 requests a month. Each source makes about one request a day, plus extra pages (at most 4) when a service has more than 25 expiring titles. The source note in the feed shows the quota used.
- Attribution is required wherever the data is shown. The wording is: "Streaming availability information is provided by Streaming Availability API by Movie of the Night", with a link to https://www.movieofthenight.com/about/api . The CineVault app (v40 onward) shows it in Feed health, title details, calendar exports and About. Keep this if you change the app or add another consumer of the feed.
- Terms can change. Recheck them if the service changes its plan or terms.

## Schedule and publishing

The publish workflow runs at 02:23 and 14:23 UTC, and on any push that changes the collector, tests, sources or workflow. Tests run first; if they fail, nothing is published. Sources with min_interval_hours are fetched at most about once a day.

GitHub disables scheduled workflows in a public repository after 60 days without repository activity. To prevent this, the workflow keepalive.yml runs at 03:41 UTC on the 1st of each month. If the latest commit is 20 days old or more, it adds one empty commit to main; otherwise it does nothing. It uses no secrets and does not start the publish workflow. You can run it by hand from the Actions tab (tick "force" to make the commit even when the last commit is recent).

GitHub's own wording is only "repository activity", and a commit is the most dependable way to count as that. If the feed ever stops updating (the app marks a feed older than 36 hours as stale), check the Actions tab: confirm the keep-alive has been running, and re-enable the publish workflow if it shows as disabled.

## Failure handling

A failing source keeps its previous reports and shows an error status with its last good check time. A source that returns far fewer rows than before is refused as a suspected breakage. An unreadable previous feed stops publishing rather than wiping data. The collector does not bypass logins, paywalls or anti-bot blocks and checks robots.txt for scraped pages.

## Adding or enabling a source

1. Confirm explicit Australian scope and the access and reuse terms.
2. For a scraped page, calibrate selectors against a captured current page. For an API, run a coverage check without publishing.
3. Add the entry to sources.json disabled, with tests, and push.
4. After review, set enabled, reviewed_reuse and verified_parser to true in a separate commit, then check the source status in the feed after the next run.

## Other folders

diagnostics/ holds past coverage records (counts, service ids and date ranges only; no titles and no keys). Only site/ is deployed. No personal data or sample departures are published.
