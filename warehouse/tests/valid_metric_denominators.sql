select service_key,request_month
from {{ ref('mart_service_month') }}
where closed_within_30d > known_30d_outcomes
    or known_30d_outcomes > requests
    or known_30d_outcomes + outcome_unknown <> requests
    or dated_closures > closed_at_snapshot
    or observed_30d_percent not between 0 and 100
