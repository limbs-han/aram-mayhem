"""응답을 봉투에 담아 원문 파일로 쓰고, 받은 판을 파일로 판정한다. docs/design.md 5장."""

import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path

MAYHEM_QUEUE = 2400

FOLDERS = {
    "match_list": "lcu/match_list",  # 내용이 달라질 때마다 파일 하나
    "game": "lcu/game",  # 경기 번호마다 파일 하나
    "timeline": "lcu/timeline",  # 경기 번호마다 파일 하나
    "gameflow": "lcu/gameflow",  # 날짜마다 파일 하나
    "eog": "lcu/eog",  # 날짜마다 파일 하나
    "live": "live",  # 한 판마다 파일 하나
    "rejected": "rejected",  # 깨졌거나 판정을 통과하지 못해 제자리에 두지 않는 응답
}


def stamp(at):
    """파일 이름에 쓰는 시각. 세계 표준시다."""
    return datetime.fromtimestamp(at, UTC).strftime("%Y%m%dT%H%M%S_%fZ")


def day(at):
    return datetime.fromtimestamp(at, UTC).strftime("%Y-%m-%d")


def envelope(kind, request, status, body, at, game_id=None):
    """응답 하나를 봉투에 담은 한 줄.

    body는 해석하지 않은 글자 그대로다. UTF-8이 아닌 바이트가 섞여 와도
    surrogateescape로 담으므로 같은 방식으로 되돌리면 받은 바이트가 그대로 나온다.
    """
    line = {
        "collected_at": datetime.fromtimestamp(at, UTC).isoformat(timespec="microseconds"),
        "kind": kind,
        "request": request,
        "game_id": game_id,
        "status": status,
        "body": body.decode("utf-8", "surrogateescape"),
    }
    return json.dumps(line) + "\n"


def parse(text):
    try:
        return json.loads(text)
    except (ValueError, TypeError):
        return None


def game_ok(status, text, game_id):
    """경기 상세를 받았다고 보는 조건. docs/design.md 5장 "받은 판의 판정"."""
    data = parse(text)
    return (
        status == 200
        and isinstance(data, dict)
        and data.get("gameId") == game_id
        and isinstance(data.get("participants"), list)
        and len(data["participants"]) == 10
    )


def timeline_ok(status, text, game_id):
    """시간대별 기록을 받았다고 보는 조건. 응답 안에 경기 번호가 없어서 번호는 견주지 못한다."""
    data = parse(text)
    return (
        status == 200
        and isinstance(data, dict)
        and isinstance(data.get("frames"), list)
        and len(data["frames"]) >= 1
    )


CHECKS = {"game": game_ok, "timeline": timeline_ok}


def mayhem_ids(text):
    """전적 목록 응답에서 대기열 2400 판의 경기 번호를 꺼낸다. 읽히지 않으면 None."""
    try:
        games = json.loads(text)["games"]["games"]
        return {game["gameId"] for game in games if game["queueId"] == MAYHEM_QUEUE}
    except (ValueError, TypeError, KeyError):
        return None


class Store:
    def __init__(self, data_dir):
        self.raw = Path(data_dir) / "raw"
        self.tmp = Path(data_dir) / "tmp"

    def file(self, kind, name):
        return self.raw / FOLDERS[kind] / f"{name}.jsonl"

    def write_once(self, file, line):
        """임시 자리에 다 쓴 뒤에 제자리로 옮긴다. 쓰다가 죽어도 반쪽 파일이 제자리에 남지 않는다."""
        self.tmp.mkdir(parents=True, exist_ok=True)
        file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.tmp / f"{uuid.uuid4().hex}.tmp"
        with tmp.open("wb") as f:
            f.write(line.encode("ascii"))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, file)

    def append(self, file, line):
        file.parent.mkdir(parents=True, exist_ok=True)
        with file.open("ab") as f:
            f.write(line.encode("ascii"))

    def has(self, kind, game_id):
        """그 판의 경기 상세나 시간대별 기록을 받았는가. 장부가 아니라 저장된 파일로 판정한다."""
        try:
            with self.file(kind, game_id).open(encoding="ascii") as f:
                saved = json.loads(f.readline())
        except (OSError, ValueError):
            return False
        return CHECKS[kind](saved.get("status"), saved.get("body"), game_id)

    def load_match_lists(self):
        """저장된 전적 목록 전부에서 대기열 2400 판의 번호를 모은다. 가장 최근 목록의 body도 돌려준다."""
        ids, last_body = set(), None
        for file in sorted((self.raw / FOLDERS["match_list"]).glob("*.jsonl")):
            with file.open(encoding="ascii") as f:
                body = json.loads(f.readline())["body"]
            ids |= mayhem_ids(body) or set()
            last_body = body.encode("utf-8", "surrogateescape")
        return ids, last_body
