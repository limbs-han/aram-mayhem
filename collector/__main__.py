"""수집기를 켠다.

쓰는 법: uv run python -m collector [--data-dir 폴더] [--lockfile 파일]

실행 중에 생기는 파일은 전부 --data-dir 아래에 쓴다.
"""

import argparse
import logging
import msvcrt
import sys
import threading
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

from collector.loop import Collector
from collector.store import Store

REPO = Path(__file__).resolve().parent.parent
log = logging.getLogger("collector")


def default_data_dir():
    if getattr(sys, "frozen", False):  # 실행 파일로 묶여 돌 때는 실행 파일 옆에 쓴다
        return Path(sys.executable).resolve().parent / "data"
    return REPO / "data"


def parse_args(prog):
    parser = argparse.ArgumentParser(prog=prog, description=__doc__.splitlines()[0])
    parser.add_argument(
        "--data-dir", type=Path, default=default_data_dir(), help="data 폴더의 위치"
    )
    parser.add_argument(
        "--lockfile",
        type=Path,
        default=Path(r"C:\Riot Games\League of Legends\lockfile"),
        help="롤 클라이언트 설치 폴더의 lockfile",
    )
    return parser.parse_args()


def setup_logging(data_dir):
    logs = data_dir / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    file = RotatingFileHandler(
        logs / "collector.log", maxBytes=5_000_000, backupCount=3, encoding="utf-8"
    )
    handlers = [file, logging.StreamHandler()] if sys.stderr else [file]  # 창 없이 뜨면 화면이 없다
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=handlers
    )


def take_lock(store):
    """수집기 둘이 같은 파일에 쓰지 않게 막는다. 이미 돌고 있으면 None을 준다.

    돌려받은 파일을 잡고 있는 동안은 다른 수집기가 뜨지 않는다.
    """
    store.tmp.mkdir(parents=True, exist_ok=True)
    lock = (store.tmp / "collector.lock").open("w")
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        lock.close()
        return None
    for leftover in store.tmp.glob("*.tmp"):  # 지난번에 쓰다가 죽으며 남긴 임시 파일
        leftover.unlink()
    return lock


def log_crash(error):
    # 오류 글에는 응답 내용이 섞일 수 있어서 오류 이름과 일어난 자리만 남긴다.
    where = "".join(traceback.format_tb(error.__traceback__))
    log.error("crash %s\n%s", type(error).__name__, where)


def main():
    args = parse_args("collector")
    store = Store(args.data_dir)
    setup_logging(args.data_dir)
    lock = take_lock(store)
    if lock is None:
        log.info("already_running")
        return

    log.info("start data_dir=%s", args.data_dir)
    try:
        Collector(store, args.lockfile).run(threading.Event())
    except KeyboardInterrupt:
        log.info("stop")
    except Exception as error:  # noqa: BLE001 맨 바깥이다. 무엇으로 죽었든 기록에 남기고 끝낸다
        log_crash(error)
        sys.exit(1)  # 작업 스케줄러가 1분 뒤에 다시 띄운다


if __name__ == "__main__":
    main()
