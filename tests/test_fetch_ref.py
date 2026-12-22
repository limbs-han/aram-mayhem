"""이름표 받기 pipeline/fetch_ref.py의 테스트. 인터넷 없이 돈다."""

import json

import pytest

from collector.store import Store, envelope
from fakes import fake_game
from pipeline import fetch_ref

AT = 1_800_000_000.0
TABLE = json.dumps([{"id": 1, "nameTRA": "가짜 증강"}]).encode()


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "data")


def save_game(store, game_id, version):
    game = {**fake_game(game_id), "gameVersion": version}
    line = envelope("game", "request", 200, json.dumps(game).encode(), AT, game_id)
    store.write_once(store.file("game", game_id), line)


class FakeSite:
    def __init__(self, status=200, body=TABLE):
        self.status, self.body, self.urls = status, body, []

    def __call__(self, url):
        self.urls.append(url)
        return self.status, self.body


def test_patches_come_from_saved_games(store):
    save_game(store, 1, "16.23.841.8428")
    save_game(store, 2, "16.24.1.1")
    save_game(store, 3, "16.24.2.2")

    assert fetch_ref.patches(store.raw) == ["16.23", "16.24"]


def test_tables_are_saved_once_per_patch(store):
    save_game(store, 1, "16.24.1.1")
    site = FakeSite()

    assert fetch_ref.fetch_missing(store, site, now=lambda: AT) == 0
    assert fetch_ref.fetch_missing(store, site, now=lambda: AT) == 0

    assert len(site.urls) == 2  # 두 번째에는 다시 받지 않는다
    assert all("/16.24/" in url for url in site.urls)
    saved = json.loads((store.raw / "ref/16.24/ref_augments.jsonl").read_text("ascii"))
    assert (saved["kind"], saved["status"], saved["body"].encode()) == ("ref_augments", 200, TABLE)


@pytest.mark.parametrize(
    "site",
    [
        FakeSite(status=404, body=b""),  # 그 패치의 폴더가 아직 없다
        FakeSite(status=None, body=b""),  # 닿지 못했다
        FakeSite(body=b"<html>"),  # JSON이 아니다
        FakeSite(body=b"[]"),  # 줄이 없다
    ],
)
def test_failed_table_is_not_saved_and_is_tried_again(store, site):
    save_game(store, 1, "16.24.1.1")

    assert fetch_ref.fetch_missing(store, site) == 2
    assert not (store.raw / "ref").exists()
    assert fetch_ref.fetch_missing(store, FakeSite(), now=lambda: AT) == 0
    assert (store.raw / "ref/16.24/ref_champions.jsonl").exists()
