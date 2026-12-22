{{ config(materialized='ephemeral') }}

-- 대기열 2400 판의 시간대별 기록. 한 줄이 한 판이다.
-- 응답 안에 경기 번호가 없어서 봉투에 적어 둔 번호를 쓴다.
select distinct on (r.game_id)
    r.game_id,
    r.body
from {{ source('bronze', 'raw_response') }} as r
inner join {{ ref('stg_games') }} as g on r.game_id = g.game_id
where r.kind = 'timeline'
    and r.status = 200
    and r.source_file like 'lcu/timeline/%'
order by r.game_id, r.collected_at desc
