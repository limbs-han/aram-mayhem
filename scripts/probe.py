"""증강 칼바람에서 두 통로가 실제로 무엇을 주는지 확인하는 스크립트.

1. 롤 클라이언트 로컬 API: 지난 전적과 방금 끝난 판의 기록
2. 라이브 클라이언트 API: 게임 중 실시간 상태

받은 응답은 data/probe_output 폴더에 원본 그대로 저장한다.
메모리를 읽지 않으며, 내 컴퓨터 안의 주소(127.0.0.1)에만 접속한다.
"""

import base64
import json
import re
import ssl
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

OUT = Path(__file__).parent.parent / "data" / "probe_output"
LOCKFILE = Path(r"C:\Riot Games\League of Legends\lockfile")
MAYHEM_QUEUE = 2400
LIVE_URL = "https://127.0.0.1:2999/liveclientdata/allgamedata"

# 두 통로 모두 라이엇이 자체 발급한 인증서를 쓰므로 검증을 끈다. 접속 대상은 127.0.0.1뿐이다.
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

summary = []


def say(line=""):
    print(line, flush=True)
    summary.append(line)


def get_json(url, token=None):
    req = urllib.request.Request(url)
    if token:
        auth = base64.b64encode(f"riot:{token}".encode()).decode()
        req.add_header("Authorization", f"Basic {auth}")
    try:
        with urllib.request.urlopen(req, context=CTX, timeout=5) as res:
            return json.loads(res.read().decode("utf-8"))
    except (OSError, ValueError):  # 접속 실패, 404, 빈 응답
        return None


def find_client():
    """실행 중인 롤 클라이언트의 포트와 접속 암호를 찾는다. 없으면 None."""
    if LOCKFILE.exists():
        parts = LOCKFILE.read_text().split(":")
        return parts[2], parts[3]
    cmd = "(Get-CimInstance Win32_Process -Filter \"name='LeagueClientUx.exe'\").CommandLine"
    out = subprocess.run(
        ["powershell", "-NoProfile", "-Command", cmd], capture_output=True, text=True, check=False
    ).stdout
    port = re.search(r"--app-port=(\d+)", out)
    token = re.search(r"--remoting-auth-token=([\w-]+)", out)
    return (port.group(1), token.group(1)) if port and token else None


def save(name, data):
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def find_keys(data, words, path="", found=None):
    """이름에 words 중 하나가 들어간 항목의 위치와 예시 값을 모은다."""
    found = {} if found is None else found
    if isinstance(data, dict):
        for key, value in data.items():
            here = f"{path}.{key}" if path else key
            if any(w in key.lower() for w in words) and here not in found:
                found[here] = value if not isinstance(value, (dict, list)) else type(value).__name__
            find_keys(value, words, here, found)
    elif isinstance(data, list):
        for item in data:
            find_keys(item, words, path + "[]", found)
    return found


def report(title, data):
    say(f"\n[{title}]")
    for label, words in (("증강", ["augment"]), ("승패", ["win", "result"])):
        found = find_keys(data, words)
        say(f"  {label} 관련 항목: {len(found)}개")
        for where, sample in list(found.items())[:15]:
            say(f"    {where} = {sample!r}")


def check_history(lcu):
    """게임을 하지 않아도 지금 바로 확인할 수 있는 부분: 지난 전적."""
    data = lcu("/lol-match-history/v1/products/lol/current-summoner/matches?begIndex=0&endIndex=19")
    if data is None:
        say("전적 목록을 받지 못했습니다.")
        return
    save("lcu_matches_list.json", data)
    games = data.get("games", {}).get("games", [])
    queues = [g.get("queueId") for g in games]
    say(f"최근 전적 {len(games)}판의 대기열 번호: {queues}")
    mayhem = [g for g in games if g.get("queueId") == MAYHEM_QUEUE]
    if not mayhem:
        say(f"최근 전적에 증강 칼바람(대기열 {MAYHEM_QUEUE})이 없습니다.")
        return
    say(f"증강 칼바람 {len(mayhem)}판을 찾았습니다.")
    fetch_game(lcu, max(g["gameId"] for g in mayhem), "지난 판")


