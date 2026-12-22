-- 검사 2. 판마다 참가자가 열 명이고 팀마다 다섯 명이다.
select
    g.game_id,
    count(p.participant_id) as participants,
    count(*) filter (where p.team_id = 100) as team_100,
    count(*) filter (where p.team_id = 200) as team_200
from {{ ref('games') }} as g
left join {{ ref('participants') }} as p on g.game_id = p.game_id
group by g.game_id
having count(p.participant_id) <> 10
    or count(*) filter (where p.team_id = 100) <> 5
    or count(*) filter (where p.team_id = 200) <> 5
