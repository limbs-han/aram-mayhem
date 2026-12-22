-- 나인지 여부를 정하는 방법. 전적 목록의 판에는 사람 정보가 나 하나만 들어 있다.
-- 그 계정 고유 번호와 경기 상세의 계정 고유 번호를 견준다.
-- 계정을 둘 이상 쓰면 목록에 나온 계정 전부를 나로 본다.
with me as (
    select distinct game #>> '{participantIdentities,0,player,puuid}' as puuid
    from {{ ref('stg_match_list_games') }}
),

identities as (
    select
        g.game_id,
        (i.identity ->> 'participantId')::int as participant_id,
        i.identity #>> '{player,puuid}' as puuid
    from {{ ref('stg_games') }} as g
    cross join lateral jsonb_array_elements(g.body -> 'participantIdentities') as i (identity)
)

select
    g.game_id,
    (p.participant ->> 'participantId')::int as participant_id,
    (p.participant ->> 'teamId')::int as team_id,
    (p.participant ->> 'championId')::int as champion_id,
    coalesce(i.puuid in (select me.puuid from me), false) as is_me,
    (p.participant #>> '{stats,win}')::boolean as win,
    (p.participant #>> '{stats,kills}')::int as kills,
    (p.participant #>> '{stats,deaths}')::int as deaths,
    (p.participant #>> '{stats,assists}')::int as assists,
    (p.participant #>> '{stats,champLevel}')::int as champ_level,
    (p.participant #>> '{stats,goldEarned}')::int as gold_earned,
    (p.participant #>> '{stats,goldSpent}')::int as gold_spent,
    (p.participant #>> '{stats,totalDamageDealtToChampions}')::int as damage_to_champions,
    (p.participant #>> '{stats,totalDamageTaken}')::int as damage_taken,
    (p.participant #>> '{stats,totalHeal}')::int as heal,
    (p.participant #>> '{stats,totalMinionsKilled}')::int as minions_killed,
    (p.participant ->> 'spell1Id')::int as spell1_id,
    (p.participant ->> 'spell2Id')::int as spell2_id
from {{ ref('stg_games') }} as g
cross join lateral jsonb_array_elements(g.body -> 'participants') as p (participant)
left join identities as i
    on g.game_id = i.game_id
    and (p.participant ->> 'participantId')::int = i.participant_id
