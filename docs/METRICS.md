# Metric contract

The universe is public request records **submitted during 2025**, as seen in the accepted download. It is not all current Calgary work, all contacts with 311, distinct underlying incidents or a historical status snapshot.

| Metric | Definition | Important boundary |
|---|---|---|
| Requests | Count of accepted distinct request IDs | Duplicate-labelled statuses still have distinct IDs |
| Open at snapshot | Exact published status `Open` | Excludes `Duplicate (Open)`; cohort only |
| Closed at snapshot | Exact status `Closed` | Excludes `Duplicate (Closed)` |
| Dated closure duration | Calendar-date difference, requested to closed, for exact `Closed` with a valid date | Conditional on dated closures; not an elapsed-hours SLA |
| Known 30-day outcome | Usable dated Closed record, or usable Open record at least 30 days old at common report-as-of | Missing/contradictory/unmapped outcomes remain unknown |
| Closed within 30 days | Known outcome with closure duration≤30 calendar days | Includes day 0 and day 30; no City target is asserted |
| Observed 30-day percentage | Closed within 30 days / known 30-day outcomes | Different from percentage of all requests |
| Lower bound over all requests | Closed within 30 days / all requests | Treats every unknown as outside the threshold |
| Upper bound over all requests | (Closed within 30 days + unknown) / all requests | Treats every unknown as inside the threshold |

The lower/upper interval is a missing-outcome bound, **not a statistical confidence interval**. No confidence level or random-sampling assumption applies.

Source timestamps are floating dates/times; this snapshot is day-granular. The pipeline does not assign them a timezone. The source-download clock is recorded in UTC and supplied explicitly to dbt as the common report-as-of.

The complete 2025 cohort was downloaded in November 2026, so every structurally valid request has at least 30 days of potential follow-up. The integration tests also cover a younger unchanged Open request, then advance the report clock to prove correct maturation without changing that source row.

Percentiles are calculated from individual valid closure durations, not averaged from subgroup percentiles. The all-year service drawer uses the full service-level distribution; a selected-month drawer uses that month's distribution. Monthly rates are recomputed from summed numerators and denominators, never averaged across percentages.

Comparisons cannot establish staffing efficiency, customer satisfaction, regulatory compliance, cost savings or relative team performance. Service complexity, priority and formal targets are absent. A service with a longer median may perform a different class of work.

Source-versus-snapshot validation compares calendar dates against the UTC download date, not floating source hours against UTC hours. Same-calendar-day values are retained; later-calendar-date values require review. This avoids inventing a source timezone but is deliberately a date-level policy, not precise instant validation.

Published median and p90 closure durations use linear interpolation and are rounded to two decimal calendar days in SQL. This prevents platform-dependent floating-point tails from changing JSON/CSV bytes. Raw integer closure durations remain unchanged.
