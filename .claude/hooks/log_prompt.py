"""프롬프트를 보낼 때마다 logs/prompts.jsonl 끝에 한 줄을 덧붙인다.

Claude Code의 UserPromptSubmit 훅이 부른다. 훅은 표준 입력으로 JSON을 넘겨준다.
logs 폴더는 깃허브에 올라가지 않는다.
"""

import json
import sys
from datetime import datetime
from pathlib import Path

LOG = Path(__file__).resolve().parents[2] / "logs" / "prompts.jsonl"


def main():
    # 윈도우의 기본 글자 체계로 읽으면 한글이 깨지므로 바이트로 받아 UTF-8로 읽는다.
    event = json.load(sys.stdin.buffer)
    line = {
        "ts": datetime.now().astimezone().isoformat(timespec="seconds"),
        "session_id": event["session_id"],
        "prompt": event["prompt"],
    }
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
