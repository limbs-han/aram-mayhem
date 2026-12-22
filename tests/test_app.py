"""아이콘 프로그램의 테스트. 아이콘을 띄우지 않고 그 뒤의 동작만 본다."""

import logging
import sys
import threading

from collector import app
from collector.__main__ import default_data_dir, take_lock
from collector.loop import Collector
from collector.store import Store
from fakes import FakeClient

TEST_NAME = "aram-mayhem-collector-test"  # 진짜 등록 이름을 건드리지 않는다


def test_autostart_writes_and_removes_the_command():
    try:
        assert not app.autostart_on("a.exe", TEST_NAME)
        app.set_autostart(True, "a.exe", TEST_NAME)
        assert app.autostart_on("a.exe", TEST_NAME)
        # 실행 파일을 옮기면 명령이 달라진다. 옛 자리를 가리키는 등록은 꺼진 것으로 본다.
        assert not app.autostart_on("b.exe", TEST_NAME)
        app.set_autostart(False, "a.exe", TEST_NAME)
        assert not app.autostart_on("a.exe", TEST_NAME)
        app.set_autostart(False, "a.exe", TEST_NAME)  # 없는 것을 꺼도 죽지 않는다
    finally:
        app.set_autostart(False, "a.exe", TEST_NAME)


def test_data_dir_is_next_to_the_exe_when_frozen(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "collector.exe"))
    assert default_data_dir() == tmp_path / "data"


def test_second_lock_is_refused_until_the_first_is_released(tmp_path):
    store = Store(tmp_path)
    first = take_lock(store)
    assert first is not None
    assert take_lock(store) is None
    first.close()
    again = take_lock(store)
    assert again is not None
    again.close()


def test_run_stops_when_asked(tmp_path):
    fake = FakeClient()
    fake.conn = None
    collector = Collector(Store(tmp_path), tmp_path / "lockfile", fake.fetch, fake.find)
    stop = threading.Event()
    stop.set()
    collector.run(stop)
    assert fake.calls == []


def test_crashed_collector_is_replaced_and_the_message_is_not_logged(caplog):
    stop = threading.Event()
    made = []

    message = "FakePlayer01"  # 오류 글에 응답 내용이 섞여 온 경우를 흉내 낸다

    class Broken:
        def run(self, stop):
            raise ValueError(message)

    class Stopper:
        def run(self, stop):
            stop.set()

    def make():
        made.append(1)
        return Broken() if len(made) == 1 else Stopper()

    with caplog.at_level(logging.INFO, logger="collector"):
        app.keep_running(make, stop, wait=0)

    assert len(made) == 2
    assert "crash ValueError" in caplog.text
    assert "FakePlayer01" not in caplog.text
