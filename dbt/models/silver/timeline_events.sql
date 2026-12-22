-- 원본은 해당 없는 칸을 0과 빈 글자로 채운다. 처치 사건의 teamId가 0이고 건물 사건의
-- victimId가 0인 식이다. 여기서는 그런 칸을 비운다.
with timelines as (
    select * from {{ ref('stg_timelines') }}
)

select
    t.game_id,
    (f.frame_order - 1)::int as frame_no,
    (e.event_order - 1)::int as event_no,
    (e.event ->> 'timestamp')::int as ts_ms,
    e.event ->> 'type' as type,
    nullif((e.event ->> 'killerId')::int, 0) as killer_id,
    nullif((e.event ->> 'victimId')::int, 0) as victim_id,
    array(
        select a.id::int
        from jsonb_array_elements_text(e.event -> 'assistingParticipantIds') as a (id)
    ) as assist_ids,
    nullif((e.event ->> 'teamId')::int, 0) as team_id,
    nullif(e.event ->> 'buildingType', '') as building_type,
    nullif(e.event ->> 'towerType', '') as tower_type,
    nullif(e.event ->> 'laneType', '') as lane_type,
    (e.event #>> '{position,x}')::int as pos_x,
    (e.event #>> '{position,y}')::int as pos_y
from timelines as t
cross join lateral jsonb_array_elements(t.body -> 'frames') with ordinality as f (frame, frame_order)
cross join lateral jsonb_array_elements(f.frame -> 'events') with ordinality as e (event, event_order)
