# Refresh and recovery runbook

## Normal refresh

1. Start from a clean working tree and preserve the prior accepted manifest.
2. Run `python -m pipeline refresh`. The pipeline stages source pages, validates boundaries/counts and atomically publishes the manifest.
3. Review source-manifest changes: cohort predicate, fields, expected count, source-update marker and hashes.
4. Run `python -m pipeline build`. This uses full-snapshot semantics. It does not silently delete or roll back prior source records.
5. Run the test and public-rebuild commands from the README. Inspect the quality view, source-to-fact control totals and changed report before committing.

## Download interruption or publisher changes during extraction

The accepted manifest and referenced files remain unchanged. Investigate the reported error; retry deliberately after the source stabilizes. Do not overwrite an immutable page or manually alter its checksum. Unreferenced new pages from an interruption immediately before manifest replacement do not participate in builds.

## Missing source IDs, regressed versions or rejected full-snapshot rows

The build stops and rolls back ingestion. The previously generated report remains intact. Compare the proposed snapshot with the prior committed manifest and source rows. Determine whether this is a source correction, withdrawal, changed selection, malformed export or incomplete extraction.

There is intentionally no automatic deletion policy. Once the source change is understood and a new reporting universe is explicitly approved, rebuild into a **new** database using `python -m pipeline build --database runtime/reviewed-replacement.duckdb --full-refresh`; review the difference before replacing production-like artifacts. Keep the old database and evidence for reconciliation. This creates a new baseline, not fictitious tombstone history.

## Equal timestamp, different content

The source's day-granular update field cannot order two conflicting versions on the same date. Delta ingestion quarantines the incoming conflict; full-snapshot publication fails. Escalate to a documented correction decision. Never use arrival order to invent source truth.

## Code/model changes

Incremental watermarks track source arrivals, not code revisions. After changing derived fact logic, use `--full-refresh` and compare fingerprints. Schema drift fails by design. Update metric documentation and downstream consumers together.

## Local processes

The review server binds to 127.0.0.1 only. Stop it with Ctrl+C. Browser capture scripts own and terminate their temporary servers. No cloud scheduler, paid service or external notification is configured.
