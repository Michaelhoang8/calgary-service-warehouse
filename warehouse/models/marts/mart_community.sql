select f.community_code, c.community_name,
    count(*) as requests,
    count(*) filter(where status='Open') as open_at_snapshot,
    count(*) filter(where outcome_quality <> 'usable') as outcome_unknown
from {{ ref('fct_requests') }} f
join {{ ref('dim_community') }} c using(community_code)
group by f.community_code,c.community_name
