select
    game_id,
    (body ->> 'queueId')::int as queue_id,
    body ->> 'gameMode' as game_mode,
    (body ->> 'mapId')::int as map_id,
    body ->> 'gameVersion' as game_version,
    split_part(body ->> 'gameVersion', '.', 1)
    || '.' || split_part(body ->> 'gameVersion', '.', 2) as patch,
    to_timestamp((body ->> 'gameCreation')::bigint / 1000.0) as created_at,
    (body ->> 'gameDuration')::int as duration_s,
    body ->> 'endOfGameResult' as end_result,
    (
        select (t.team ->> 'teamId')::int
        from jsonb_array_elements(body -> 'teams') as t (team)
        where t.team ->> 'win' = 'Win'
    ) as winning_team_id
from {{ ref('stg_games') }}
