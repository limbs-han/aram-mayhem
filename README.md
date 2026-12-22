# 증바람 데이터 파이프라인

내 증바람 판에서 흐르는 데이터를 내 컴퓨터에서 자동으로 모으고, 저장하고, 가공해서 통계 화면으로 보여 주는 개인 데이터 파이프라인이다.

프로그램을 켜 두고 한 판 하면 손대지 않아도 데이터가 쌓이고 화면이 바뀌는 것이 목표다.

## 지금 상태

| 단계 | 내용 | 상태 |
|---|---|---|
| 의도, 조사, 설계 | [docs](docs) 폴더의 문서 세 편 | 끝났다 |
| 통로 확인 | 확인용 스크립트로 실제 응답 세 종류를 받아 봤다 | 끝났다 |
| 개발 환경 | 커밋 전 검사, 테스트, 리뷰 기준 | 끝났다 |
| 1단계 | 수집기가 원문을 파일로 저장한다 | 아직 |
| 2단계 | PostgreSQL과 dbt로 가공하고 통계 화면까지 간다 | 아직 |
| 3단계 | 실시간 자료, 전적 사이트 모양 페이지 같은 살 붙이기 | 아직 |

단계별 완료 기준은 [docs/design.md](docs/design.md) 13장에 있다.

## 흐름

```mermaid
flowchart LR
    A[롤 클라이언트 로컬 API] --> C[수집기]
    B[라이브 클라이언트 API] --> C
    R[참고 자료 사이트] --> C
    C --> F[원문 파일 data/raw]
    F --> L[옮겨 넣기]
    L --> BR[bronze 원본 층]
    BR --> SI[silver 정리 층]
    SI --> GO[gold 통계 층]
    GO --> S1[공개 화면]
```

- 원문 파일이 기준이다. 데이터베이스는 원문 파일에서 언제든 다시 만들 수 있는 사본이다.
- 수집은 데이터베이스에 기대지 않는다. 데이터베이스가 꺼져 있어도 원문은 쌓인다.
- 게임 중에는 받아서 파일 끝에 붙이기만 한다. 가공과 검사는 게임이 끝난 뒤에 돈다.

## 도구를 고른 기준

문제 크기에 알맞은 도구를 쓴다. 하루에 많아야 수십 판이고, 만드는 곳도 쓰는 곳도 한 군데다.

| 도구 | 하는 일 |
|---|---|
| Python 수집기 | 두 통로에 요청을 보내고 응답을 받은 글자 그대로 파일에 쓴다 |
| PostgreSQL | 표로 저장하고 조회한다 |
| dbt | 조회문으로 표를 만들고, 만든 표를 검사한다 |
| Grafana | 데이터베이스를 읽어 그래프 화면을 그린다 |
| Docker Compose | PostgreSQL과 Grafana를 설정 파일 하나로 띄운다 |

Kafka, Spark, Airflow는 쓰지 않는다. 이 도구들이 필요해지는 조건은 [docs/design.md](docs/design.md) 2장에 적었다.

## 저장소에 없는 것

**다른 사람의 닉네임과 계정 번호.** 원본 응답에는 같은 판에 있던 사람들의 닉네임과 계정 번호가 들어 있다. 원본은 `data` 폴더에만 두고 올리지 않는다. 통계 층과 화면에는 이 값들이 없다. 실수로 커밋하는 일은 커밋 전 검사가 막는다.

**증강별 승률.** 라이엇 정책에 제품이 증강 승률을 보여 주면 안 된다는 문구가 있다. 그래서 증강별로 묶은 승률은 내 컴퓨터에서만 보고, 그 조회문과 화면 정의는 이 저장소에 두지 않는다. 공개 화면은 챔피언별 승률, 증강 선택 비율 비교, 한 판의 골드와 처치 흐름을 보여 준다.

막는 장치는 [docs/design.md](docs/design.md) 10장에 있다.

## 돌려 보기

Python 3.12 이상과 [uv](https://docs.astral.sh/uv/)가 필요하다.

```
uv sync
uv run pre-commit install
uv run pytest
```

확인용 스크립트는 윈도우에서 롤 클라이언트를 켠 채로 돌린다.

```
uv run python scripts/probe.py
```

### 수집기

수집기는 윈도우에서 돈다. 롤 클라이언트가 꺼져 있어도 켜 둘 수 있고, 클라이언트가 켜지면 저절로 붙는다.

```
uv run python -m collector
```

받은 응답은 `data/raw`에, 기록은 `data/logs/collector.log`에 쌓인다. `data` 폴더를 다른 곳에 두려면 `--data-dir`로 위치를 준다. 롤을 기본 위치가 아닌 곳에 깔았으면 `--lockfile`로 설치 폴더의 `lockfile`을 알려 준다.

켜 두려면 실행 파일로 묶어 더블클릭으로 켠다. 묶는 명령은 아래와 같다.

```
powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
```

저장소 맨 위에 `aram-mayhem-collector.exe`가 생긴다. 켜면 시계 옆에 아이콘이 뜨고, 아이콘을 누르면 기록 폴더 열기, 컴퓨터 켤 때 함께 켜기, 끄기가 나온다. 기록은 실행 파일 옆의 `data` 폴더에 쌓인다. 실행 파일은 깃허브에 올리지 않는다. 이유는 `docs/ai-log.md`의 2026-12-10 항목에 있다.

아이콘 없이 켜 두려면 윈도우 작업 스케줄러에 등록한다. 관리자 권한으로 연 PowerShell에서 돌린다. 첫 줄이 등록이고 둘째 줄이 해제다.

```
powershell -ExecutionPolicy Bypass -File scripts\register_task.ps1
powershell -ExecutionPolicy Bypass -File scripts\register_task.ps1 -Remove
```

수집기는 한 번에 하나만 돈다. 이미 돌고 있으면 나중에 켠 쪽이 바로 끝난다.

롤 클라이언트가 켜져 있어야 도는 테스트는 평소에 건너뛴다. 돌리려면 아래처럼 한다.

```
uv run pytest -m client
```

## 커밋 전 검사

커밋할 때마다 네 가지가 저절로 돈다. 설정은 [.pre-commit-config.yaml](.pre-commit-config.yaml)에 있다.

1. 새는 것 검사. [scripts/check_leaks.py](scripts/check_leaks.py)가 세 가지를 막는다. `data`와 `private` 같은 올리지 않는 경로, 계정 고유 번호 모양의 글자, 사람 정보 항목에 가짜가 아닌 값이 든 JSON이다. 걸린 값은 화면에 찍지 않는다.
2. 파이썬 문법 검사.
3. 파이썬 형식 맞추기.
4. 테스트.

## 문서

| 문서 | 내용 |
|---|---|
| [docs/intent.md](docs/intent.md) | 무엇을 왜 만드는지, 제약, 범위 밖 |
| [docs/research.md](docs/research.md) | 데이터를 받는 통로와 정책 조사 |
| [docs/design.md](docs/design.md) | 표 구조, 검사, 화면, 만드는 순서, 아직 확인하지 못한 것 |

## AI와 일하는 방식

이 저장소는 Claude Code와 함께 만든다.

| 파일 | 내용 |
|---|---|
| [CLAUDE.md](CLAUDE.md) | AI가 지킬 규칙 |
| [REVIEW.md](REVIEW.md) | AI가 코드 리뷰할 때 보는 기준 |
| [docs/ai-log.md](docs/ai-log.md) | AI와 일하며 내린 결정 기록 |
