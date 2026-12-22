-- 챔피언 이름표. 커뮤니티드래곤의 champion-summary.json이다.
-- 번호 하나에 한 줄이고 받아 둔 패치 가운데 가장 최근 패치의 줄을 쓴다.
select distinct on (champion_id)
    (c.champion ->> 'id')::int as champion_id,
    c.champion ->> 'name' as name,
    c.champion ->> 'alias' as alias
from {{ source('bronze', 'raw_response') }} as r
cross join lateral jsonb_array_elements(r.body) as c (champion)
where r.kind = 'ref_champions'
    and r.status = 200
    and r.source_file like 'ref/%'
order by champion_id, string_to_array(r.patch, '.')::int[] desc, r.collected_at desc
