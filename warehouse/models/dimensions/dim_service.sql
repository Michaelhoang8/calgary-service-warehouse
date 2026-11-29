select
    service_key,
    service_name,
    agency,
    count(*) as request_count
from {{ ref('stg_requests') }}
group by service_key, service_name, agency
