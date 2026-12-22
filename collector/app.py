"""수집기를 시계 옆 아이콘과 함께 켠다. 실행 파일은 이 파일로 시작한다.

쓰는 법: uv run python -m collector.app [--data-dir 폴더] [--lockfile 파일]

아이콘을 누르면 메뉴가 나온다. 기록 폴더 열기, 컴퓨터 켤 때 함께 켜기, 끄기.
"""

import logging
import os
import subprocess
import sys
import threading
import winreg

import pystray
from PIL import Image, ImageDraw

from collector.__main__ import log_crash, parse_args, setup_logging, take_lock
from collector.loop import Collector
from collector.store import Store

TITLE = "증바람 수집기"
RESTART_AFTER = 60  # 수집기가 죽으면 이만큼 쉬고 다시 돈다
# 윈도우가 로그인할 때 띄울 프로그램을 적어 두는 자리. 이 사용자에게만 해당한다.
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "aram-mayhem-collector"
log = logging.getLogger("collector")


def autostart_on(command, name=RUN_NAME):
    """로그인할 때 이 명령이 뜨도록 적혀 있는지. 실행 파일을 옮겼으면 아니라고 답한다."""
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        try:
            return winreg.QueryValueEx(key, name)[0] == command
        except FileNotFoundError:
            return False


def set_autostart(on, command, name=RUN_NAME):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if on:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, command)
            return
        try:
            winreg.DeleteValue(key, name)
        except FileNotFoundError:
            pass


def keep_running(make, stop, wait=RESTART_AFTER):
    """수집기를 돌린다. 죽으면 기록하고 새로 만들어 다시 돌린다.

    새로 만든 수집기는 지난 판 받기부터 하므로 죽어 있던 동안의 판을 채운다.
    """
    while not stop.is_set():
        try:
            make().run(stop)
        except Exception as error:  # noqa: BLE001 무엇으로 죽었든 기록하고 다시 돈다
            log_crash(error)
            stop.wait(wait)


def draw_icon():
    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.ellipse((4, 4, 60, 60), fill=(40, 90, 160, 255))
    draw.ellipse((20, 20, 44, 44), fill=(235, 245, 255, 255))
    return image


def main():
    args = parse_args("collector.app")
    store = Store(args.data_dir)
    setup_logging(args.data_dir)
    lock = take_lock(store)
    if lock is None:
        log.info("already_running")
        return

    frozen = getattr(sys, "frozen", False)
    command = subprocess.list2cmdline([sys.executable, *sys.argv[1:]])
    stop = threading.Event()

    def work(icon):
        icon.visible = True
        keep_running(lambda: Collector(store, args.lockfile), stop)
        icon.stop()

    def toggle_autostart():
        set_autostart(not autostart_on(command), command)

    menu = pystray.Menu(
        pystray.MenuItem("기록 폴더 열기", lambda: os.startfile(args.data_dir)),
        pystray.MenuItem(
            "컴퓨터 켤 때 함께 켜기",
            toggle_autostart,
            checked=lambda item: autostart_on(command),
            enabled=frozen,  # 실행 파일로 돌 때만 적어 둘 명령이 정해진다
        ),
        pystray.MenuItem("끄기", lambda: stop.set()),
    )
    log.info("start data_dir=%s tray=1", args.data_dir)
    pystray.Icon(RUN_NAME, draw_icon(), TITLE, menu).run(work)
    log.info("stop")


if __name__ == "__main__":
    main()
