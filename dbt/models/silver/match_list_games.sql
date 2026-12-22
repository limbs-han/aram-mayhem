-- 목록에는 보였는데 상세가 없는 판을 찾는 데 쓴다. 정리 층이라 대기열 2400 판만 담는다.
select
    (game ->> 'gameId')::bigint as game_id,
    (game ->> 'queueId')::int as queue_id,
    to_timestamp((game ->> 'gameCreation')::bigint / 1000.0) as created_at,
    max(collected_at) as last_seen_at
from {{ ref('stg_match_list_games') }}
where (game ->> 'queueId')::int = 2400
group by 1, 2, 3
