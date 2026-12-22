"""원문 파일을 bronze.raw_response에 옮겨 넣는다. docs/design.md 6-1.

쓰는 법: uv run python -m pipeline.load [--data-dir 폴더] [--reset]

봉투 한 줄이 표의 한 줄이다. 기준 열은 원문 파일의 경로와 줄 번호다. 파일마다 이미 들어간
줄 수만큼 건너뛰고 그 뒤만 넣으므로 두 번 돌려도 줄 수가 같다. 수집기가 제자리 파일을
바꾸지 않고 뒤에 붙이기만 한다는 것에 기댄다.
--reset은 표를 비우고 원문 파일 전체를 다시 넣는다.
"""

import csv
import io
import json
import sys
import time

import psycopg2

from pipeline.env import connect, load_env, log, parser, setup_logging

DDL = """
create schema if not exists bronze;
create table if not exists bronze.raw_response (
    source_file text not null,
    line_no integer not null,
    kind text not null,
    game_id bigint,
    patch text,
    request text not null,
    status integer,
    collected_at timestamptz not null,
    body jsonb,
    loaded_at timestamptz not null default now(),
    primary key (source_file, line_no)
)
"""

# 넣을 줄을 먼저 받아 두는 임시 표. body는 아직 글자다.
STAGE = """
create temp table if not exists incoming (
    source_file text, line_no integer, kind text, game_id bigint, patch text,
    request text, status integer, collected_at timestamptz, body text
) on commit delete rows
"""

COPY = "copy incoming from stdin with (format csv)"

# body가 JSON으로 읽히는지는 PostgreSQL이 가린다. 안 읽히면 body만 비우고 줄은 넣는다.
# 줄 수가 원문과 같아야 빠진 줄이 없는지 셀 수 있기 때문이다. 원문은 파일에 그대로 있다.
INSERT = """
insert into bronze.raw_response
    (source_file, line_no, kind, game_id, patch, request, status, collected_at, body)
select source_file, line_no, kind, game_id, patch, request, status, collected_at,
       case when pg_input_is_valid(body, 'jsonb') then body::jsonb end
from incoming
returning body is null
"""


class BrokenLine(Exception):
    """봉투로 읽히지 않는 줄. 어느 파일의 몇째 줄인지만 담는다. 줄의 내용은 담지 않는다."""


def sendable(body):
    """PostgreSQL에 글자로 보낼 수 있는 body면 그대로, 아니면 None.

    수집기는 UTF-8이 아닌 바이트를 surrogateescape로 담는다. 그런 글자와 0번 글자는
    PostgreSQL의 글자 열에 들어가지 않는다.
    """
    if not isinstance(body, str) or "\x00" in body:
        return None
    try:
        body.encode("utf-8")
    except UnicodeEncodeError:
        return None
    return body


def read_rows(raw, file, skip=0):
    """파일에서 skip줄 뒤의 줄을 표의 줄로 바꾼다. (넣을 줄들, 온전한 줄 수)를 돌려준다.

    줄바꿈으로 끝나지 않은 마지막 줄은 수집기가 쓰는 중일 수 있어서 다음 차례로 미룬다.
    """
    name = file.relative_to(raw).as_posix()
    patch = name.split("/")[1] if name.startswith("ref/") else None  # 참고 자료는 패치마다 폴더다
    rows, whole = [], 0
    with file.open("rb") as f:
        for line_no, line in enumerate(f, start=1):
            if not line.endswith(b"\n"):
                break
            whole = line_no
            if line_no <= skip:
                continue
            try:
                env = json.loads(line)
                rows.append(
                    (
                        name,
                        line_no,
                        env["kind"],
                        env["game_id"],
                        patch,
                        env["request"],
                        env["status"],
                        env["collected_at"],
                        sendable(env["body"]),
                    )
                )
            except (ValueError, KeyError, TypeError):
                raise BrokenLine(f"{name}:{line_no}") from None
    return rows, whole


def load(conn, raw, reset=False):
    """raw 아래의 원문 파일을 전부 훑어 아직 없는 줄만 넣는다. 센 것들을 돌려준다."""
    with conn, conn.cursor() as cur:
        cur.execute(DDL)
        if reset:
            cur.execute("truncate bronze.raw_response")
        cur.execute("select source_file, max(line_no) from bronze.raw_response group by 1")
        done = dict(cur.fetchall())

    added = emptied = raw_lines = 0
    for file in sorted(raw.rglob("*.jsonl")):
        rows, whole = read_rows(raw, file, done.get(file.relative_to(raw).as_posix(), 0))
        raw_lines += whole
        if not rows:
            continue
        buffer = io.StringIO()
        csv.writer(buffer, lineterminator="\n").writerows(rows)
        buffer.seek(0)
        with conn, conn.cursor() as cur:  # 파일 하나가 트랜잭션 하나다
            cur.execute(STAGE)
            cur.copy_expert(COPY, buffer)
            cur.execute(INSERT)
            body_is_null = [row[0] for row in cur.fetchall()]
        added += len(body_is_null)
        emptied += sum(body_is_null)

    with conn, conn.cursor() as cur:
        cur.execute("select count(*) from bronze.raw_response")
        bronze_rows = cur.fetchone()[0]
    return {
        "added": added,  # 이번에 넣은 줄
        "emptied": emptied,  # 그 가운데 body가 JSON으로 읽히지 않아 비운 줄
        "raw_lines": raw_lines,  # 원문 파일의 온전한 줄
        "bronze_rows": bronze_rows,  # 표의 줄
    }


def run(data_dir, reset=False):
    """옮겨 넣고 기록을 남긴다. 성공이면 0. 실패는 종류를 구분해 기록하고 1을 준다.

    오류 글에는 응답 내용이 섞일 수 있어서 오류의 종류만 남긴다.
    """
    started = time.monotonic()
    try:
        conn = connect()
    except psycopg2.OperationalError:
        log.error("load_failed db_unreachable")
        return 1
    try:
        counts = load(conn, data_dir / "raw", reset)
    except BrokenLine as error:
        log.error("load_failed broken_line %s", error)
        return 1
    except psycopg2.Error as error:
        log.error("load_failed db_error %s %s", type(error).__name__, error.pgcode)
        return 1
    finally:
        conn.close()
    log.info(
        "load added=%d emptied=%d raw_lines=%d bronze_rows=%d reset=%d seconds=%.1f",
        *counts.values(),
        reset,
        time.monotonic() - started,
    )
    if counts["raw_lines"] != counts["bronze_rows"]:
        log.error("load_failed row_count_mismatch")
        return 1
    return 0


def main():
    args = parser(__doc__)
    args.add_argument("--reset", action="store_true", help="표를 비우고 전부 다시 넣는다")
    args = args.parse_args()
    load_env()
    setup_logging(args.data_dir)
    return run(args.data_dir, args.reset)


if __name__ == "__main__":
    sys.exit(main())
