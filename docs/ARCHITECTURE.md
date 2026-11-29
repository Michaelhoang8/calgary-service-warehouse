# Architecture and decisions

## Data path

Official Socrata CSV responses → immutable compressed pages → accepted manifest → Python/DuckDB bronze transaction → dbt staging, dimensions and incremental fact → service-month/community marts → portable JSON/CSV/browser review.

The UI graph reads `warehouse/target/manifest.json` during export. It draws only the actual model dependencies, and links each node to its SQL/source definition. Audit tables appear as separate source relations because they are operational evidence, not dependencies of the analytical fact.

## Grains

| Relation | Grain | Key |
|---|---|---|
| `bronze.batches` | One exact ordered set of decompressed response hashes | SHA-256 batch ID |
| `bronze.versions` | One accepted published update per request | Request ID + source update timestamp |
| `bronze.current_requests` | Latest accepted source version of a request | Request ID |
| `bronze.quarantine` | Rejected source row within a delta batch | Batch ID + row position |
| `dim_service` | One published service-name/responsible-agency pair | Hash of the pair's structured representation |
| `dim_community` | One community code; latest deterministic label | Published code or explicit UNKNOWN |
| `fct_requests` | One current request | Request ID |
| `mart_service_month` | Service/agency pair × submission month | Service key + month |
| `mart_community` | One community code | Community code |

## Two clocks

The source `updated_date` determines which version is current. The ingestion sequence identifies when an accepted version arrived. They are not interchangeable: a late request can carry an old source timestamp and must still reach the fact.

The report-as-of clock is separate again. The model receives the accepted snapshot retrieval time as a dbt variable. An unchanged Open row ages at each accepted snapshot, even when content replay makes ingestion a no-op. The integration test advances this clock while leaving the source row unchanged.

Publisher timestamps are floating timestamps. This project preserves their supplied calendar dates and computes date differences; it does not invent UTC offsets or claim hour-level response times.

## Transactions and publication

Refresh retains fetched pages in a staging buffer, validates keyset order, unique IDs, before/after source count and unchanged dataset update marker, then writes content-addressed gzip pages. Existing files are never overwritten with different bytes. The manifest is replaced atomically on the same filesystem after all checks pass. An interrupted refresh leaves the previous accepted snapshot untouched; unreferenced immutable pages can remain if interruption occurs immediately before manifest replacement.

Ingestion first freezes the exact decompressed bytes whose hashes identify the batch. A transaction then records accepted revisions, quarantine, latest state and batch control totals. Injecting a failure immediately before commit rolls all those changes back. A full-snapshot build rejects any malformed/conflicting rows, missing prior IDs or regressed versions; it does not publish partial or silently stale results. The additive delta path exists for isolated, explicit tests and future controlled integrations.

The source update timestamp is only day-granular in this snapshot. Different values on the same source timestamp are ambiguous, so the pipeline rejects them instead of choosing the latest arriving file. Production handling would require an agreed revision policy or a better version key from the publisher.

## Incremental models

`fct_requests` uses dbt's DuckDB `delete+insert` strategy and unique request key. Its filter selects current rows with an ingestion sequence above the fact watermark. A newer revision replaces the original row; an older source revision enters history but does not regress current state. A full rebuild derives the same fact from current state. The tests compare ordered fact and mart fingerprints after real dbt runs.

When transformation logic changes, use `python -m pipeline build --full-refresh` so older materialized rows receive the new logic. Source-schema changes fail explicitly rather than adding unreviewed columns.

## Deliberate choices

- DuckDB keeps the entire project reproducible without cloud credentials or a database service. This is a single-writer local warehouse, not distributed ingestion.
- No address or precise coordinates are downloaded; community-level reporting answers the intended questions.
- Source duplicate-labelled requests stay visible under their unique request IDs. They are not deduplicated into an inferred underlying incident.
- Community labels use a deterministic latest source label; this is not an SCD 2 community-history claim.
- Operational timing is recorded for one real local build. It is not represented as a cloud benchmark or generalized throughput guarantee.
- No Airflow stub is included. CI and a documented CLI execute the actual sequence; orchestration infrastructure would be a separate deployment decision.

Source timestamps are compared with the snapshot cutoff at calendar-date granularity. An hour later on the same displayed date is not called a future event because the source timezone is unestablished. The common report clock likewise uses calendar dates.
