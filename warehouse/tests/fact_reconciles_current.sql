select 'count_mismatch' as error
where (select count(*) from {{ ref('fct_requests') }}) <> (select count(*) from {{ source('bronze','current_requests') }})
union all
select f.request_id as error
from {{ ref('fct_requests') }} f
join {{ source('bronze','current_requests') }} c using(request_id)
where f.row_hash <> c.row_hash
