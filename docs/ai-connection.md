# AI 연결 (`pipeline/ai_client.py`, `pipeline/local_settings.py`)

말로 모션 만들기(`motion_v2.py`), 아이템 · 헤어 움직임의 연출안(`item_plan.py` · `hair_plan.py`), 조각의 「Claude 검사」(`part_check.py`)가 함께 쓴다. 지시문과 답의 형식은 기능마다 자기 파일에 있다.
시험은 `tests/test_ai_client.py`와 `tests/test_local_settings.py`다.

## 1. 설정

헤더 오른쪽 「설정」에서 AI 연결을 정한다. 바뀐 값만 저장된다.

| 항목 | 내용 |
|---|---|
| 연결 방식 | **API 키**(팀 공용 키, 디자이너가 쓰는 방식) 또는 **이 맥의 Claude Code**(내 구독으로 돈다, 시험용). 이 맥에서 `claude`를 못 찾으면 Claude Code는 고를 수 없다 |
| API 키 | 입력칸은 가려져 있다. 저장하면 칸이 비고 `저장된 키: …abcd`처럼 끝 네 자리만 보인다. 바꿀 때만 새 키를 넣는다. 400자까지, 공백·줄바꿈·제어 문자는 넣을 수 없다 |
| 모델, effort | 기본 `claude-opus-5-5`, `high`(low · medium · high · xhigh · max) |
| 한 번에 쓸 최대 토큰 | 생각을 포함한 답 하나의 최대 길이. 기본 32,000, 1,000~128,000. API 키 방식에만 쓴다. 답이 길어 잘리면 올린다 |
| 쓴 금액 | 하루 상한은 없다. 설정 화면에 오늘 쓴 금액과 이 스튜디오에서 쓴 누적 금액이 보이기만 한다(둘 다 API 방식만 센다) |

값은 `.env.local`의 `MOTION_AI`(`api` · `claude-code`), `ANTHROPIC_API_KEY`, `MOTION_AI_MODEL`, `MOTION_AI_EFFORT`, `MOTION_AI_MAX_TOKENS`에
저장된다. 손으로 고쳐도 된다. `MOTION_AI`에 모르는 값(오타 등)을 적으면 알리지 않고 `api`로 동작한다. 예전에 적어 둔 `MOTION_AI_DAILY_USD`
줄은 어디서도 읽지 않는다.

「이 맥의 Claude Code」는 `claude`를 이 순서로 찾는다(`local_settings.claude_path`). 하나라도 찾으면 거기서 멈춘다.

1. 서버의 `PATH`
2. 흔한 설치 위치(`CLAUDE_PLACES`, 위에서부터): `~/.local/bin`, `~/.claude/local`, `/opt/homebrew/bin`, `/usr/local/bin`, `~/.nvm/versions/node/*/bin`(가장 높은 node 버전),
   `~/.npm-global/bin`, `~/.volta/bin`
3. 로그인 셸(`/bin/zsh -lc 'command -v claude'`, 3초 안에 답이 없으면 포기). `~/.zshrc`는 읽지 않아서 거기에만 적은 `PATH`는 못 본다. 못 찾으면 60초 동안 다시 묻지 않는다

Finder에서 연 맥 앱은 터미널의 `PATH`를 받지 않아서 2와 3이 필요하다(`docs/studio-app.md`). `claude`를 부를 때는 그 실행 파일이 있는 폴더를 하위 프로세스의 `PATH` 맨 앞에 붙인다
(`ai_client._claude_env`). npm · nvm으로 설치한 `claude`는 `#!/usr/bin/env node` 스크립트라서 옆 폴더의 `node`를 찾게 하려는 것이다.

## 2. 부르는 세 방식

세 방식이 같은 지시문, 같은 답의 형식, 같은 검사를 쓴다. 다른 것은 부르는 부분뿐이다. 방식은 `MOTION_AI`(`.env.local`)로 정한다.
비어 있거나 모르는 값(오타 등)이면 알리지 않고 `api`다.

`anthropic` 패키지는 API 방식으로 부를 때만 import한다. 모션 만들기 전에 만든 `.venv`에는 이 패키지가 없는데, `./studio.sh` · `./run.sh`의 설치
확인에 `anthropic`이 들어 있어 다음에 켤 때 설치된다. 설치 전에도 스튜디오는 켜지고, API 방식으로 만들 때만 「anthropic 패키지가 없습니다」로 실패한다.

| | `api` | `claude-code` | `fake` |
|---|---|---|---|
| 용도 | 디자이너가 쓰는 방식 | 시험용 | 시험(네트워크 없음) |
| 인증 | 팀 공용 키(`ANTHROPIC_API_KEY`) | 이 맥에 로그인된 Claude Code, 내 구독 | 없음 |
| 부르는 법 | `anthropic` SDK의 `beta.messages.stream`(답을 스트리밍으로 받음) | `claude -p`를 하위 프로세스로 | 예시를 그대로 돌려줌 |
| 답의 모양 | `output_config`의 JSON 스키마 | `--json-schema` | |
| 도구 | 없음 | 없음(`--tools ""`), 사용자의 MCP · 훅 · CLAUDE.md · 스킬 · 설정 파일도 올리지 않음 | |
| 이미지 | base64 이미지 블록 | 있으면 stream-json 입출력 | |
| 비용 | 토큰 × 단가. 하루 상한은 없다 | `total_cost_usd`, 참고용 | 0, 기록하지 않는다 |
| 시간 초과 | 지정하지 않음(SDK 기본). 스트리밍이라 긴 답이 시간 때문에 거절되지 않는다 | 900초 | |

