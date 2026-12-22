"""테스트용 가짜 응답. 실제 응답을 복사하지 않고 여기서 만든다.

사람 정보는 scripts/check_leaks.py의 FAKE_VALUES 모양만 쓴다.
"""

import json

from collector import client

MAYHEM = 2400


def fake_player(n):
    return {
        "gameName": f"FakePlayer{n:02d}",
        "tagLine": "FAKE",
        "puuid": f"00000000-0000-0000-0000-{n:012d}",
        "summonerId": n,
    }


def fake_game(game_id, people=10):
    return {
        "gameId": game_id,
        "queueId": MAYHEM,
        "gameCreation": 1_800_000_000_000,
        "gameDuration": 900,
        "participants": [{"participantId": n, "teamId": 100 + 100 * (n > 5)} for n in range(1, 11)][
            :people
        ],
        "participantIdentities": [
            {"participantId": n, "player": fake_player(n)} for n in range(1, people + 1)
        ],
    }


def fake_timeline(frames=3):
    return {"frames": [{"timestamp": n * 60000, "events": []} for n in range(frames)]}


def fake_list(games):
    """games는 (경기 번호, 대기열 번호)의 목록이다. 실제 목록처럼 사람 정보는 나 하나만 넣는다."""
    return {
        "games": {
            "games": [
                {
                    "gameId": game_id,
                    "queueId": queue,
                    "participantIdentities": [{"player": fake_player(1)}],
                }
                for game_id, queue in games
            ]
        }
    }


def ok(data):
    return client.Response(None, 200, json.dumps(data).encode())


class FakeClient:
    """롤 클라이언트와 게임 흉내. 주소마다 돌려줄 응답을 routes에 넣어 둔다."""

    def __init__(self):
        self.conn = ("1111", "token-a")  # None이면 클라이언트가 꺼져 있다
        self.routes = {}
        self.live = None  # None이면 게임이 꺼져 있다
        self.calls = []
        self.finds = 0

    def find(self, lockfile):
        self.finds += 1
        return self.conn

    def fetch(self, url, token=None, timeout=10):
        if url == client.LIVE_URL:
            return self.live or client.Response(client.REFUSED, None)
        path = "/" + url.split("/", 3)[3]
        self.calls.append(path)
        if self.conn is None or not url.startswith(f"https://127.0.0.1:{self.conn[0]}/"):
            return client.Response(client.REFUSED, None)
        if token != self.conn[1]:
            return client.Response(client.AUTH, 401)
        answer = self.routes.get(path, client.Response(client.NOT_FOUND, 404))
        return answer() if callable(answer) else answer

    def add_game(self, game_id):
        self.routes[f"/lol-match-history/v1/games/{game_id}"] = ok(fake_game(game_id))
        self.routes[f"/lol-match-history/v1/game-timelines/{game_id}"] = ok(fake_timeline())
