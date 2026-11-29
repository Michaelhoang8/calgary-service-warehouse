with outcomes as (
    select *,
        case
            when outcome_quality <> 'usable' then null
            when cast(closed_at as date) > '{{ var("report_as_of") }}'::date then null
            when status='Closed' then closure_days <= 30
            when status='Open' and date_diff('day', cast(requested_at as date), '{{ var("report_as_of") }}'::date) >= 30 then false
            else null
        end as closed_within_30d
    from {{ ref('fct_requests') }}
), grouped as (
    select service_key, request_month,
        count(*) as requests,
        count(*) filter(where status='Open') as open_at_snapshot,
        count(*) filter(where status='Closed') as closed_at_snapshot,
        count(*) filter(where outcome_quality <> 'usable') as source_outcome_issues,
        count(*)-count(closed_within_30d) as outcome_unknown,
        count(closed_within_30d) as known_30d_outcomes,
        count(*) filter(where closed_within_30d) as closed_within_30d,
        count(closure_days) as dated_closures,
        round(quantile_cont(closure_days,0.5),2) as median_closed_days,
        round(quantile_cont(closure_days,0.9),2) as p90_closed_days
    from outcomes
    group by service_key, request_month
)
select g.*, s.service_name, s.agency,
    round(100.0*closed_within_30d/nullif(known_30d_outcomes,0),2) as observed_30d_percent,
    round(100.0*closed_within_30d/requests,2) as all_requests_30d_lower_percent,
    round(100.0*(closed_within_30d+requests-known_30d_outcomes)/requests,2) as all_requests_30d_upper_percent
from grouped g
join {{ ref('dim_service') }} s using(service_key)