**API**: `model` · `max_tokens`(설정의 「한 번에 쓸 최대 토큰」, 기본 32,000) · 시스템 프롬프트 · 사용자 메시지에
`output_config={"format": json_schema, "effort": …}`를 주고, 거절된 요청을 서버가 다른 모델로 이어 받게 하는 베타(`server-side-fallback-2026-07-01`,
`fallbacks="default"`)를 켠다. `with client.beta.messages.stream(...) as stream`으로 열어 `stream.get_final_message()`를 받는다. 스트리밍이라 SDK가
긴 요청을 스트리밍 없이는 보내지 않는 한도(약 21,333 토큰)에 걸리지 않아 최대 토큰을 128,000까지 줄 수 있다. thinking · tool_choice · prefill은 보내지 않는다.
오늘 쓴 금액과 상관없이 부른다. 답은 첫 텍스트 블록의 JSON이다. `stop_reason`이 `refusal`이거나 `max_tokens`이면 한국어 오류이고, 이때도 쓴 양은 기록한다.
오류 문구는 상태만 담는다(401 키가 맞지 않음, 403, 404 모델 이름, 429, 400, 그 밖의 상태, 시간 초과, 연결 실패). 키나 서버가 준 원문은 담지 않고 예외를
원인으로 달고 가지도 않는다(`from None`).
- 요청은 `stream`을 여는 순간 나가므로 연결 · 인증 오류는 `with`에 들어갈 때 난다. 그래서 `with` 전체를 `try`가 감싼다.
- 답이 흐르기 시작한 뒤에는 SDK가 HTTP 라이브러리(`httpx`, 지금은 `httpx2`)의 오류(연결 리셋, 본문이 끊김, 읽기 시간 초과)와 이상한 이벤트의 `RuntimeError`를
  `AnthropicError`로 감싸지 않고 그대로 던진다. 그래서 호출 중 나온 모든 예외를 한국어로 바꾼다: 읽기 시간 초과는 「Claude API의 답이 너무 늦어 멈췄습니다」,
  끊김은 「답을 받는 중 연결이 끊겼습니다. 다시 만들어 주세요」, 그 밖은 클래스 이름만 담은 일반 문구. HTTP 라이브러리의 클래스는 이름으로 알아본다(SDK가 라이브러리를
  바꿔도 import가 깨지지 않게).
- **답이 중간에 끊기면 쓴 양을 기록하지 않는다.** 최종 메시지를 받지 못해 토큰 수를 알 수 없고, 이미 든 입력 토큰 비용은 쓴 금액에 잡히지 않는다.
  스트림의 부분 메시지로 남길 수 있으나 하지 않았다.

**Claude Code**: `claude -p --output-format json --json-schema <스키마> --tools "" --strict-mcp-config --safe-mode --setting-sources ""
--disable-slash-commands --system-prompt <지시문> --model <모델> --effort <effort> --no-session-persistence`에 요청을 표준입력으로 준다
(`ai_client.claude_argv`).
- 목록 인자 · `shell=False`다. `--tools`가 값을 여럿 받는 옵션이라 바로 뒤에 옵션이 오게 하고 요청은 입력으로 준다.
- `--tools ""`는 기본 도구만 끈다. 그래서 사용자의 것을 하나도 올리지 않도록 옵션을 더한다(Claude Code 2.1의 `claude --help` 기준).
  - `--strict-mcp-config`(그리고 `--mcp-config` 없음): MCP 서버를 하나도 올리지 않는다. 사용자 설정이나 claude.ai 커넥터의 MCP 도구가 모델에 보이지 않는다.
  - `--safe-mode`: 훅, CLAUDE.md · 메모리, 스킬, 설치한 플러그인을 끈다. 로그인 · 모델 선택은 그대로다.
  - `--setting-sources ""`: 사용자 · 프로젝트 · 로컬 설정 파일을 읽지 않는다.
  - `--disable-slash-commands`: 스킬과 사용자 명령을 끈다.
  - `--bare`는 쓰지 않는다. API 키만 읽고 로그인(OAuth)을 읽지 않아 내 구독으로 돌 수 없다.
  - 2026-11-09에 이 옵션 그대로 실제로 한 번 불러 확인했다(작은 그림과 작은 스키마): 모델이 볼 수 있는 도구는 구조화 출력용 `StructuredOutput` 하나, MCP 서버 0개,
    슬래시 명령 0개, 스킬 0개, 인증은 이 맥의 로그인(`apiKeySource: none`), 답은 스키마대로 왔다. 그래서 AI는 파일을 읽거나 명령을 실행할 수 없고,
    지시문은 API 방식과 같다.
