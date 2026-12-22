-- 검사 4. 판마다 이긴 사람이 다섯, 진 사람이 다섯이고 이긴 사람의 팀이 winning_team_id와 같다.
select
    g.game_id,
    count(*) filter (where p.win) as winners,
    count(*) filter (where not p.win) as losers,
    count(*) filter (where p.win and p.team_id is distinct from g.winning_team_id) as wrong_team
from {{ ref('games') }} as g
left join {{ ref('participants') }} as p on g.game_id = p.game_id
group by g.game_id
having count(*) filter (where p.win) <> 5
    or count(*) filter (where not p.win) <> 5
    or count(*) filter (where p.win and p.team_id is distinct from g.winning_team_id) > 0
