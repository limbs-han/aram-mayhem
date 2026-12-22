"""수집기 본체 collector/loop.py의 테스트. 롤 클라이언트 없이 돈다.

가짜 클라이언트를 물리고 step()을 1초씩 돌려 본다.
"""

import json
import logging

import pytest

from collector import client, loop
from collector.loop import EOG, LIST, PHASE, Collector
from collector.store import Store
from fakes import MAYHEM, FakeClient, fake_game, fake_list, ok

T0 = 1_800_000_000
GAME = "/lol-match-history/v1/games/{}"
TIMELINE = "/lol-match-history/v1/game-timelines/{}"


@pytest.fixture(autouse=True)
def capture_log(caplog):
    caplog.set_level(logging.INFO, logger="collector")


@pytest.fixture
def lcu():
    fake = FakeClient()
    fake.routes[LIST] = ok(fake_list([(3, MAYHEM), (2, 440), (1, MAYHEM)]))
    for game_id in (1, 2, 3):
        fake.add_game(game_id)
    return fake


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "data")


def start(store, lcu):
    return Collector(store, "lockfile", fetch=lcu.fetch, find_client=lcu.find)


def run(collector, start_at, seconds):
    for t in range(start_at, start_at + seconds):
        collector.step(T0 + t)
    return start_at + seconds


def names(store, kind):
    return sorted(f.stem for f in store.file(kind, "x").parent.glob("*.jsonl"))


def lines(file):
    return [json.loads(line) for line in file.read_text(encoding="ascii").splitlines()]


def test_first_run_fetches_only_mayhem_games(store, lcu, caplog):
    run(start(store, lcu), 0, 30)
    assert names(store, "game") == ["1", "3"]
    assert names(store, "timeline") == ["1", "3"]
    assert len(names(store, "match_list")) == 1
    assert GAME.format(2) not in lcu.calls
    assert "backfill list_mayhem=2 to_fetch=4" in caplog.text
    assert "backfill_end saved=4 missing=0" in caplog.text


def test_saved_game_is_the_response_as_received(store, lcu):
    raw = b'{"participants":[1,2,3,4,5,6,7,8,9,10],\r\n  "gameId":3 ,"x":"\\ud55c"}'
    lcu.routes[GAME.format(3)] = client.Response(None, 200, raw)
    run(start(store, lcu), 0, 30)
    (saved,) = lines(store.file("game", 3))
    assert saved["body"].encode("utf-8", "surrogateescape") == raw
    assert (saved["kind"], saved["game_id"], saved["status"]) == ("game", 3, 200)
    assert saved["request"] == "https://127.0.0.1:1111" + GAME.format(3)


def test_restart_does_not_fetch_again(store, lcu):
    run(start(store, lcu), 0, 30)
    lcu.calls.clear()
    run(start(store, lcu), 100, 30)
    assert not [path for path in lcu.calls if "/games/" in path or "/game-timelines/" in path]
    assert len(names(store, "match_list")) == 1  # 목록도 달라지지 않았으면 다시 저장하지 않는다


def test_match_list_is_saved_only_when_it_changes(store, lcu):
    collector = start(store, lcu)
    t = run(collector, 0, 200)
    assert lcu.calls.count(LIST) >= 3
    assert len(names(store, "match_list")) == 1
    lcu.routes[LIST] = ok(fake_list([(4, MAYHEM), (3, MAYHEM)]))
    lcu.add_game(4)
    run(collector, t, 70)
    assert len(names(store, "match_list")) == 2
    assert "4" in names(store, "game")


def test_game_not_ready_is_retried_every_10_seconds(store, lcu):
    del lcu.routes[GAME.format(3)]
    collector = start(store, lcu)
    t = run(collector, 0, 25)
    assert "3" not in names(store, "game") and "3" in names(store, "timeline")
    assert 2 <= lcu.calls.count(GAME.format(3)) <= 3
    lcu.add_game(3)
    run(collector, t, 12)
    assert "3" in names(store, "game")


def test_missed_game_stays_missed_and_is_retried_every_10_minutes(store, lcu, caplog):
    del lcu.routes[GAME.format(3)]
    collector = start(store, lcu)
    t = run(collector, 0, loop.FAST_EVERY * loop.FAST_TRIES + 30)
    assert "missed kind=game game_id=3 tries=18 last=not_found" in caplog.text
    lcu.calls.clear()
    t = run(collector, t, 300)
    assert lcu.calls.count(GAME.format(3)) == 0
    run(collector, t, 400)
    assert lcu.calls.count(GAME.format(3)) == 1
    assert "3" not in names(store, "game")


def test_missed_game_is_found_again_after_restart(store, lcu):
    del lcu.routes[GAME.format(3)]
    run(start(store, lcu), 0, 30)
    lcu.routes[LIST] = ok(fake_list([(9, 440)]))  # 그 판이 목록에서 밀려났다
    lcu.add_game(3)
    run(start(store, lcu), 100, 30)
    assert "3" in names(store, "game")


def test_client_off_then_on_with_new_port_and_token(store, lcu, caplog):
    lcu.conn = None
    collector = start(store, lcu)
    t = run(collector, 0, 130)
    assert lcu.finds >= 2 and names(store, "game") == []
    assert "state channel=lcu now=refused" in caplog.text
    lcu.conn = ("2222", "token-b")
    run(collector, t, 90)
    assert names(store, "game") == ["1", "3"]


