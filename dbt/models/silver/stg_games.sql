{{ config(materialized='ephemeral') }}

-- 대기열 2400 판의 경기 상세. 한 줄이 한 판이다.
-- 같은 판을 두 번 받았으면 나중에 받은 것 하나만 쓴다.
-- 제자리 폴더의 파일만 읽는다. data/raw/rejected의 응답은 kind가 같아도 쓰지 않는다.
select distinct on (game_id)
    (body ->> 'gameId')::bigint as game_id,
    body
from {{ source('bronze', 'raw_response') }}
where kind = 'game'
    and status = 200
    and source_file like 'lcu/game/%'
    and (body ->> 'queueId')::int = 2400
order by game_id, collected_at desc
