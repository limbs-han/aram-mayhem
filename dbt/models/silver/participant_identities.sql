-- 닉네임과 계정 번호는 이 표 하나에만 둔다. 통계 층을 만드는 조회문은 이 표를 읽지 않는다.
select
    g.game_id,
    (i.identity ->> 'participantId')::int as participant_id,
    i.identity #>> '{player,puuid}' as puuid,
    i.identity #>> '{player,gameName}' as game_name,
    i.identity #>> '{player,tagLine}' as tag_line,
    (i.identity #>> '{player,summonerId}')::bigint as summoner_id
from {{ ref('stg_games') }} as g
cross join lateral jsonb_array_elements(g.body -> 'participantIdentities') as i (identity)
