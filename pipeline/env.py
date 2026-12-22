"""pipeline의 명령들이 함께 쓰는 것. 접속 정보, 기록, 명령줄 인자."""

import argparse
import logging
import os
import sys
from pathlib import Path

import psycopg2

REPO = Path(__file__).resolve().parent.parent
log = logging.getLogger("pipeline")


def load_env(file=REPO / ".env"):
    """.env의 KEY=VALUE 줄을 환경 변수로 올린다. 이미 있는 환경 변수가 이긴다."""
    if not file.is_file():
        return
    for line in file.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.lstrip().startswith("#"):
            os.environ.setdefault(key.strip(), value.strip())


def connect(dbname=None):
    return psycopg2.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ["POSTGRES_PORT"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        dbname=dbname or os.environ["POSTGRES_DB"],
    )


def parser(doc):
    """모든 명령이 받는 --data-dir. 실행 중에 생기는 파일은 전부 이 폴더 아래에 쓴다."""
    made = argparse.ArgumentParser(description=doc.splitlines()[0])
    made.add_argument("--data-dir", type=Path, default=REPO / "data", help="data 폴더의 위치")
    return made


def setup_logging(data_dir):
    logs = data_dir / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.FileHandler(logs / "pipeline.log", encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )
