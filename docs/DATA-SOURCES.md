# Source and provenance

**Publisher:** The City of Calgary. **Dataset:** [311 Service Requests](https://data.calgary.ca/Services-and-Amenities/311-Service-Requests/iahh-g8bj). **Official endpoint:** `https://data.calgary.ca/resource/iahh-g8bj.csv`.

This is a direct API download of publisher-generated CSV responses, not a scrape of a website or an invented dataset. The bounded selection includes every returned request with `requested_date >= 2025-01-01` and `< 2026-01-01`. The downloaded snapshot contains 485,719 rows and 485,719 distinct request IDs, in five stable-ID pages.

The exact URLs, retrieval start/end, selected fields, before/after source counts, publisher update markers, page boundaries and SHA-256 hashes are in [the manifest](../data/source-manifest.json). Each gzip file preserves the exact decoded response bytes; the manifest records both raw-response and compressed-file hashes. Gzip metadata is deterministic. CI verifies the committed snapshot and does not contact the publisher.

Ten fields are selected: request ID; requested, updated and closed dates; status; channel; service; responsible agency; community code; community name. Address, longitude and latitude are never requested.

The public source provides the most recently published state of each request, not a full historical change log. The project retains history only for revisions it actually ingests. The checked-in public data is one observed snapshot. Deliberate late arrivals, conflicting versions, removals and rollback events appear only in isolated test fixtures and are labelled as such.

## Licence

The data is governed by the [City of Calgary Open Data Terms](https://data.calgary.ca/d/Open-Data-Terms/u45n-7awa). Attribution remains in the README, report and source manifest. The MIT licence applies to original project code, not municipal data or the employer job description. This project is not endorsed by The City of Calgary or Lime.

The City's [open-data guide](https://www.calgary.ca/research/open-data/getting-started.html) describes downloading, reusing and redistributing the open datasets, subject to those terms.

## Availability and consistency

The source catalogue describes daily updates. This project does not run scheduled network polling. Refresh is an explicit CLI action, uses at least 1.1 seconds between full pages, stops on errors, and never bypasses authentication or access controls.

The API does not expose a database transaction spanning all pages. Stable keyset paging, equal before/after counts, unique IDs and an unchanged dataset update marker are the recorded extraction controls. They are not a proof against every possible concurrent change.
