select community_code, community_name
from {{ ref('stg_requests') }}
qualify row_number() over (
    partition by community_code order by updated_at desc, row_hash desc
) = 1