def test_changed_token_is_read_again(store, lcu, caplog):
    collector = start(store, lcu)
    t = run(collector, 0, 30)
    lcu.conn = ("1111", "token-b")  # 클라이언트를 껐다 켰다
    lcu.routes[LIST] = ok(fake_list([(4, MAYHEM)]))
    lcu.add_game(4)
    run(collector, t, 130)
    assert f"state channel={LIST} now=auth status=401" in caplog.text
    assert "4" in names(store, "game")


def test_broken_match_list_is_kept_apart(store, lcu, caplog):
    lcu.routes[LIST] = client.Response(None, 200, b"{broken")
    run(start(store, lcu), 0, 130)
    assert names(store, "match_list") == []
    (file,) = store.file("rejected", "x").parent.glob("*.jsonl")
    assert lines(file)[0]["body"] == "{broken"
    assert f"state channel={LIST} now=broken" in caplog.text


def test_game_failing_the_check_is_kept_apart_and_retried(store, lcu, caplog):
    lcu.routes[GAME.format(3)] = ok(fake_game(3, people=9))
    collector = start(store, lcu)
    run(collector, 0, 40)
    assert "3" not in names(store, "game")
    assert len(names(store, "rejected")) == 1  # 같은 판을 여러 번 남기지 않는다
    assert lcu.calls.count(GAME.format(3)) >= 2
    assert "state channel=game now=rejected" in caplog.text


def test_unknown_responses_are_saved_when_they_change(store, lcu):
    lcu.routes[PHASE] = client.Response(None, 200, b'"A"')
    collector = start(store, lcu)
    t = run(collector, 0, 130)
    lcu.routes[PHASE] = client.Response(None, 200, b'"B"')
    lcu.routes[EOG] = client.Response(None, 200, b'{"any": "thing"}')
    run(collector, t, 70)
    (flow,) = store.file("gameflow", "x").parent.glob("*.jsonl")
    assert [line["body"] for line in lines(flow)] == ['"A"', '"B"']
    (eog,) = store.file("eog", "x").parent.glob("*.jsonl")
    assert lines(eog)[0]["body"] == '{"any": "thing"}'


def test_live_responses_go_to_one_file_per_game(store, lcu, caplog):
    collector = start(store, lcu)
    t = run(collector, 0, 30)
    lcu.live = client.Response(None, 200, b'{"n": 1}')
    t = run(collector, t, 50)
    lcu.live = None
    t = run(collector, t, 100)
    lcu.live = client.Response(None, 200, b'{"n": 2}')
    t = run(collector, t, 20)
    first, second = sorted(store.file("live", "x").parent.glob("*.jsonl"))
    assert len(lines(first)) == 10 and len(lines(second)) == 4
    assert {line["body"] for line in lines(first)} == {'{"n": 1}'}
    assert lines(first)[0]["request"] == client.LIVE_URL
    assert f"live_end file={first.name} lines=10" in caplog.text


def test_short_gap_stays_in_the_same_live_file(store, lcu):
    collector = start(store, lcu)
    lcu.live = client.Response(None, 200, b"{}")
    t = run(collector, 0, 20)
    lcu.live = None
    t = run(collector, t, 30)
    lcu.live = client.Response(None, 200, b"{}")
    run(collector, t, 20)
    assert len(names(store, "live")) == 1


def test_during_game_only_appends(store, lcu):
    lcu.live = client.Response(None, 200, b"{}")
    collector = start(store, lcu)
    t = run(collector, 0, 130)
    assert names(store, "game") == [] and LIST not in lcu.calls
    assert PHASE in lcu.calls  # 판 진행 상태는 게임 중에도 1분에 한 번 받아 붙인다
    lcu.live = None
    run(collector, t, 40)
    assert names(store, "game") == ["1", "3"]


def test_after_game_the_list_is_checked_every_10_seconds(store, lcu, caplog):
    lcu.live = client.Response(None, 200, b"{}")
    collector = start(store, lcu)
    t = run(collector, 0, 20)
    lcu.live = None
    lcu.calls.clear()
    t = run(collector, t, 60)
    assert lcu.calls.count(LIST) >= 5
    lcu.routes[LIST] = ok(fake_list([(4, MAYHEM), (3, MAYHEM)]))
    lcu.add_game(4)
    run(collector, t, 20)
    assert "new_game game_id=4 live=opened" in caplog.text
    assert "saved kind=game game_id=4" in caplog.text and "after_live_end_s=" in caplog.text


def test_game_without_live_channel_is_recorded(store, lcu, caplog):
    collector = start(store, lcu)
    t = run(collector, 0, 30)
    lcu.routes[LIST] = ok(fake_list([(4, MAYHEM), (3, MAYHEM)]))
    lcu.add_game(4)
    run(collector, t, 70)
    assert "new_game game_id=4 live=never_opened live_failures=[refused=" in caplog.text


def test_failure_counts_are_logged(store, lcu, caplog):
    run(start(store, lcu), 0, 30)
    assert "counts" not in caplog.text
    collector = start(store, lcu)
    run(collector, 0, loop.SUMMARY_EVERY + 5)
    assert f"{EOG}.not_found=" in caplog.text and "live.refused=" in caplog.text


def test_log_has_no_response_content_and_nothing_is_written_outside_data(
    store, lcu, caplog, tmp_path
):
    lcu.live = client.Response(None, 200, json.dumps(fake_game(5)).encode())
    collector = start(store, lcu)
    t = run(collector, 0, 20)
    lcu.live = None
    run(collector, t, 200)
    assert names(store, "game") == ["1", "3"]
    assert "FakePlayer" not in caplog.text and "00000000-0000" not in caplog.text
    assert [p.name for p in tmp_path.iterdir()] == ["data"]
    assert sorted(p.name for p in (tmp_path / "data").iterdir()) == ["raw", "tmp"]