def fetch_game(lcu, game_id, label, wait=0):
    """경기 상세와 시간대별 기록을 받는다. 방금 끝난 판은 늦게 올라오므로 wait초까지 기다린다."""
    deadline = time.time() + wait
    while True:
        game = lcu(f"/lol-match-history/v1/games/{game_id}")
        if game or time.time() > deadline:
            break
        time.sleep(10)
    if not game:
        say(f"\n[{label} 경기 상세] 받지 못했습니다. 경기 번호 {game_id}")
        return
    save(f"lcu_game_{game_id}.json", game)
    report(f"{label} 경기 상세", game)
    say(f"  참가자 수: {len(game.get('participants', []))}")
    timeline = lcu(f"/lol-match-history/v1/game-timelines/{game_id}")
    if timeline:
        save(f"lcu_timeline_{game_id}.json", timeline)
        say(f"  시간대별 기록: 받음, {len(timeline.get('frames', []))}개 구간")
    else:
        say("  시간대별 기록: 받지 못함")


def main():
    sys.stdout.reconfigure(errors="replace")
    OUT.mkdir(parents=True, exist_ok=True)

    print("롤 클라이언트를 찾는 중입니다. 꺼져 있으면 켜고 로그인하세요.")
    while not (client := find_client()):
        time.sleep(3)
    port, token = client

    def lcu(path):
        return get_json(f"https://127.0.0.1:{port}{path}", token)

    while lcu("/lol-summoner/v1/current-summoner") is None:
        time.sleep(3)
    say("롤 클라이언트에 연결했습니다.")
    check_history(lcu)

    print("\n이제 증강 칼바람 한 판을 하세요. 끝나면 자동으로 정리하고 종료합니다.")
    print("중간에 그만두려면 Ctrl+C를 누르세요.\n")
    game_id, snapshots, last_phase, last_snap = None, 0, None, None
    live_file = OUT / "live_allgamedata.jsonl"
    try:
        while True:
            phase = lcu("/lol-gameflow/v1/gameflow-phase")
            if phase != last_phase:
                print(f"상태: {phase}")
                last_phase = phase
            if phase == "InProgress":
                if game_id is None:
                    session = lcu("/lol-gameflow/v1/session") or {}
                    save("lcu_gameflow_session.json", session)
                    game_id = session.get("gameData", {}).get("gameId")
                snap = get_json(LIVE_URL)
                if snap:
                    with live_file.open("a", encoding="utf-8") as f:
                        f.write(json.dumps(snap, ensure_ascii=False) + "\n")
                    snapshots, last_snap = snapshots + 1, snap
                time.sleep(5)
            elif game_id and phase not in (None, "Reconnect"):
                break
            else:
                time.sleep(2)
    except KeyboardInterrupt:
        print("중단했습니다.")

    if last_snap:
        say(f"\n게임 중 실시간 상태를 {snapshots}번 저장했습니다.")
        report("라이브 클라이언트 API", last_snap)
        say(f"  최상위 항목: {list(last_snap)}")
        say(f"  게임 모드: {last_snap.get('gameData', {}).get('gameMode')}")
        events = [e.get("EventName") for e in last_snap.get("events", {}).get("Events", [])]
        say(f"  사건 종류: {sorted(set(events))}")
    if game_id:
        for _ in range(12):  # 결과 화면이 뜰 때까지 최대 1분
            eog = lcu("/lol-end-of-game/v1/eog-stats-block")
            if eog:
                save("lcu_eog_stats.json", eog)
                report("게임 종료 결과 화면", eog)
                break
            time.sleep(5)
        else:
            say("\n[게임 종료 결과 화면] 받지 못했습니다.")
        fetch_game(lcu, game_id, "방금 끝난 판", wait=180)

    (OUT / "summary.txt").write_text("\n".join(summary), encoding="utf-8")
    print(f"\n요약을 {OUT / 'summary.txt'} 에 저장했습니다.")


if __name__ == "__main__":
    main()
