-- 검사 6. 증강 표에 나온 번호가 그 패치의 이름표에 전부 있다.
select distinct
    g.patch,
    a.augment_id
from {{ ref('participant_augments') }} as a
inner join {{ ref('games') }} as g on a.game_id = g.game_id
left join {{ ref('augments') }} as n on g.patch = n.patch and a.augment_id = n.augment_id
where n.augment_id is null
