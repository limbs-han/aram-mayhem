-- 칸 수를 여섯으로 못 박지 않는다. stats에서 이름이 playerAugment와 숫자로 된 항목을 전부 본다.
-- 값이 0인 칸은 빈 칸이라 줄을 만들지 않는다.
select
    g.game_id,
    (p.participant ->> 'participantId')::int as participant_id,
    substring(s.key from '[0-9]+$')::int as slot,
    s.value::int as augment_id
from {{ ref('stg_games') }} as g
cross join lateral jsonb_array_elements(g.body -> 'participants') as p (participant)
cross join lateral jsonb_each_text(p.participant -> 'stats') as s (key, value)
where s.key ~ '^playerAugment[0-9]+$'
    and s.value::int <> 0
