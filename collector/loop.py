"""수집기 본체. docs/design.md 4장 "하는 일의 순서"대로 돈다.

1초에 한 번 step()이 돈다. 한 번에 롤 클라이언트로 보내는 요청은 많아야 하나라서
요청 사이가 저절로 1초씩 뜬다. 기록에는 응답 내용을 찍지 않는다.
"""

import logging
import time
from collections import Counter

from collector import client
from collector.store import CHECKS, day, envelope, mayhem_ids, parse, stamp

log = logging.getLogger("collector")

LIST = "/lol-match-history/v1/products/lol/current-summoner/matches"
PHASE = "/lol-gameflow/v1/gameflow-phase"
SESSION = "/lol-gameflow/v1/session"
EOG = "/lol-end-of-game/v1/eog-stats-block"
GAME_PATHS = {
    "game": "/lol-match-history/v1/games/{}",
    "timeline": "/lol-match-history/v1/game-timelines/{}",
}

LIVE_EVERY = 5  # 실시간 상태를 받는 간격
LIVE_TIMEOUT = 3  # 윈도우에서는 닫힌 포트의 접속 거부가 2초쯤 걸려서 돌아온다
GAME_GAP = 60  # 실시간 응답이 이만큼 없으면 그 판이 끝났다고 본다
LIST_EVERY = 60  # 평소에 전적 목록을 보는 간격
FAST_EVERY = 10  # 판이 끝난 직후에 다시 보는 간격
AFTER_GAME_FOR = 180  # 실시간 응답이 끊긴 뒤 이 동안은 FAST_EVERY로 본다
FAST_TRIES = 18  # 못 받은 응답을 FAST_EVERY 간격으로 다시 시도하는 횟수
RETRY_EVERY = 600  # 그 뒤로 못 받은 판을 다시 시도하는 간격
SUMMARY_EVERY = 3600  # 실패 종류별 횟수를 기록에 남기는 간격

REJECTED = "rejected"  # 200으로 왔지만 받은 판의 판정을 통과하지 못했다
STOP_REASON = "전적 목록 주소가 범위를 따르지 않아 가장 최근 목록 한 쪽만 본다"


