-- 검사 3. 판마다 is_me가 정확히 한 명이다.
select
    g.game_id,
    count(*) filter (where p.is_me) as me
from {{ ref('games') }} as g
left join {{ ref('participants') }} as p on g.game_id = p.game_id
group by g.game_id
having count(*) filter (where p.is_me) <> 1
