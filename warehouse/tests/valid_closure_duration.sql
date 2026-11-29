select request_id
from {{ ref('fct_requests') }}
where closure_days < 0
