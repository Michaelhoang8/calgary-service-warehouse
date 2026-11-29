select
    request_id,
    requested_at,
    updated_at,
    closed_at,
    status,
    channel,
    service_name,
    agency,
    md5(to_json(struct_pack(service_name := service_name, agency := agency))) as service_key,
    community_code,
    community_name,
    row_hash,
    ingestion_sequence,
    observed_at,
    case
        when status not in ('Closed','Open') then 'unmapped_status'
        when status = 'Closed' and closed_at is null then 'closed_date_missing'
        when status <> 'Closed' and closed_at is not null then 'status_date_conflict'
        else 'usable'
    end as outcome_quality
from {{ source('bronze', 'current_requests') }}
