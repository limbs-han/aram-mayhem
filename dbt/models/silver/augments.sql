-- 증강 이름표. 패치마다 따로 둔다. 지난 패치의 판은 그 패치의 이름으로 본다.
-- 커뮤니티드래곤의 cherry-augments.json이다. 패치마다 항목 수가 달라서 네 패치에 모두 있는 것만 꺼낸다.
-- 16.1과 16.16의 파일에는 번호가 -1인 줄이 15개씩 있다. 번호가 붙지 않은 줄이라 이름표로 쓸 수 없어서 뺀다.
with latest as (
    select distinct on (patch)
        patch,
        body
    from {{ source('bronze', 'raw_response') }}
    where kind = 'ref_augments'
        and status = 200
        and source_file like 'ref/%'
    order by patch, collected_at desc
)

select
    l.patch,
    (a.augment ->> 'id')::int as augment_id,
    a.augment ->> 'nameTRA' as name,
    a.augment ->> 'rarity' as rarity
from latest as l
cross join lateral jsonb_array_elements(l.body) as a (augment)
where (a.augment ->> 'id')::int > 0
