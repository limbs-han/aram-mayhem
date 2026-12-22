"""접속과 실패 구분 collector/client.py의 테스트. 롤 클라이언트 없이 돈다.

내 컴퓨터 안에 작은 서버를 띄워 상태 번호별 응답을 흉내 낸다.
"""

import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from collector import client

BODY = b'{"a": 1}'


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/slow":
            time.sleep(1)
        if self.path == "/secret" and self.headers["Authorization"] != "Basic cmlvdDpwdw==":
            self.send_response(401)
            self.end_headers()
            return
        status = int(self.path[1:]) if self.path[1:].isdigit() else 200
        self.send_response(status)
        self.end_headers()
        if status == 200:
            self.wfile.write(BODY)

    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()


def test_ok(server):
    assert client.fetch(f"{server}/200") == client.Response(None, 200, BODY)


def test_token_is_sent(server):
    assert client.fetch(f"{server}/secret", token="pw").failure is None  # 테스트용 가짜 암호
    assert client.fetch(f"{server}/secret", token="old").failure == client.AUTH


@pytest.mark.parametrize(
    "status, failure",
    [
        (401, client.AUTH),
        (403, client.AUTH),
        (404, client.NOT_FOUND),
        (500, client.BUSY),
        (503, client.BUSY),
        (400, client.OTHER),
        (204, client.OTHER),
    ],
)
def test_status_failures(server, status, failure):
    res = client.fetch(f"{server}/{status}")
    assert (res.failure, res.status, res.body) == (failure, status, b"")


def test_slow_response_is_busy(server):
    res = client.fetch(f"{server}/slow", timeout=0.2)
    assert (res.failure, res.status) == (client.BUSY, None)


def test_closed_port_is_refused():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    res = client.fetch(f"http://127.0.0.1:{port}/", timeout=3)
    assert (res.failure, res.status) == (client.REFUSED, None)


def test_read_lockfile(tmp_path):
    lockfile = tmp_path / "lockfile"
    assert client.read_lockfile(lockfile) is None
    lockfile.write_text("LeagueClient:1234:54321:pw:https")
    assert client.read_lockfile(lockfile) == ("54321", "pw")
    lockfile.write_text("LeagueClient:12")  # 쓰는 중에 읽었다
    assert client.read_lockfile(lockfile) is None


def test_parse_process_args():
    args = '"C:/x/LeagueClientUx.exe" "--remoting-auth-token=ab-c_1" "--app-port=54321"'
    assert client.parse_process_args(args) == ("54321", "ab-c_1")
    assert client.parse_process_args("") is None


def test_find_client_falls_back_to_process_args(tmp_path, monkeypatch):
    def fake_run(*args, **kwargs):
        out = "--app-port=7 --remoting-auth-token=pw"
        return subprocess.CompletedProcess(args, 0, stdout=out)

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert client.find_client(tmp_path / "no_lockfile") == ("7", "pw")
