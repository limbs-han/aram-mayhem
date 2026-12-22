-- 검사 9. 마지막 구간의 total_gold가 사람별로 gold_earned와 같다.
with last_frame as (
    select distinct on (game_id, participant_id)
        game_id,
        participant_id,
        total_gold
    from {{ ref('timeline_frames') }}
    order by game_id, participant_id, frame_no desc
)

select
    p.game_id,
    p.participant_id,
    p.gold_earned,
    f.total_gold
from {{ ref('participants') }} as p
inner join last_frame as f on p.game_id = f.game_id and p.participant_id = f.participant_id
where p.gold_earned <> f.total_gold
