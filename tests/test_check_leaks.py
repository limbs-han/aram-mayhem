"""커밋 전 검사 scripts/check_leaks.py의 테스트.

진짜처럼 보이는 값은 실행할 때 만든다. 이 파일에 적어 두면 이 파일이 검사에 걸린다.
"""

import json
import uuid

import pytest

import check_leaks


def fake_person():
    return dict(
        gameName="FakePlayer01",
        tagLine="FAKE",
        puuid="00000000-0000-0000-0000-000000000001",
        summonerId=1,
    )


def real_looking_person():
    return dict(
        gameName="nick" + uuid.uuid4().hex[:6],
        tagLine="KR" + uuid.uuid4().hex[:2],
        puuid=str(uuid.uuid4()),
        summonerId=uuid.uuid4().int % 10**9 + 100,
    )


def rules(text):
    return {(rule, what.split("에 ")[0]) for _, rule, what in check_leaks.scan_text(text)}


@pytest.mark.parametrize(
    "path",
    [
        "data/raw/lcu/game/1.jsonl",
        "data\\probe_output\\lcu_game_1.json",
        "private/notes.md",
        "logs/prompts.jsonl",
        ".env",
        ".env.local",
        "CLAUDE.local.md",
        ".claude/settings.local.json",
    ],
)
def test_blocked_paths(path):
    assert check_leaks.is_blocked_path(path)


@pytest.mark.parametrize(
    "path",
    ["docs/design.md", ".env.example", "scripts/data_loader.py", "tests/data/sample.json"],
)
def test_allowed_paths(path):
    assert not check_leaks.is_blocked_path(path)


def test_real_looking_id_is_blocked():
    assert ("id-shape", "계정 고유 번호 모양의 글자") in rules(f"id = {uuid.uuid4()}")


def test_fake_id_passes():
    assert rules("id = 00000000-0000-0000-0000-000000000007") == set()


@pytest.mark.parametrize("key", ["gameName", "tagLine", "puuid", "summonerId"])
def test_real_looking_person_value_is_blocked(key):
    person = fake_person() | {key: real_looking_person()[key]}
    assert ("person-value", key) in rules(json.dumps(person, indent=1))


def test_fake_person_passes():
    assert rules(json.dumps(fake_person(), indent=1)) == set()


def test_empty_person_values_pass():
    empty = dict(gameName="", tagLine="", puuid="", summonerId=0, summonerName=None)
    assert rules(json.dumps(empty)) == set()


def test_json_wrapped_in_body_string_is_blocked():
    envelope = json.dumps({"kind": "game", "body": json.dumps(real_looking_person())})
    found = rules(envelope)
    assert {("person-value", key) for key in real_looking_person()} <= found


def test_main_blocks_without_printing_values(tmp_path, capsys):
    person = real_looking_person()
    file = tmp_path / "sample.json"
    file.write_text(json.dumps(person, indent=1), encoding="utf-8")

    assert check_leaks.main([str(file)]) == 1

    out = capsys.readouterr().out
    assert "[id-shape]" in out and "[person-value]" in out
    for value in person.values():
        assert str(value) not in out


def test_main_blocks_utf16_file(tmp_path):
    file = tmp_path / "from_powershell.txt"
    file.write_text(json.dumps(real_looking_person()), encoding="utf-16")
    assert check_leaks.main([str(file)]) == 1


def test_main_passes_clean_file(tmp_path):
    file = tmp_path / "sample.json"
    file.write_text(json.dumps(fake_person()), encoding="utf-8")
    assert check_leaks.main([str(file)]) == 0
