# Explaining the project conversationally

## Thirty seconds

“I wanted to demonstrate analytics engineering beyond a dashboard, so I used Calgary's public 311 data to build a small warehouse. It contains the complete 2025 submission cohort:485,719 requests. Python loads versioned records into DuckDB, and dbt creates the fact, dimensions and monthly reporting models. The main engineering work is making refreshes safe: replaying the same source does nothing, late arrivals aren't missed, conflicting revisions stop publication, and the metrics keep unknown outcomes visible.”

This is independent AI-assisted portfolio work. Review the code and tests before using this explanation. Do not describe it as paid work for Lime or Calgary, or as unassisted authorship of every generated file.

## Where did the data come from?

“The City of Calgary has an official Socrata endpoint that returns CSV. I downloaded every request submitted in 2025, in five pages ordered by unique request ID. It's not scraped HTML or synthetic data. I left out addresses and coordinates because I only needed service and community reporting. The repository includes the exact query URLs, the source's before-and-after counts, update markers and hashes of every response.”

## What makes it more than a report?

“The ingestion layer has a version ledger and a current-state table. Source update time decides which revision is current, but arrival sequence drives the dbt incremental model. Those are different clocks. If an old request arrives late, a filter on the maximum source timestamp would miss it. The test inserts that case, runs actual dbt builds and compares the result with a full refresh.”

## A bug you can explain

“An early refresh implementation could overwrite a page before it knew the whole download was complete. If page three failed, the old manifest could point at partly replaced data. The final version stages the download, validates every page, stores immutable content-addressed files and swaps the manifest atomically. The test deliberately interrupts the second page and checks that the prior accepted files and manifest haven't changed.”

## A real source-quality issue

“There are 4,075 records labelled Duplicate (Open) or Duplicate (Closed), and 1,105 Open records also have a closed date. I don't know whether those represent linked tickets, reopened work or a source-export convention. I preserve them, show their counts and exclude ambiguous outcomes from the 30-day denominator. The interface shows both the rate among known outcomes and bounds across all requests, so the unknown rows can't quietly make the number look better.”

## Why not just calculate average response time?

“The source dates are day-granular and don't establish a timezone. I calculate calendar days for dated Closed records, not hourly response time. I show a median and 90th percentile because long tails matter, but those summaries describe closed cases only. There are also different kinds of work in different services. Without priority, complexity and service targets, ranking teams by speed would be misleading.”

## Why did you separate the report clock?

“A request can stay Open while its source row never changes. If I calculate age from when that row was first ingested, it never gets older. Every report instead uses the accepted snapshot's common calendar-date cutoff. I tested the same unchanged Open row before and after 30 days. I also keep closures beyond that reporting date out of the known-outcome count.”

## What happens when an ID disappears?

“This source is a full snapshot, but the ledger accepts additive versions. I don't silently keep a deleted record or guess that it's a valid tombstone. A full-snapshot refresh checks the incoming IDs against current state and stops if an ID disappears or a source version goes backwards. After understanding the change, an operator can deliberately build a new baseline in a separate database and review the differences.”

## Why DuckDB and dbt?

“DuckDB lets someone reproduce the full project locally without cloud credentials, and dbt makes the models, dependencies and contracts inspectable. The warehouse runs six real models and eighteen data tests. I used the actual manifest to render the dependency graph. I didn't add fake Airflow or Snowflake integrations just to list more tools.”

## What would production need?

“I'd agree deletion and correction policies with the source owner, define expected refresh windows, add an orchestrator and access controls, and design atomic warehouse/report promotion. I'd also establish a stronger extraction consistency contract because this public API doesn't offer a transaction across all pages. The current project is a single-writer local warehouse with a tested CLI and CI, not production cloud operations.”

## Relation to the job

“Lime's senior analytics-engineer posting emphasizes contracts, idempotency, late arrivals, reconciliation and governed metrics. I used those as technical requirements. My data is municipal operations, so I wouldn't claim experience with their financial systems, NetSuite or general-ledger reconciliation from this project. It's a stretch-role reference and a way to demonstrate the relevant engineering foundations.”

## A defensible résumé entry

Built an AI-assisted analytics-engineering portfolio using 485,719 official Calgary 311 records, Python, DuckDB and dbt. Implemented revision-aware ingestion, safe snapshot publication, incremental models, reconciliation contracts and explicit unknown-outcome metrics; verified replay/recovery behaviour and full-refresh equivalence with automated tests and a documented review interface.
