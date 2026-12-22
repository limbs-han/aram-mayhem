-- 검사 7. 정리 층의 가장 최근 판이 전적 목록에 보인 가장 최근 대기열 2400 판과 같다.
with processed as (
    select game_id from {{ ref('games') }} order by created_at desc, game_id desc limit 1
),

listed as (
    select game_id from {{ ref('match_list_games') }} order by created_at desc, game_id desc limit 1
)

select
    (select game_id from processed) as processed_game_id,
    (select game_id from listed) as listed_game_id
where (select game_id from processed) is distinct from (select game_id from listed)
