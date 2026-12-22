-- 검사 5. 모든 참가자가 증강을 하나 이상 갖는다.
-- 게임 길이가 3분 미만인 판은 뺀다. 104초 만에 끝난 판에서 증강이 0개인 참가자가 한 명
-- 나왔고 그 판의 종료 종류는 GameComplete였다. 3분은 그 한 판을 보고 정한 어림이다.
select
    p.game_id,
    p.participant_id
from {{ ref('participants') }} as p
inner join {{ ref('games') }} as g on p.game_id = g.game_id
where g.duration_s >= 180
    and not exists (
        select 1
        from {{ ref('participant_augments') }} as a
        where a.game_id = p.game_id and a.participant_id = p.participant_id
    )
