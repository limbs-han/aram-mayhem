"""두 통로에 요청을 보내고 실패를 종류별로 구분한다. docs/design.md 4장.

메모리를 읽지 않으며 127.0.0.1에만 접속한다.
"""

import base64
import re
import ssl
import subprocess
import urllib.error
import urllib.request
from dataclasses import dataclass, field

LIVE_URL = "https://127.0.0.1:2999/liveclientdata/allgamedata"

# 실패 종류. 기록에는 이 이름으로 남는다.
REFUSED = "refused"  # 접속 거부. 클라이언트나 게임이 꺼져 있다
AUTH = "auth"  # 인증 실패. 암호가 바뀌었다
NOT_FOUND = "not_found"  # 주소 없음. 아직 자료가 올라오지 않았거나 그런 주소가 없다
BUSY = "busy"  # 응답 지연, 서버 오류. 클라이언트가 바쁘다
BROKEN = "broken"  # 깨진 응답. JSON으로 읽히지 않는다. 받은 쪽에서 읽어 보고 붙인다
OTHER = "other"  # 위 어디에도 들지 않는다. 상태 번호나 오류 이름을 함께 남긴다

# 두 통로 모두 라이엇이 자체 발급한 인증서를 쓰므로 검증을 끈다. 접속 대상은 127.0.0.1뿐이다.
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


@dataclass
class Response:
    failure: str | None  # None이면 200으로 받았다
    status: int | None  # 응답이 오지 않았으면 None
    # 200일 때만 채운다. 오류 글이나 기록에 응답 내용이 딸려 나가지 않게 repr에서 뺀다.
    body: bytes = field(default=b"", repr=False)
    detail: str = ""  # 응답이 오지 않았을 때의 오류 이름


def fetch(url, token=None, timeout=10):
    request = urllib.request.Request(url)
    if token:
        auth = base64.b64encode(f"riot:{token}".encode()).decode()
        request.add_header("Authorization", f"Basic {auth}")
    try:
        with urllib.request.urlopen(request, context=CTX, timeout=timeout) as res:
            return Response(None if res.status == 200 else OTHER, res.status, res.read())
    except urllib.error.HTTPError as error:
        return Response(_status_failure(error.code), error.code)
    except OSError as error:
        reason = error.reason if isinstance(error, urllib.error.URLError) else error
        if isinstance(reason, ConnectionRefusedError):
            return Response(REFUSED, None)
        if isinstance(reason, TimeoutError):
            return Response(BUSY, None, detail="timeout")
        return Response(OTHER, None, detail=type(reason).__name__)


def _status_failure(status):
    if status in (401, 403):
        return AUTH
    if status == 404:
        return NOT_FOUND
    return BUSY if status >= 500 else OTHER


def find_client(lockfile):
    """롤 클라이언트의 포트와 암호를 읽는다. 클라이언트가 꺼져 있으면 None."""
    return read_lockfile(lockfile) or read_process_args()


def read_lockfile(lockfile):
    try:
        parts = lockfile.read_text().split(":")
        return parts[2], parts[3]
    except (OSError, IndexError):
        return None


def read_process_args():
    """lockfile이 없을 때 실행 중인 클라이언트 프로세스의 실행 인자에서 읽는다."""
    command = "(Get-CimInstance Win32_Process -Filter \"name='LeagueClientUx.exe'\").CommandLine"
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
            creationflags=subprocess.CREATE_NO_WINDOW,
        ).stdout
    except subprocess.TimeoutExpired:
        return None
    return parse_process_args(out)


def parse_process_args(text):
    port = re.search(r"--app-port=(\d+)", text)
    token = re.search(r"--remoting-auth-token=([\w-]+)", text)
    return (port.group(1), token.group(1)) if port and token else None
