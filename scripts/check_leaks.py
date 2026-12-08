"""커밋 전 검사. 다른 사람 닉네임과 계정 번호가 커밋에 섞이는 것을 막는다.

규칙은 docs/design.md 10장에서 정했다.

1. 올리지 않는 경로가 커밋에 들어 있으면 막는다. .gitignore가 빠졌을 때를 대비한 두 번째 문이다.
2. 계정 고유 번호 모양의 글자를 막는다. 숫자와 영문자를 줄표로 다섯 덩이로 이은 36자다.
3. JSON 안에서 사람 정보 항목에 값이 들어 있으면 막는다.

2번과 3번은 예시 파일용으로 정해 둔 가짜 값만 통과시킨다.
걸린 값은 화면에 찍지 않는다. 파일, 줄 번호, 규칙 이름만 알린다.

쓰는 법: python scripts/check_leaks.py 파일 [파일 ...]
"""

import re
import sys
from pathlib import Path

# 규칙 1. .gitignore에 적힌 것과 같은 목록이다.
BLOCKED_DIRS = ("data/", "private/", "logs/")
BLOCKED_FILES = ("CLAUDE.local.md", ".claude/settings.local.json")

# 규칙 2. 계정 고유 번호 모양.
ID_SHAPE = re.compile(
    r"(?<![0-9A-Za-z-])[0-9A-Za-z]{8}(?:-[0-9A-Za-z]{4}){3}-[0-9A-Za-z]{12}(?![0-9A-Za-z-])"
)

# 규칙 3. 사람 정보 항목과 그 값. 봉투의 body처럼 JSON이 글자로 한 번 더 싸여
# 따옴표 앞에 역슬래시가 붙은 경우도 잡는다.
PERSON_VALUE = re.compile(
    r'\\*"(gameName|tagLine|puuid|summonerId)\\*"\s*:\s*(?:\\*"(.*?)\\*"|(-?\d+))'
)

# 예시 파일용 가짜 값. 테스트용 예시 파일을 만드는 스크립트도 이 모양만 쓴다.
FAKE_VALUES = {
    "gameName": re.compile(r"FakePlayer\d{2}"),
    "tagLine": re.compile(r"FAKE"),
    "puuid": re.compile(r"00000000-0000-0000-0000-\d{12}"),
    "summonerId": re.compile(r"[1-9]\d?"),
}

HOW_TO_FIX = """
커밋을 막았다. 걸린 값은 일부러 보여 주지 않는다.
- blocked-path: 깃허브에 올리지 않는 경로다. git restore --staged 로 커밋에서 뺀다.
- id-shape: 계정 고유 번호 모양의 글자다. 가짜 값 00000000-0000-0000-0000-000000000001 꼴로 바꾼다.
- person-value: 사람 정보 항목에 값이 있다. gameName은 FakePlayer01, tagLine은 FAKE,
  summonerId는 1부터 99로 바꾼다."""


def is_blocked_path(path):
    path = path.replace("\\", "/")
    name = path.rsplit("/", 1)[-1]
    if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
        return True
    return path.startswith(BLOCKED_DIRS) or path in BLOCKED_FILES


def scan_text(text):
    """걸린 곳을 (줄 번호, 규칙 이름, 설명)으로 모은다. 걸린 값 자체는 담지 않는다."""
    found = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        if any(not FAKE_VALUES["puuid"].fullmatch(m.group()) for m in ID_SHAPE.finditer(line)):
            found.append((line_no, "id-shape", "계정 고유 번호 모양의 글자"))
        keys = set()
        for key, text_value, number_value in PERSON_VALUE.findall(line):
            value = text_value or number_value
            if value not in ("", "0") and not FAKE_VALUES[key].fullmatch(value):
                keys.add(key)
        for key in sorted(keys):
            found.append((line_no, "person-value", f"{key}에 가짜가 아닌 값"))
    return found


def read_text(file):
    raw = file.read_bytes()
    # 윈도우 PowerShell의 > 는 UTF-16으로 쓴다. UTF-8로만 읽으면 그런 파일을 통째로 놓친다.
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    return raw.decode("utf-8", errors="replace")


def main(paths):
    sys.stdout.reconfigure(encoding="utf-8")
    problems = []
    for path in paths:
        shown = path.replace("\\", "/")
        if is_blocked_path(path):
            problems.append(f"{shown}: [blocked-path] 깃허브에 올리지 않는 경로")
            continue
        file = Path(path)
        if not file.is_file():
            continue
        for line_no, rule, what in scan_text(read_text(file)):
            problems.append(f"{shown}:{line_no}: [{rule}] {what}")
    if problems:
        print("\n".join(problems))
        print(HOW_TO_FIX)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
