# AI 개발 환경 최신 흐름

조사일: 2026-12-08. 출처는 GitHub와 Claude 공식 문서로 한정했다.

## 1. 여러 출처에 공통으로 나오는 흐름

세 군데 이상의 출처에서 확인된 것만 적었다.

| 흐름 | 한 줄 설명 | 근거 |
|---|---|---|
| 스킬 | 반복하는 작업 절차를 `SKILL.md` 파일 하나짜리 꾸러미로 만들어 AI가 필요할 때 꺼내 쓰게 한다. | GitHub 월간 인기 저장소의 다수가 스킬 모음이다. GitHub 블로그 2026-11-12 글이 작성 요령을 다룬다. |
| 저장소 안내 문서 | `AGENTS.md`에 실행 명령, 테스트 방법, 규칙을 적어 어떤 AI 도구든 같은 규칙으로 일하게 한다. | agents.md는 6만 개 넘는 공개 프로젝트가 쓴다고 밝힌다. 리눅스 재단 산하 재단이 관리한다. Claude Code도 직접 읽는다. |
| 계획 먼저 | 코드보다 명세와 계획을 먼저 쓰고 사람이 승인한 뒤 구현한다. | GitHub의 spec-kit, GitHub 블로그 2026-11-06 글, Claude 공식 권장 방식. |
| 검증을 따로 둔다 | AI가 스스로 "됐다"고 하는 것을 믿지 않고, 통과와 실패가 분명한 검사를 따로 돌린다. | Claude 공식 문서, GitHub 블로그 2026-11-12 글. |
| AI 코드 리뷰 | 풀 리퀘스트를 AI가 먼저 검토하고, 일부는 자동으로 고친다. | GitHub 변경 기록의 2026-09부터 12월까지 항목 다수. Claude Code의 리뷰 지침 파일 지원. |
| 평가 | AI 설정이나 스킬이 실제로 효과가 있는지 시험 문제와 채점기로 잰다. | GitHub Copilot Evals 공개 미리보기 2026-11-17. Claude Code의 플러그인 평가 명령. |
| GitHub 안에서 도는 에이전트 | 이슈 분류나 정기 점검 같은 일을 저장소의 자동 실행 환경에서 AI가 처리한다. | GitHub Agentic Workflows 정식 출시 2026-10-28. Claude Code의 클라우드 예약 작업. |
| 백그라운드와 병렬 실행 | 여러 AI 세션을 동시에 돌리고 한 화면에서 관리한다. | GitHub 인기 저장소, GitHub 블로그 2026-11-06 글, Claude Code의 에이전트 화면과 작업 폴더 분리 기능. |
| 외부 도구 연결 | MCP라는 공통 규격으로 AI에 데이터베이스나 브라우저 같은 도구를 붙인다. | MCP 규격 2026-07-28 판. GitHub 변경 기록의 연결 추가 항목들. |
| 도구를 가리지 않는 구성 | 한 번 만든 안내 문서와 스킬을 여러 AI 도구에서 같이 쓴다. | agents.md가 지원 도구 스무 개 이상을 나열한다. spec-kit과 Agentic Workflows가 여러 도구를 지원한다. |

## 2. Claude 공식 문서의 권장 방식

최신 판은 v2.1.337이고 2026-12-04에 나왔다.

- **검증 수단을 준다.** 문서 문장은 "Give Claude something it can run that comes back pass or fail."이다.
- **안내 문서는 짧게.** 파일 하나에 200줄 아래를 목표로 하라고 한다. 길면 지시를 덜 따른다.
- **예외 없는 규칙은 훅으로.** 훅은 AI가 파일을 고치거나 명령을 실행할 때 자동으로 끼어드는 검사다. 문서 문장은 "a hook is for a rule with zero exceptions"이다. 예외가 있는 규칙만 안내 문서에 둔다.
- **요구가 흐릿하면 인터뷰부터.** 문서의 예시 문장이 "Interview me until you could write the spec, then write it to SPEC.md."이다.
- **계획 모드에서 먼저 탐색한다.** 계획 모드는 파일을 읽기만 하고 고치지 않는 상태다.
- **길고 시끄러운 조사는 하위 에이전트에 맡긴다.** 본 대화가 조사 내용으로 가득 차는 것을 막는다.
- **스킬은 짧게.** 500줄 아래로 쓰고, 방법 설명 대신 할 일을 적는다.
- **리뷰는 구현한 쪽과 다른 주체가 한다.**
- **병렬 작업은 작업 폴더를 나눈다.** 같은 파일을 두 세션이 고치지 않게 한다.

