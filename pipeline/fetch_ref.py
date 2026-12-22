"""증강 이름표와 챔피언 이름표를 패치마다 한 번 받아 원문 파일로 쓴다. docs/design.md 6-3.

쓰는 법: uv run python -m pipeline.fetch_ref [--data-dir 폴더]

받을 패치는 저장된 경기 상세의 gameVersion에서 읽는다. 데이터베이스에 기대지 않는다.
data/raw/ref/패치/ 에 파일이 이미 있으면 다시 받지 않는다. 받지 못한 파일은 쓰지 않고
기록만 남기므로 다음에 돌릴 때 다시 시도한다.
"""

import json
import sys
import time
import urllib.error
import urllib.request

from collector.store import Store, envelope
from pipeline.env import log, parser, setup_logging

# 커뮤니티드래곤은 패치마다 폴더를 따로 둔다. 폴더 이름이 내 자료의 패치 표기와 같다.
BASE = "https://raw.communitydragon.org/{patch}/plugins/rcp-be-lol-game-data/global/ko_kr/v1/"
FILES = {"ref_augments": "cherry-augments.json", "ref_champions": "champion-summary.json"}


def fetch(url):
    """(상태 번호, 받은 바이트)를 돌려준다. 닿지 못했으면 상태 번호가 None이다."""
    # 파이썬 기본 이름표로 요청하면 403이 온다. 브라우저를 흉내 내지 않고 스크립트라고 밝힌다.
    request = urllib.request.Request(url, headers={"User-Agent": "ref-fetch-script/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, b""
    except (urllib.error.URLError, TimeoutError):
        return None, b""


def patches(raw):
    """저장된 경기 상세에 나온 패치들. gameVersion의 앞 두 마디다."""
    found = set()
    for file in (raw / "lcu" / "game").glob("*.jsonl"):
        with file.open(encoding="ascii") as f:
            version = json.loads(json.loads(f.readline())["body"])["gameVersion"]
        found.add(".".join(version.split(".")[:2]))
    return sorted(found)


def is_table(body):
    """이름표로 쓸 수 있는 응답인가. 번호가 달린 줄의 목록이어야 한다."""
    try:
        rows = json.loads(body)
    except ValueError:
        return False
    return isinstance(rows, list) and bool(rows) and all("id" in row for row in rows)


def fetch_missing(store, fetch=fetch, now=time.time):
    """없는 이름표만 받는다. 받지 못한 것의 수를 돌려준다."""
    failed = 0
    for patch in patches(store.raw):
        for kind, name in FILES.items():
            file = store.raw / "ref" / patch / f"{kind}.jsonl"
            if file.exists():
                continue
            url = BASE.format(patch=patch) + name
            status, body = fetch(url)
            if status is None:
                log.warning("ref_failed unreachable patch=%s kind=%s", patch, kind)
            elif status != 200:
                log.warning("ref_failed status=%s patch=%s kind=%s", status, patch, kind)
            elif not is_table(body):
                log.warning("ref_failed bad_body patch=%s kind=%s", patch, kind)
            else:
                store.write_once(file, envelope(kind, url, status, body, now()))
                log.info("ref_saved patch=%s kind=%s bytes=%d", patch, kind, len(body))
                continue
            failed += 1
    return failed


def main():
    args = parser(__doc__).parse_args()
    setup_logging(args.data_dir)
    return 1 if fetch_missing(Store(args.data_dir)) else 0


if __name__ == "__main__":
    sys.exit(main())
