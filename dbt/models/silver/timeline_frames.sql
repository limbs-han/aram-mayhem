with timelines as (
    select * from {{ ref('stg_timelines') }}
)

select
    t.game_id,
    (f.frame_order - 1)::int as frame_no,
    (f.frame ->> 'timestamp')::int as ts_ms,
    pf.key::int as participant_id,
    (pf.value ->> 'currentGold')::int as current_gold,
    (pf.value ->> 'totalGold')::int as total_gold,
    (pf.value ->> 'level')::int as level,
    (pf.value ->> 'xp')::int as xp,
    (pf.value ->> 'minionsKilled')::int as minions_killed,
    (pf.value #>> '{position,x}')::int as pos_x,
    (pf.value #>> '{position,y}')::int as pos_y
from timelines as t
cross join lateral jsonb_array_elements(t.body -> 'frames') with ordinality as f (frame, frame_order)
cross join lateral jsonb_each(f.frame -> 'participantFrames') as pf (key, value)
