# Calgary service warehouse

A revision-aware analytics warehouse for **485,719 real Calgary 311 requests submitted in 2025**. Python ingests attributed public snapshots into DuckDB; actual dbt models turn accepted records into governed service-cohort metrics. The review interface exposes the numbers, their denominators, model dependencies and failure-recovery evidence.

![Operations review](docs/screenshots/operations.png)

## Review the work

- [Recorded walkthrough](docs/recordings/walkthrough.mp4) and [eight screenshots](docs/SCREENSHOTS.md).
- [Monthly analytical CSV](reports/service-month.csv), [stakeholder brief](reports/operational-review.md) and [metric contract](docs/METRICS.md).
- [Architecture and decisions](docs/ARCHITECTURE.md), [source manifest](data/source-manifest.json) and [source/licence notes](docs/DATA-SOURCES.md).
- [Conversational interview guide](docs/INTERVIEW.md).

Open `web/index.html` directly after downloading the repository, or start the loopback server below. All review data is bundled; there are no browser API calls. GitHub's file viewer does not execute the HTML.

## The job behind the project

[Lime — Senior Analytics Engineer, Canada remote](https://jobs.ashbyhq.com/lime/cf526bc5-f95d-43d9-b7d7-3861bbba0395), verified on 29 November 2026 through the employer's live recruiting page. [Dated source record](docs/job-source.json).

This is a **senior stretch-role technical reference**: the posting asks for 5+ years. The project demonstrates warehouse reliability, SQL/dbt modeling and metric governance; it does not claim that a portfolio replaces that experience. It uses municipal operations data, not Lime finance data, and does not implement NetSuite, a general ledger or Snowflake.

| Responsibility in the posting | Concrete implementation |
|---|---|
| Reliable ingestion and reprocessing | Immutable hashed source pages, atomic manifest publication, frozen input bytes and a transactional revision ledger |
| Late arrivals and idempotency | Arrival-sequence incremental watermark; old source revisions retained without regressing current state |
| Reconciliation and data contracts | Source-to-fact and fact-to-mart control totals, unique grain, relationships and outcome-denominator tests |
| Governed models and lineage | Six executed dbt models; UI dependencies read from the generated dbt manifest |
| Monitoring and CI | Twenty-one Python tests, eighteen dbt tests, fixture replay/full-refresh comparisons and real-browser acceptance checks |

## What makes the pipeline substantive

1. A bounded refresh downloads the complete 2025 cohort in stable-ID pages. Before/after counts, unique IDs and the publisher's update marker must reconcile. Address and precise coordinates are never requested.
2. Downloaded pages are staged until validation completes. Content-addressed files are immutable; an atomic manifest replacement is the snapshot commit point. A failed download cannot corrupt the accepted snapshot.
3. Ingestion hashes and parses the same frozen bytes. Request revisions, current state, quarantine and batch control totals commit together. Exact replay is a no-op.
4. Source update time selects the current version. Arrival sequence controls the incremental fact, so an old-timestamp late request still enters the model. Equal-timestamp conflicting values require review.
5. Full snapshots fail closed when IDs disappear, versions regress or rows are rejected. Deletion semantics are not guessed. Small delta fixtures exercise these boundaries separately from public-data ingestion.
6. All rows use a common report-as-of clock for 30-day maturity. Missing or contradictory outcomes stay unknown; duration is never substituted with zero.
7. Both the isolated revision experiment and the entire public cohort produce identical incremental/full-refresh fact and mart fingerprints.

## Observed source issues

The committed snapshot contains **471,251 Closed**, **10,393 Open**, **3,569 Duplicate (Closed)** and **506 Duplicate (Open)** records. The 4,075 duplicate-labelled statuses are retained as distinct published request IDs; they are not ingestion duplicates. Another 1,105 Open records have a closed date. Together, **5,180 records have an unknown outcome under the stated metric contract**.

All 485,719 rows pass the structural ingestion policy. No real source rows were quarantined in this snapshot. Invalid-date, source-conflict, deletion and rollback cases are explicitly labelled test fixtures.

![Data-quality review](docs/screenshots/data-quality.png)

## Run locally

Use Python 3.13 and a virtual environment. The source snapshot is committed as compressed, attributed CSV pages. Building and testing do not require network access once dependencies are installed.

```sh
python -m venv .venv
# Activate .venv for your shell, then:
python -m pip install -r requirements.txt
python -m pipeline build
python -m pipeline serve --port 8781
```

Open <http://127.0.0.1:8781/web/>. The generated DuckDB file stays in ignored `runtime/`.

To deliberately retrieve a new source snapshot, run `python -m pipeline refresh`, review the manifest, then build. If a full snapshot deletes an ID, regresses a version or violates ingestion policy, the build stops and the previous warehouse/report remains available. See [the runbook](docs/RUNBOOK.md).

## Verify

```sh
python -m unittest discover -s tests -v
python scripts/verify_warehouse.py
python scripts/verify_public.py
```

- **21 Python tests:** replay, conflicting revisions, rollback, schema drift, snapshot deletion, source regression, future dates, input immutability and interrupted refresh.
- **18 dbt tests:** source/fact keys, relationships, valid metrics, nonnegative durations and reconciled totals.
- **16 integration checks:** actual incremental dbt builds, unchanged-open-row aging, late arrivals, revision history, unknown outcomes and full-refresh equality.
- **17 browser checks:** URL filters, filtered CSV export, denominator details, actual lineage, mobile layout and absence of JavaScript errors.
- [Full public-cohort rebuild evidence](reports/public-rebuild-validation.json), [fixture evidence](reports/recovery-validation.json), [dbt results](reports/dbt-validation.json) and [browser evidence](tests/browser-validation.json).

Browser checks use Python Playwright and an installed Edge browser locally. Run `python scripts/capture_review.py --no-record`; use `--browser chromium` after `python -m playwright install chromium` for Chromium. Omitting `--no-record` captures screenshots and an automated recording and requires `ffmpeg`. CI pins Ubuntu 24.04 for the chosen Playwright version, builds the whole committed cohort and runs browser tests.

![Actual dbt model dependencies](docs/screenshots/model-lineage.png)

## Scope

This is a reproducible local analytics system, not a deployed City service. The source is a current-state snapshot of requests submitted in 2025; it cannot reconstruct historical queue size, staffing, costs or every intermediate status transition. Calendar-day closure summaries are conditional on dated closures, and 30 days is an analytical threshold, not a City SLA. Service complexity and standardized service targets are unavailable, so cross-service speed rankings would be unsupported.

The public API does not provide a transactional extraction snapshot. Equal counts and an unchanged dataset update marker reduce, but cannot eliminate, concurrent-source revision risk. The local warehouse deliberately favors explicit review over automatic resolution of ambiguous changes.

Original code: [MIT](LICENSE). City data retains the [City of Calgary Open Data Terms](https://data.calgary.ca/d/Open-Data-Terms/u45n-7awa). Independent, AI-assisted portfolio work; no employer or municipal affiliation, private data or claimed production impact. Recordings show actual automated interactions, not manual development footage.
