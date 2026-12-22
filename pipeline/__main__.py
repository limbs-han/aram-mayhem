"""가공을 한 번 돌린다. 옮겨 넣기, dbt로 표 만들기, 검사 순서다. docs/design.md 7장.

쓰는 법: uv run python -m pipeline [--data-dir 폴더] [--reset]

dbt가 만드는 폴더와 기록은 전부 --data-dir 아래에 쓴다. 정리 층에 닉네임이 있어서
dbt의 기록에 닉네임이 찍힐 수 있기 때문이다.
--reset은 bronze를 비우고 원문 파일 전체를 다시 넣은 뒤에 가공한다.
"""

import json
import subprocess
import sys
import time

from pipeline import load
from pipeline.env import REPO, load_env, log, parser, setup_logging


def build(data_dir):
    """표를 만들고 검사한다. 통과하지 못한 표와 검사의 이름을 기록에 남긴다. 성공이면 0."""
    project = str(REPO / "dbt")
    target = data_dir / "dbt" / "target"
    # 따로 띄우는 이유. 한국어 윈도우에서 dbt가 설정 파일을 cp949로 읽다가 죽는다.
    # -X utf8은 파이썬을 켤 때만 줄 수 있다.
    done = subprocess.run(
        [sys.executable, "-X", "utf8", "-c", "from dbt.cli.main import cli; cli()", "build"]
        + ["--project-dir", project, "--profiles-dir", project]
        + ["--target-path", str(target), "--log-path", str(data_dir / "logs" / "dbt")],
        check=False,
    )
    if done.returncode == 0:
        return 0
    # 오류 글에는 표의 값이 섞일 수 있어서 이름과 상태만 남긴다.
    try:
        results = json.loads((target / "run_results.json").read_text(encoding="utf-8"))["results"]
    except (OSError, ValueError, KeyError):
        log.error("build_failed no_results exit=%d", done.returncode)
        return 1
    for result in results:
        if result["status"] not in ("success", "pass"):
            log.error("build_failed %s %s", result["status"], result["unique_id"])
    return 1


def main():
    args = parser(__doc__)
    args.add_argument("--reset", action="store_true", help="bronze를 비우고 전부 다시 넣는다")
    args = args.parse_args()
    load_env()
    setup_logging(args.data_dir)

    started = time.monotonic()
    if load.run(args.data_dir, args.reset):
        return 1
    loaded = time.monotonic()
    failed = build(args.data_dir)
    log.info(
        "pipeline ok=%d load_seconds=%.1f build_seconds=%.1f",
        not failed,
        loaded - started,
        time.monotonic() - loaded,
    )
    return failed


if __name__ == "__main__":
    sys.exit(main())
