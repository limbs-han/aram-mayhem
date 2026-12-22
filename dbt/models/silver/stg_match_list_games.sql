{{ config(materialized='ephemeral') }}

-- 저장된 전적 목록에 보인 판. 한 줄이 목록 한 장의 판 하나다. 다른 대기열 판도 섞여 있다.
select
    r.collected_at,
    g.game
from {{ source('bronze', 'raw_response') }} as r
cross join lateral jsonb_array_elements(r.body #> '{games,games}') as g (game)
where r.kind = 'match_list'
    and r.status = 200
    and r.source_file like 'lcu/match_list/%'
