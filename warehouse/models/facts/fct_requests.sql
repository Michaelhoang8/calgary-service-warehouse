{{ config(materialized='incremental', unique_key='request_id', incremental_strategy='delete+insert', on_schema_change='fail') }}

select
    request_id,
    service_key,
    community_code,
    channel,
    status,
    requested_at,
    updated_at,
    closed_at,
    cast(date_trunc('month', requested_at) as date) as request_month,
    case when status='Closed' and closed_at is not null
         then date_diff('day', cast(requested_at as date), cast(closed_at as date))
    end as closure_days,
    outcome_quality,
    row_hash,
    ingestion_sequence,
    observed_at
from {{ ref('stg_requests') }}
{% if is_incremental() %}
where ingestion_sequence > (select coalesce(max(ingestion_sequence),0) from {{ this }})
{% endif %}
