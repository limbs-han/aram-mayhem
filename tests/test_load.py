"""옮겨 넣기 pipeline/load.py의 테스트.

파일을 읽는 부분은 데이터베이스 없이 돈다. 표에 넣는 부분은 PostgreSQL이 켜져 있어야 돌고
평소에 건너뛴다. 돌리는 법: uv run pytest -m db
"""

import json
import uuid

import pytest

from collector.store import envelope
from fakes import fake_game, fake_timeline
from pipeline import load
from pipeline.env import connect, load_env

AT = 1_800_000_000.123456


def line(kind, data, game_id=None, at=AT):
    body = data if isinstance(data, bytes) else json.dumps(data).encode()
    return envelope(kind, f"https://127.0.0.1:1111/{kind}", 200, body, at, game_id)


def write(raw, name, lines):
    file = raw / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes("".join(lines).encode("ascii"))
    return file


@pytest.fixture
def raw(tmp_path):
    return tmp_path / "data" / "raw"


def test_envelope_line_becomes_table_row(raw):
    file = write(raw, "lcu/game/7.jsonl", [line("game", fake_game(7), game_id=7)])

    rows, whole = load.read_rows(raw, file)

    assert whole == 1
    source_file, line_no, kind, game_id, patch, request, status, collected_at, body = rows[0]
    assert (source_file, line_no, kind, game_id, patch) == ("lcu/game/7.jsonl", 1, "game", 7, None)
    assert (request, status) == ("https://127.0.0.1:1111/game", 200)
    assert collected_at.startswith("2027-01-15T08:00:00.123456")
    assert json.loads(body) == fake_game(7)


def test_lines_already_loaded_are_skipped(raw):
    file = write(raw, "live/a.jsonl", [line("live", {"n": n}) for n in range(5)])

    rows, whole = load.read_rows(raw, file, skip=3)

    assert whole == 5
    assert [row[1] for row in rows] == [4, 5]


def test_line_still_being_written_waits_for_next_run(raw):
    half = line("live", {"n": 2})[:-20]  # 줄바꿈까지 쓰지 못한 마지막 줄
    file = write(raw, "live/a.jsonl", [line("live", {"n": 1}), half])

    rows, whole = load.read_rows(raw, file)

    assert whole == 1
    assert len(rows) == 1


def test_patch_comes_from_ref_folder(raw):
    file = write(raw, "ref/16.24/ref_augments.jsonl", [line("ref_augments", [{"id": 1}])])

    rows, _ = load.read_rows(raw, file)

    assert rows[0][4] == "16.24"


def test_broken_line_is_named_without_its_content(raw):
    file = write(raw, "lcu/eog/2026-12-09.jsonl", [line("eog", {}), "FakePlayer01 not json\n"])

    with pytest.raises(load.BrokenLine) as error:
        load.read_rows(raw, file)

    assert str(error.value) == "lcu/eog/2026-12-09.jsonl:2"


@pytest.mark.parametrize(
    ("body", "ok"),
    [
        ('{"a": 1}', True),
        ("not json", True),  # JSON인지는 PostgreSQL이 가린다
        ('{"a": "\x00"}', False),  # 0번 글자
        (b"\xff".decode("utf-8", "surrogateescape"), False),  # UTF-8이 아닌 바이트
        (None, False),
    ],
)
def test_only_text_postgres_accepts_is_sent(body, ok):
    assert load.sendable(body) == (body if ok else None)


# 아래는 PostgreSQL이 켜져 있어야 돈다. 테스트마다 데이터베이스를 새로 만들고 끝나면 지운다.


@pytest.fixture
def conn():
    load_env()
    name = f"test_{uuid.uuid4().hex[:12]}"
    admin = connect()
    admin.autocommit = True
    admin.cursor().execute(f"create database {name}")
    made = connect(name)
    yield made
    made.close()
    admin.cursor().execute(f"drop database {name}")
    admin.close()


def query(conn, sql):
    with conn, conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


def some_files(raw):
    write(raw, "lcu/game/7.jsonl", [line("game", fake_game(7), game_id=7)])
    write(raw, "lcu/timeline/7.jsonl", [line("timeline", fake_timeline(), game_id=7)])
    write(raw, "live/a.jsonl", [line("live", {"n": n}) for n in range(3)])


@pytest.mark.db
def test_loading_twice_keeps_row_count(conn, raw):
    some_files(raw)

    first = load.load(conn, raw)
    second = load.load(conn, raw)

    assert (first["added"], first["raw_lines"], first["bronze_rows"]) == (5, 5, 5)
    assert (second["added"], second["raw_lines"], second["bronze_rows"]) == (0, 5, 5)


@pytest.mark.db
def test_only_appended_lines_are_added(conn, raw):
    some_files(raw)
    load.load(conn, raw)
    with (raw / "live/a.jsonl").open("ab") as f:
        f.write(line("live", {"n": 3}).encode("ascii"))

    counts = load.load(conn, raw)

    assert (counts["added"], counts["bronze_rows"]) == (1, 6)
    assert query(conn, "select max(line_no) from bronze.raw_response where kind = 'live'") == [(4,)]


@pytest.mark.db
def test_reset_rebuilds_the_same_table(conn, raw):
    some_files(raw)
    rows = "select source_file, line_no, kind, game_id, body from bronze.raw_response order by 1, 2"
    load.load(conn, raw)
    before = query(conn, rows)

    counts = load.load(conn, raw, reset=True)

    assert (counts["added"], counts["bronze_rows"]) == (5, 5)
    assert query(conn, rows) == before


@pytest.mark.db
def test_body_postgres_cannot_read_keeps_its_row(conn, raw):
    bodies = [b"<html>", b'{"a": "\\u0000"}', b'{"a": "\xff"}', b"", b'{"ok": true}']
    write(raw, "lcu/eog/2026-12-09.jsonl", [line("eog", body) for body in bodies])

    counts = load.load(conn, raw)

    assert (counts["added"], counts["emptied"], counts["bronze_rows"]) == (5, 4, 5)
    assert query(conn, "select body from bronze.raw_response where body is not null") == [
        ({"ok": True},)
    ]
