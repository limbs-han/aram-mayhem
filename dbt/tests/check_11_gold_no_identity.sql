-- 검사 11. gold 스키마의 어떤 표에도 닉네임과 계정 고유 번호 열이 없다. 열 이름으로 가린다.
-- gold에 표가 없는 동안에는 볼 것이 없어서 통과한다.
select
    table_name,
    column_name
from information_schema.columns
where table_schema = 'gold'
    and (
        column_name like '%puuid%'
        or column_name like '%summoner%'
        or column_name like '%game_name%'
        or column_name like '%tag_line%'
        or column_name like '%riot_id%'
        or column_name like '%account_id%'
        or column_name like '%nickname%'
    )
