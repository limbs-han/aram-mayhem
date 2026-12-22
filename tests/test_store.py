"""원문 저장 collector/store.py의 테스트. 롤 클라이언트 없이 돈다."""

import json
import os

import pytest

from collector.store import Store, envelope, mayhem_ids
from fakes import fake_game, fake_list, fake_timeline

AT = 1_800_000_000.123456


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "data")


def saved_body(line):
    return json.loads(line)["body"].encode("utf-8", "surrogateescape")


@pytest.mark.parametrize(
    "raw",
    [
        b'{"b":  1,\r\n "a":"\\ud55c\\uae00",\t"c":1.50}',  # 띄어쓰기, 순서, 숫자 표기
        '{"name":"한글 그대로"}'.encode(),
        b"\xff\xfe not utf-8 \x80",
        b"",
    ],
)
def test_body_is_kept_character_for_character(raw):
    assert saved_body(envelope("game", "https://127.0.0.1:1/x", 200, raw, AT, 7)) == raw


def test_envelope_fields():
    line = envelope("timeline", "https://127.0.0.1:1/x", 200, b"{}", AT, 7)
    assert line.endswith("\n") and line.count("\n") == 1
    assert json.loads(line) == {
        "collected_at": "2027-01-15T08:00:00.123456+00:00",
        "kind": "timeline",
        "request": "https://127.0.0.1:1/x",
        "game_id": 7,
        "status": 200,
        "body": "{}",
    }
    assert json.loads(envelope("live", "u", 200, b"{}", AT))["game_id"] is None


def test_write_once_moves_from_tmp(store):
    file = store.file("game", 7)
    store.write_once(file, "line\n")
    assert file.read_bytes() == b"line\n"
    assert list(store.tmp.iterdir()) == []


def test_crash_while_writing_leaves_no_half_file(store, monkeypatch):
    def die(src, dst):
        raise OSError("죽었다")

    monkeypatch.setattr(os, "replace", die)
    file = store.file("game", 7)
    with pytest.raises(OSError):
        store.write_once(file, "line\n")
    assert not file.exists()
    assert [f.parent for f in store.tmp.iterdir()] == [store.tmp]


def test_append_adds_lines(store):
    file = store.file("live", "a")
    store.append(file, "1\n")
    store.append(file, "2\n")
    assert file.read_bytes() == b"1\n2\n"


def save(store, kind, game_id, data, status=200):
    body = data if isinstance(data, bytes) else json.dumps(data).encode()
    store.write_once(store.file(kind, game_id), envelope(kind, "u", status, body, AT, game_id))


def test_has_game(store):
    assert not store.has("game", 7)
    save(store, "game", 7, fake_game(7))
    assert store.has("game", 7)


@pytest.mark.parametrize(
    "data, status",
    [
        (fake_game(8), 200),  # 다른 판의 응답
        (fake_game(7, people=9), 200),
        (fake_game(7), 404),
        (b"{not json", 200),
        ([1, 2], 200),
    ],
)
def test_bad_game_is_not_counted_as_received(store, data, status):
    save(store, "game", 7, data, status)
    assert not store.has("game", 7)


def test_has_timeline(store):
    save(store, "timeline", 7, fake_timeline(0))
    assert not store.has("timeline", 7)
    save(store, "timeline", 7, fake_timeline(1))
    assert store.has("timeline", 7)


def test_half_written_file_is_not_counted_as_received(store):
    file = store.file("game", 7)
    file.parent.mkdir(parents=True)
    file.write_text(envelope("game", "u", 200, json.dumps(fake_game(7)).encode(), AT, 7)[:50])
    assert not store.has("game", 7)


def test_mayhem_ids():
    text = json.dumps(fake_list([(1, 2400), (2, 440), (3, 2400)]))
    assert mayhem_ids(text) == {1, 3}
    assert mayhem_ids("{not json") is None
    assert mayhem_ids('{"games": []}') is None


def test_load_match_lists(store):
    assert store.load_match_lists() == (set(), None)
    old = json.dumps(fake_list([(1, 2400), (2, 440)])).encode()
    new = json.dumps(fake_list([(3, 2400)])).encode()
    store.write_once(
        store.file("match_list", "20270101T000000_000000Z"), envelope("m", "u", 200, old, AT)
    )
    store.write_once(
        store.file("match_list", "20270102T000000_000000Z"), envelope("m", "u", 200, new, AT)
    )
    assert store.load_match_lists() == ({1, 3}, new)
