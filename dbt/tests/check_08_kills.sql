-- 검사 8. 시간대별 기록의 처치 사건 수가 사람별로 kills와 같다.
-- 시간대별 기록을 받은 판만 본다. 경기 상세만 받은 판은 견줄 사건이 없다.
with with_timeline as (
    select distinct game_id from {{ ref('timeline_frames') }}
),

counted as (
    select
        game_id,
        killer_id as participant_id,
        count(*) as kills
    from {{ ref('timeline_events') }}
    where type = 'CHAMPION_KILL'
    group by 1, 2
)

select
    p.game_id,
    p.participant_id,
    p.kills,
    coalesce(c.kills, 0) as counted_kills
from {{ ref('participants') }} as p
inner join with_timeline as t on p.game_id = t.game_id
left join counted as c on p.game_id = c.game_id and p.participant_id = c.participant_id
where p.kills <> coalesce(c.kills, 0)