- 이미지가 있으면 `--input-format stream-json --output-format stream-json --verbose`를 쓰고 마지막 `type: result` 줄만 읽는다. Claude Code가 stream-json
  입력을 stream-json 출력과만 받기 때문이다. 도구 없음 · 스키마 강제는 같다.
- 하위 프로세스의 환경에서 `ANTHROPIC_API_KEY`를 뺀다. 두면 Claude Code가 구독이 아니라 팀 키로 과금한다. 작업 폴더는 임시 폴더다.
- 설정 화면의 「Claude Code」 선택은 실행 파일이 있는지만 본다. 로그인이 안 됐으면 부를 때 「로그인되어 있지 않습니다」로 실패한다.
- 「한 번에 쓸 최대 토큰」은 이 방식에 쓰지 않는다(`claude -p`에 그런 옵션이 없다).
- 쓴 양은 `modelUsage`(없으면 `usage`)의 입력 · 캐시 · 출력 토큰과 `total_cost_usd`에서 읽는다.

## 3. 키 · 비용 · 쓴 금액

**키는 `.env.local`의 `ANTHROPIC_API_KEY` 한 줄에만 둔다.** 이 파일은 git에서 빠지고(`.gitignore`), `./studio.sh`가 줄마다 환경 변수로 서버에 넘긴다(환경에
이미 있으면 환경이 이긴다).

- 설정 화면이 쓰는 것은 그 한 줄뿐이다(`local_settings.write_env_value`). 다른 줄 · 주석 · 순서는 그대로 두고, 임시 파일에 다 쓴 뒤 통째로 바꾸며, 기존 권한을
  유지하고 새 파일은 본인만 읽게(0600) 만든다. 서버는 같은 값을 자기 환경에도 넣는다.
- 값에 줄바꿈 · 제어 문자 · 유니코드 줄 구분 문자가 있으면 거절한다. 다른 설정 한 줄을 끼워 넣을 수 있기 때문이다. 파일은 `studio.sh`처럼 `\n`에서만 나눠 읽는다.
- 키는 화면으로 다시 가지 않는다. 설정 응답은 키가 있다는 것과, 8자보다 긴 키의 끝 네 자리만 준다(짧은 키는 끝자리가 키 대부분이라 보이지 않는다).
  입력칸은 보낼 때와 닫을 때 바로 비운다.
- 응답 · 로그 · 오류 문구 · 타이밍 기록 · 사용 기록 · 커밋에 키를 넣지 않는다. 서버는 `127.0.0.1`에서만 연결된다.
- 키는 400자까지 받는다. 공백 · 줄바꿈 · 제어 문자가 있으면 거절한다.
- `127.0.0.1`에만 열려 있어도 디자이너 브라우저에 열린 다른 사이트의 페이지는 그 주소로 요청을 보낼 수 있다. 그래서 모션 만들기의 요청은 다른 사이트에서
  온 것을 받지 않는다(이 서버가 아닌 `Origin`은 403, JSON이 아닌 POST는 415).
- 요청 글은 작업 객체(페이지에 그대로 보이고 로그 · 타이밍에 찍힌다)에 넣지 않는다. 작업 이름에는 80자까지만 들어가고 전문은 서버 메모리와 시안 파일에만 있다.

**비용.** 호출마다 입력 · 출력 토큰과 비용을 시안 옆에 보이고 `build/motion_ai_usage.jsonl`에 한 줄 남긴다. 비용은 `local_settings.PRICES`(100만 토큰당 달러:
`claude-opus-5-5`는 입력 4, 출력 20)로 센다. 표에 없는 모델도 같은 단가로 세므로 금액은 "약"이다. Claude Code 방식은 구독 사용 한도를 쓰므로 금액은 참고용이라고
시안 옆에 적는다. 설정 화면은 **오늘 쓴 금액**(이 맥의 날짜 기준 `ai_client.spent_today`)과 **이 스튜디오에서 쓴 누적 금액**(사용 기록 전체, `ai_client.spent_total`)을
보인다. 둘 다 API 방식만 센다.

**최대 토큰.** `MOTION_AI_MAX_TOKENS`(설정의 「한 번에 쓸 최대 토큰」, 기본 32,000)가 API 요청 하나의 `max_tokens`다(생각 포함). 1,000~128,000만 받고,
그 밖의 값이나 숫자가 아닌 값은 32,000으로 본다. 답을 스트리밍으로 받아 21,000이던 위쪽 한도를 모델의
최대까지 풀었다. 실제 쓴 토큰만큼만 돈이 든다.

**하루 상한은 당분간 두지 않는다**(사용자가 정함, 2026-11-10). API 방식은 오늘 쓴 금액과 상관없이 부른다. 설정의 「하루 상한」 칸과 `MOTION_AI_DAILY_USD`를 뺐다. 다시 둘 때를 위해 쓴 금액 기록
(`build/motion_ai_usage.jsonl`)은 그대로 남기고, 오늘 쓴 금액과 누적 금액은 화면에 계속 보인다.
