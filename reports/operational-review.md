# Calgary 2025 request cohort: operational review

The public snapshot contains 485,719 distinct request records submitted during 2025. It shows current source status at download, not the queue as it appeared during 2025. The final source update is 27 November 2026.

## Findings

- Arrivals were highest in July:53,671 records, versus 29,812 in February. This describes observed seasonal submission volume; it does not by itself establish staffing requirements or the causes of demand.
- WRS—Cart Management has 30,667 records. Its dated Closed requests have a median closure interval of 4 calendar days and a 90th percentile of 10 days.
- Parks—Tree Concern—GIS has 16,204 records;16,065 have exact Closed status and usable closure dates. Their median is 7 days and 90th percentile 36 days. These are different services and case mixes, so these numbers are not a speed ranking.
- The source includes 4,075 duplicate-labelled statuses and 1,105 Open records with a closed date. These 5,180 records remain visible as unknown outcomes under the report contract. No structural ingestion rows were rejected in this snapshot.

## Recommended next analytical work

First, ask the source owner what duplicate labels and Open-with-closed-date combinations mean. Resolve that policy before publishing a single headline closure-rate KPI. The report already exposes the affected records and the range of possible 30-day outcomes.

Second, review within-service monthly demand and closure distributions with the responsible service owners. Obtain priority, case complexity and agreed service targets before comparing performance across different services. The current data supports descriptive cohort reporting, not causal conclusions about team efficiency.

Finally, agree source-correction and withdrawal semantics. The pipeline deliberately blocks full snapshots that omit IDs or regress versions; it will not silently manufacture a deletion history. A controlled refresh process can then make reporting repeatable without hiding uncertainty.

Source: [City of Calgary 311 Service Requests](https://data.calgary.ca/Services-and-Amenities/311-Service-Requests/iahh-g8bj). These are project-calculated summaries from attributed public data, not an official municipal performance report.
