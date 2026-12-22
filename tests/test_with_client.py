"""롤 클라이언트가 켜져 있고 로그인돼 있어야 도는 테스트. 평소에는 건너뛴다.

돌리는 법: uv run pytest -m client

실패해도 응답 내용이 화면에 찍히지 않게 참과 거짓, 실패 종류만 견준다.
"""

from pathlib import Path

import pytest

from collector import client
from collector.loop import LIST
from collector.store import mayhem_ids

pytestmark = pytest.mark.client

LOCKFILE = Path(r"C:\Riot Games\League of Legends\lockfile")


@pytest.fixture(scope="module")
def conn():
    found = client.find_client(LOCKFILE)
    assert found is not None, "롤 클라이언트가 꺼져 있다"
    return found


def get(conn, path, token=None):
    port, real_token = conn
    return client.fetch(f"https://127.0.0.1:{port}{path}", token=token or real_token)


def test_match_list_is_readable(conn):
    res = get(conn, LIST)
    failure, readable = res.failure, mayhem_ids(res.body.decode()) is not None
    assert failure is None
    assert readable


def test_wrong_token_is_auth_failure(conn):
    failure = get(conn, LIST, token="wrong").failure
    assert failure == client.AUTH


def test_unknown_address_is_not_found(conn):
    failure = get(conn, "/no-such-address").failure
    assert failure == client.NOT_FOUND


def test_match_list_ignores_the_range(conn):
    """docs/design.md 14장 2번. 범위를 바꿔도 같은 목록이 온다.

    이 테스트가 깨지면 지난 판을 더 받을 길이 생긴 것이다.
    """
    same = get(conn, LIST).body == get(conn, LIST + "?begIndex=20&endIndex=39").body
    assert same
