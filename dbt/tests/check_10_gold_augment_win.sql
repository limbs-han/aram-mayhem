-- 검사 10. gold 스키마에서 증강 번호와 승패를 함께 갖는 표는 최근 판을 담는 표뿐이고,
-- 그 표는 20판을 넘지 않는다. 열 이름으로 가린다. 이름에 augment가 든 열과 win이 든 열이
-- 함께 있으면 증강과 승패를 함께 갖는 표로 본다.
-- gold에 표가 없는 동안에는 볼 것이 없어서 통과한다.
{% set recent = adapter.get_relation(database=target.database, schema='gold', identifier='recent_games') %}

select
    table_name,
    'augment and win columns together' as problem
from information_schema.columns
where table_schema = 'gold'
    and table_name <> 'recent_games'
group by table_name
having bool_or(column_name like '%augment%') and bool_or(column_name like '%win%')

{% if recent %}
union all

select
    'recent_games' as table_name,
    'more than 20 games' as problem
from {{ recent }}
having count(distinct game_id) > 20
{% endif %}