## 3. 최근 추가된 기능

| 기능 | 한 줄 설명 | 시점 |
|---|---|---|
| 폴더 단위 리뷰 지침 | 폴더마다 `REVIEW.md`를 두어 AI 리뷰가 볼 기준을 정한다. | 2026-12-01 |
| 스킬의 백그라운드 실행 설정 | 스킬을 뒤에서 돌릴지 대화 안에서 기다릴지 정한다. | 2026-12-04 |
| `AGENTS.md` 직접 읽기 | Claude Code가 `AGENTS.md`를 바로 읽는다. 같은 자리에 `CLAUDE.md`가 있으면 그쪽만 읽는다. | 날짜 미기재 |
| 플러그인 평가 | 스킬 묶음이 효과가 있는지 기준선과 비교해 잰다. 문서에 현재 사용 불가라는 문구가 있다. | 날짜 미기재 |
| 클라우드 예약 작업 | 정해진 시간이나 GitHub 사건에 맞춰 클라우드에서 자동 실행한다. 미리보기 단계다. | 날짜 미기재 |
| 동적 워크플로 | 스크립트가 하위 에이전트 여러 개를 조율한다. 토큰을 많이 쓴다고 문서가 경고한다. | 날짜 미기재 |
| 에이전트 팀 | 여러 세션이 작업 목록을 공유하며 협업한다. 실험 기능이고 기본으로 꺼져 있다. | 날짜 미기재 |

## 4. GitHub 쪽 주요 사건

- 2026-12-03. Copilot 코드 리뷰에 의존성 취약점과 사용 허가 조건 검사가 추가됐다.
- 2026-11-17. Copilot Evals가 공개 미리보기로 나왔다. 같은 날 Copilot이 브라우저를 다루는 기능도 나왔다.
- 2026-11-12. 블로그 글 "Build once, run on any agent"가 스킬 작성 요령을 정리했다. 스킬 하나에 일 하나, 검증은 별도 주체가 한다는 내용이다.
- 2026-11-06. 블로그 글 "Beyond code generation"이 계획, 구현, 검증, 관찰의 네 단계를 제시했다. AI 도입이 많은 팀에서 풀 리퀘스트 검토 시간이 441% 늘었다는 연구를 인용하며 작은 풀 리퀘스트를 권한다.
- 2026-10-28. GitHub Agentic Workflows가 정식 출시됐다. Agent Merge도 같은 날 나왔다. 풀 리퀘스트를 지켜보다가 클라우드에서 고쳐 주는 기능이다.
- spec-kit의 최신 판은 2026-12-04에 나왔다. 단계는 원칙 정하기, 명세, 계획, 작업 나누기, 구현, 수렴 확인이다.
- MCP 규격의 최신 판은 2026-07-28이다. 연결 상태를 유지하지 않는 방식으로 바뀌었다.

## 5. 이 프로젝트에 적용할 것

