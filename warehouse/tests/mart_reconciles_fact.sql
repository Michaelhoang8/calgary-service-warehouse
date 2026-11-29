select 'monthly_total' as error
where (select sum(requests) from {{ ref('mart_service_month') }}) <> (select count(*) from {{ ref('fct_requests') }})
union all
select 'community_total' as error
where (select sum(requests) from {{ ref('mart_community') }}) <> (select count(*) from {{ ref('fct_requests') }})
