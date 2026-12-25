# Source and provenance

**Publisher:** The City of Calgary. **Dataset:** [311 Service Requests](https://data.calgary.ca/Services-and-Amenities/311-Service-Requests/iahh-g8bj). **Official endpoint:** `https://data.calgary.ca/resource/iahh-g8bj.csv`.

This is a direct API download of publisher-generated CSV responses, not a scrape of a website or an invented dataset. The bounded selection includes every returned request with `requested_date >= 2025-01-01` and `< 2026-01-01`. The downloaded snapshot contains 485,719 rows and 485,719 distinct request IDs, in five stable-ID pages.

The exact URLs, retrieval start/end, selected fields, before/after source counts, publisher update markers, page boundaries and SHA-256 hashes are in [the manifest](../data/source-manifest.json). Each gzip file preserves the exact decoded response bytes; the manifest records both raw-response and compressed-file hashes. Gzip metadata is deterministic. CI verifies the committed snapshot and does not contact the publisher.

Ten fields are selected: request ID; requested, updated and closed dates; status; channel; service; responsible agency; community code; community name. Address, longitude and latitude are never requested.

The public source provides the most recently published state of each request, not a full historical change log. The project retains history only for revisions it actually ingests. The checked-in public data is one observed snapshot. Deliberate late arrivals, conflicting versions, removals and rollback events appear only in isolated test fixtures and are labelled as such.

## Licence

The data is governed by the [City of Calgary Open Data Terms](https://data.calgary.ca/d/Open-Data-Terms/u45n-7awa). Attribution remains in the README, report and source manifest. This project is not endorsed by The City of Calgary.

The City's [open-data guide](https://www.calgary.ca/research/open-data/getting-started.html) describes downloading, reusing and redistributing the open datasets, subject to those terms.

## Availability and consistency

The source catalogue describes daily updates. This project does not run scheduled network polling. Refresh is an explicit CLI action, uses at least 1.1 seconds between full pages, stops on errors, and never bypasses authentication or access controls.

The API does not expose a database transaction spanning all pages. Stable keyset paging, equal before/after counts, unique IDs and an unchanged dataset update marker are the recorded extraction controls. They are not a proof against every possible concurrent change.

## Phone queue records

`data/phones/calgary-311-calls.csv.gz` holds daily totals for the main 311 queue (`ccc_311_calgary_script`): calls offered, answered and abandoned, and the average wait of answered calls. It covers 2,626 days from 2015-09-14 to 2022-12-07; 16 days, mostly in 2017 and 2021, are missing from the source and are left missing. The City of Calgary published the original dataset under its Open Data Terms. This copy was taken from a [public analysis repository](https://github.com/SyedTauhidUllahShah/311_call_analysis) and reduced to one queue and five columns; no caller information was ever included.

## Take a number

`ticket/results.json` and `ticket/tickets.bin` are written by `python -m ticket.waiting` from the same requests. Ones marked as duplicates are left out, and the 1,105 that are open with a closing date count as open. For each morning, only requests that had come in by then are used, and one counts as finished only if its closing date had passed. "What really happened" is worked out the same way from the list as it stood on 27 November 2026. The method is from E. L. Kaplan and P. Meier, "Nonparametric Estimation from Incomplete Observations", 1958.

The page's fonts are Lobster, Work Sans and DSEG, under the SIL Open Font License, with the texts in `ticket/page`.
