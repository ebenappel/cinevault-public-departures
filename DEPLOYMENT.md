# Public-feed deployment status

This repository publishes only public departure reports and source status. Do not upload the local CineVault HTML file, profiles, backups, watch history, chat or keys.

Initial installation is a publishing/connection test, NOT an activated departure service. The sole candidate source is disabled. Its live HTML selectors, access rules and factual reuse conditions have not been verified. Synthetic tests do not establish live compatibility. A published empty list with an unverified source is intentional and must not be described as proof that nothing is leaving.

Before enabling a source, verify explicit Australian scope, access/reuse conditions and actual raw HTML structure, calibrate selectors against a captured current page, run tests and review results. Only then set enabled/reviewed_reuse/verified_parser to true in a separately approved commit. The collector does not bypass logins, paywalls or anti-bot blocks. It checks robots.txt; absent robots (404/410) is not itself a reuse permission. Relative headings remain quoted; exact dates and movie/TV/anime types are not guessed.

The first approved commit triggers tests and a Pages publication. Check Actions > Publish CineVault public departures. Expected feed URL after a successful deployment: https://ebenappel.github.io/cinevault-public-departures/departures.json . It is not live merely because this URL is documented. Verify actual availability and CORS from the local file before embedding it into the app.

The job runs at 02:23 and 14:23 UTC. GitHub can delay schedules or disable public-repository schedules after 60 days without activity. No provider API key is used. Hosting limits and occasional source maintenance still apply. Existing reports are recovered from the last publication before updating; non-404 recovery errors stop publishing rather than wipe data. Source failures retain old rows and expose error status/observation times.

Only site/ is deployed. README.md is not overwritten. No personal data or sample departures are published. The fixture title appears only in test code, not in the feed.