class Collector:
    def __init__(self, store, lockfile, fetch=client.fetch, find_client=client.find_client):
        self.store = store
        self.lockfile = lockfile
        self.fetch = fetch
        self.find_client = find_client
        self.conn = None  # 롤 클라이언트의 포트와 암호. 요청이 실패하면 비우고 다시 읽는다

        # 저장된 전적 목록에 보인 대기열 2400 판. 이 가운데 파일이 없는 판이 못 받은 판이다.
        self.known, last_list = store.load_match_lists()
        self.last_body = {
            LIST: last_list
        }  # 주소마다 마지막으로 본 응답. 같으면 다시 저장하지 않는다
        self.have = set()  # 이번 실행에서 파일로 확인한 (종류, 경기 번호)
        self.tries = Counter()  # (종류, 경기 번호)마다 실패한 횟수
        self.next_try = {}
        self.rejected = set()  # 따로 남겨 둔 적이 있는 (종류, 경기 번호)
        self.new_games = set()  # 이번 실행 중에 목록에 새로 나타난 판
        self.saved = 0

        self.todo = []  # 이번 차례에 보낼 요청 (종류, 주소)
        self.poll_due = 0
        self.poll_busy = 0
        self.first_list = True
        self.backfilling = True

        self.live_due = 0
        self.live_up = False  # 바로 앞의 실시간 요청이 성공했는가. 참인 동안이 게임 중이다
        self.live_ok_at = None
        self.live_file = None
        self.live_lines = 0
        self.live_opened = False  # 지난 새 판 이후로 실시간 응답을 받은 적이 있는가
        self.live_failures = Counter()  # 지난 새 판 이후의 실시간 실패 종류별 횟수

        self.counts = Counter()
        self.state = {}
        self.summary_due = 0

    def run(self, stop):
        """stop이 켜질 때까지 1초에 한 번 돈다."""
        while not stop.is_set():
            self.step(time.time())
            stop.wait(1)

    def step(self, now):
        if now >= self.live_due:
            self.live_due = now + LIVE_EVERY
            self.live_tick(now)
        if now >= self.summary_due:
            if self.summary_due:  # 켠 직후에는 셀 것이 없다
                counts = sorted(self.counts.items())
                log.info("counts %s", " ".join(f"{c}.{r}={n}" for (c, r), n in counts))
            self.summary_due = now + SUMMARY_EVERY
        if now >= self.poll_due:
            self.plan_poll(now)
        if self.conn is None:
            return
        if self.todo:
            self.poll_one(*self.todo.pop(0), now)
        elif not self.live_up:  # 게임 중에는 받아서 붙이기만 한다
            key = self.next_missing(now)
            if key:
                self.fetch_game(key, now)
            elif self.backfilling and not self.first_list:
                self.backfilling = False
                missing = sum((kind, game_id) not in self.have for kind, game_id in self.keys())
                log.info("backfill_end saved=%d missing=%d", self.saved, missing)

    # 실시간 상태

    def live_tick(self, now):
        if self.live_file and now - self.live_ok_at > GAME_GAP:
            log.info("live_end file=%s lines=%d", self.live_file.name, self.live_lines)
            self.live_file = None
        res = self.fetch(client.LIVE_URL, timeout=LIVE_TIMEOUT)
        self.note("live", res.failure, res.status, res.detail)
        if res.failure:
            self.live_failures[res.failure] += 1
            if self.live_up:  # 방금 끊겼다. 판이 끝났을 수 있으니 전적 목록을 바로 본다
                self.live_up = False
                self.poll_due = now
            return
        if self.live_file is None:
            self.live_file = self.store.file("live", stamp(now))
            self.live_lines = 0
            log.info("live_start file=%s", self.live_file.name)
        self.store.append(self.live_file, envelope("live", client.LIVE_URL, 200, res.body, now))
        self.live_lines += 1
        self.live_ok_at = now
        self.live_up = self.live_opened = True

    # 전적 목록, 판 진행 상태, 결과 화면

    def plan_poll(self, now):
        after_game = (
            self.live_ok_at is not None
            and not self.live_up
            and now - self.live_ok_at < AFTER_GAME_FOR
        )
        slow = min(RETRY_EVERY, LIST_EVERY * 2**self.poll_busy)
        self.poll_due = now + (FAST_EVERY if after_game else slow)
        if self.conn is None:
            self.conn = self.find_client(self.lockfile)
            self.note("lcu", None if self.conn else client.REFUSED)
            if self.conn is None:
                return
        self.todo = [("gameflow", PHASE), ("gameflow", SESSION)]
        if not self.live_up:
            self.todo = [("match_list", LIST), *self.todo, ("eog", EOG)]

    def request(self, path):
        port, token = self.conn
        url = f"https://127.0.0.1:{port}{path}"
        res = self.fetch(url, token=token)
        # 접속 거부, 인증 실패, 응답 없이 끊긴 경우에는 다음 차례에 접속 정보를 처음부터 다시 읽는다.
        cut = res.failure == client.OTHER and res.status is None
        if res.failure in (client.REFUSED, client.AUTH) or cut:
            self.conn = None
            self.todo = []
        return url, res

    def poll_one(self, kind, path, now):
        url, res = self.request(path)
        if kind == "match_list":
            self.poll_busy = min(self.poll_busy + 1, 4) if res.failure == client.BUSY else 0
        if res.failure:
            self.note(path, res.failure, res.status, res.detail)
            return
        changed = res.body != self.last_body.get(path)
        self.last_body[path] = res.body
        line = envelope(kind, url, 200, res.body, now)
        if kind != "match_list":
            self.note(path)
            if changed:  # 받아 본 적 없는 응답이다. 해석하지 않고 저장만 한다
                self.store.append(self.store.file(kind, day(now)), line)
                log.info("saved kind=%s path=%s bytes=%d", kind, path, len(res.body))
            return
        ids = mayhem_ids(res.body.decode("utf-8", "surrogateescape"))
        if ids is None:  # 깨진 응답. 받은 글자는 따로 남긴다
            self.note(path, client.BROKEN, 200)
            if changed:
                self.store.write_once(self.store.file("rejected", f"{stamp(now)}_{kind}"), line)
            return
        self.note(path)
        if changed:
            self.store.write_once(self.store.file(kind, stamp(now)), line)
        log.info(
            "seen kind=match_list bytes=%d mayhem=%d saved=%d", len(res.body), len(ids), changed
        )
        self.saw_list(ids)

    def saw_list(self, ids):
        new = ids - self.known
        self.known |= ids
        if self.first_list:
            self.first_list = False
            to_fetch = sum(not self.check(key) for key in self.keys())
            log.info("backfill list_mayhem=%d to_fetch=%d stop=%s", len(ids), to_fetch, STOP_REASON)
            return
        for game_id in sorted(new):
            # 한 판 동안 실시간 통로가 한 번도 안 열렸으면 그 사실과 실패 종류별 횟수를 남긴다.
            live = "opened" if self.live_opened else "never_opened"
            failures = " ".join(f"{name}={n}" for name, n in sorted(self.live_failures.items()))
            log.info("new_game game_id=%d live=%s live_failures=[%s]", game_id, live, failures)
        if new:
            self.new_games |= new
            self.live_opened = False
            self.live_failures.clear()

    # 경기 상세와 시간대별 기록

    def keys(self):
        return [(kind, game_id) for game_id in self.known for kind in GAME_PATHS]

    def check(self, key):
        if key not in self.have and self.store.has(*key):
            self.have.add(key)
        return key in self.have

    def next_missing(self, now):
        """받을 차례가 된 못 받은 응답 하나. 최근 판부터 본다."""
        for game_id in sorted(self.known, reverse=True):
            for kind in GAME_PATHS:
                key = (kind, game_id)
                if self.next_try.get(key, 0) <= now and not self.check(key):
                    return key
        return None

    def fetch_game(self, key, now):
        kind, game_id = key
        url, res = self.request(GAME_PATHS[kind].format(game_id))
        lost = self.conn is None
        failure = res.failure
        if not failure:
            text = res.body.decode("utf-8", "surrogateescape")
            line = envelope(kind, url, 200, res.body, now, game_id)
            if CHECKS[kind](200, text, game_id):
                self.note(kind)
                self.store.write_once(self.store.file(kind, game_id), line)
                self.have.add(key)
                self.saved += 1
                self.log_saved(kind, game_id, res.body, now)
                return
            failure = client.BROKEN if parse(text) is None else REJECTED
            if (
                key not in self.rejected
            ):  # 받은 글자는 따로 남긴다. 같은 판으로 폴더를 채우지 않는다
                self.rejected.add(key)
                name = f"{stamp(now)}_{kind}_{game_id}"
                self.store.write_once(self.store.file("rejected", name), line)
        self.note(kind, failure, res.status, res.detail)
        if lost:  # 접속이 끊긴 것은 이 판의 시도로 세지 않는다
            return
        self.tries[key] += 1
        if failure == client.BUSY:  # 클라이언트가 바쁘면 간격을 늘린다
            delay = min(RETRY_EVERY, FAST_EVERY * 2 ** self.tries[key])
        else:
            delay = FAST_EVERY if self.tries[key] < FAST_TRIES else RETRY_EVERY
        self.next_try[key] = now + delay
        if self.tries[key] == FAST_TRIES:
            log.warning(
                "missed kind=%s game_id=%d tries=%d last=%s", kind, game_id, FAST_TRIES, failure
            )

    def log_saved(self, kind, game_id, body, now):
        parts = [f"saved kind={kind} game_id={game_id} bytes={len(body)}"]
        if kind == "game":
            # 판이 끝난 뒤 파일이 생기기까지 걸린 시간. 끝난 시각은 만들어진 시각에 길이를 더한 어림이다.
            data = parse(body)
            try:
                ended = data["gameCreation"] / 1000 + data["gameDuration"]
                parts.append(f"after_creation_plus_duration_s={now - ended:.0f}")
            except (KeyError, TypeError):
                pass
            if game_id in self.new_games and self.live_ok_at is not None:
                parts.append(f"after_live_end_s={now - self.live_ok_at:.0f}")
        log.info(" ".join(parts))

    def note(self, channel, failure=None, status=None, detail=""):
        """결과를 종류별로 세고, 상태가 바뀔 때만 한 줄을 남긴다."""
        result = failure or "ok"
        self.counts[channel, result] += 1
        if self.state.get(channel) != result:
            self.state[channel] = result
            why = f" status={status} detail={detail}" if failure else ""
            log.info("state channel=%s now=%s%s", channel, result, why)