| 흐름 | 적용 | 이유 |
|---|---|---|
| 저장소 안내 문서 | 쓴다 | 2026-12-08에 Claude Code만 쓰기로 정했다. 그래서 `AGENTS.md`는 만들지 않고 `CLAUDE.md` 하나를 원본으로 둔다. 다른 도구를 쓰게 되면 파일 이름을 `AGENTS.md`로 바꾸고 `CLAUDE.md`에 `@AGENTS.md` 한 줄을 적으면 된다. |
| 계획 먼저 | 쓴다 | `intent.md`와 `research.md`가 이미 앞 단계다. 설계와 작업 목록을 이어 쓴다. |
| 검증을 따로 둔다 | 쓴다 | 테스트와 데이터 품질 검사를 통과와 실패가 분명하게 만든다. 예외 없는 규칙은 훅으로 건다. 예를 들면 `probe_output` 같은 원본 폴더가 커밋에 섞이지 않게 막는 것이다. |
| AI 코드 리뷰 | 쓴다 | 작은 풀 리퀘스트와 `REVIEW.md`를 둔다. 받아들인 지적과 거절한 지적을 기록한다. |
| 스킬 | 필요해지면 | 같은 절차를 세 번쯤 반복하게 되면 그때 하나 만든다. |
| 평가 | 필요해지면 | 스킬을 만든 뒤에 의미가 있다. |
| GitHub 안에서 도는 에이전트 | 나중에 | 1차 버전 뒤에 정기 점검용으로 검토한다. |
| 외부 도구 연결 | 나중에 | 데이터베이스를 정한 뒤 AI가 직접 조회하게 붙일 수 있다. |
| 백그라운드와 병렬, 에이전트 팀, 동적 워크플로 | 쓰지 않는다 | 혼자 하는 작은 프로젝트에는 과하고 토큰을 많이 쓴다. |

## 6. 이 환경에서 주의할 점

- 윈도우에서는 Claude Code가 명령을 격리 없이 실행한다고 문서가 밝힌다. 격리 실행은 WSL2에서만 된다.
- 자동 승인 상태가 안전을 보장하지는 않는다고 문서가 밝힌다. 꼭 막을 것은 금지 규칙에 넣는다.

## 7. 한계

- Claude Code 변경 기록은 최신 네 개 판만 읽었다.
- 기능 대부분은 문서에 출시 날짜가 없어 "최근"의 정확한 시점을 알 수 없다.
- GitHub 인기 저장소의 별 개수는 긴 페이지를 요약 도구로 뽑은 값이라 정확하지 않을 수 있다.
- 인용 문장은 추출 도구를 거쳤으므로 글자 단위로는 원문과 다를 수 있다.
- 명세 주도 개발이라는 이름을 직접 쓰는 출처는 spec-kit 하나뿐이다. 계획 먼저라는 넓은 흐름으로는 세 군데에서 확인된다.

## 출처

Claude 공식 문서

- [변경 기록](https://code.claude.com/docs/en/changelog)
- [권장 작업 방식](https://code.claude.com/docs/en/best-practices.md)
- [안내 문서와 기억](https://code.claude.com/docs/en/memory.md)
- [스킬](https://code.claude.com/docs/en/skills.md)
- [하위 에이전트](https://code.claude.com/docs/en/sub-agents.md)
- [훅](https://code.claude.com/docs/en/hooks.md)
- [코드 리뷰](https://code.claude.com/docs/en/code-review.md)
- [권한 상태](https://code.claude.com/docs/en/permission-modes.md)
- [격리 실행](https://code.claude.com/docs/en/sandboxing.md)
- [워크플로](https://code.claude.com/docs/en/workflows.md)
- [에이전트 팀](https://code.claude.com/docs/en/agent-teams.md)
- [플러그인 평가](https://code.claude.com/docs/en/plugin-evals.md)

GitHub

- [월간 인기 저장소](https://github.com/trending?since=monthly)
- [GitHub 변경 기록](https://github.blog/changelog/)
- [Beyond code generation, 2026-11-06](https://blog.github.com/ai-and-ml/github-copilot/beyond-code-generation-a-developers-guide-to-agentic-engineering/)
- [Build once, run on any agent, 2026-11-12](https://blog.github.com/ai-and-ml/github-copilot/build-once-run-on-any-agent-a-practical-guide-to-agent-skills/)
- [agents.md](https://agents.md)
- [spec-kit](https://github.com/github/spec-kit)
- [GitHub Agentic Workflows](https://github.com/github/gh-aw)
- [anthropics/skills](https://github.com/anthropics/skills)
- [MCP 규격 발표 목록](https://github.com/modelcontextprotocol/modelcontextprotocol/releases)
