# 모션 만들기 v2 대화형 기록 구현 계획

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 파츠 v2 만들기 화면을 대화형 기록 + 선으로 이은 시안 이력 + 작업 내역 + 중지로 바꾼다.

**Architecture:** 서버는 v2 AI 작업의 중지 하나만 더한다(`motion_ai`가 멈출 수 있는 호출, `studio_server`의 `POST /api/motion-v2/cancel`). 나머지는 모두 `tools/pose_rig_lab/page.html`의 만들기 화면(브라우저 저장)이다. 페이지는 `build.py --page-only`로 `catalog/rig_test/index.html`이 된다.

**Tech Stack:** Python 3(stdlib http 서버), 페이지 안의 바닐라 JS, puppeteer 시험(`tests/viewer_motion_v2.js`), pytest.

**Spec:** `docs/superpowers/specs/2026-12-28-motion-maker-v2-thread-design.md`

## Global Constraints

- 글자 크기는 11 · 12 · 13 · 14 · 16 · 20px만.
- AI의 글은 `escText`로만 HTML에 넣는다.
- 남기는 시안: 작업마다 최대 20개(`DRAFTS_MAX = 20`), `gone` 줄은 세지 않는다.
- 저장하면 그 작업을 작업 내역에서 지운다.
- 단추 이름: 「이어서 고치기」, 「모두 삭제」, 「연출안 고치기」, 「연출안 받기」, 「중지」.
- 중지 요청은 `/api/motion-v2/` 아래(Origin · JSON 검사를 그대로 받음). 스펙의 `/api/jobs/<id>/cancel` 대신 `POST /api/motion-v2/cancel {"job": id}`로 한다(같은 보호를 따로 만들지 않으려고).

## Review Focus

1. 만드는 중에 다른 작업을 열었다가 답이 오면 → 요청한 작업에 들어가야 한다(지금은 열려 있는 `made`에 들어감). Task 2의 시험.
2. 중지를 누른 순간 답이 이미 도착 → 버린다. Task 3의 `stopped` 확인.
3. 예전 형식 저장(`pose-rig-lab.motion-draft`, 시안 하나짜리 포함) → 작업 하나로 옮겨져 열린다. Task 2.
4. 이어서 만든 시안이 있는 시안 삭제 → `gone`으로 남고 재생 불가, 자식이 다 지워지면 함께 없어짐. Task 2.
5. 저장 공간이 모자람 → 오래된 작업의 첨부 그림부터 빼고, 그래도 안 되면 알림. Task 2.

---

### Task 1: 서버의 v2 AI 작업 중지

**Files:**
- Modify: `pipeline/motion_ai.py` (`_ask_claude_code`, `_ask_api`, 새 `Stopped`, `stopper`)
- Modify: `tools/studio_server.py` (`worker`, `POST /api/motion-v2/cancel`, 문서 문자열의 엔드포인트 표)
- Test: `tests/test_motion_v2.py`

**Interfaces:**
- Produces: `motion_ai.Stopped(MotionAIError)`; `motion_ai.stopper(event)` 컨텍스트 관리자(그 스레드의 AI 호출이 `event`가 켜지면 멈추고 `Stopped`를 냄); 작업 상태 `"stopped"`; `POST /api/motion-v2/cancel {"job"}` → `{"state"}` (없는 작업 · v2가 아닌 작업 400).

- [ ] 시험: `test_a_v2_job_is_stopped_and_the_queue_goes_on` — 가짜 연결이 멈출 때까지 기다리게 하고(monkeypatch로 `motion_v2.ask`가 `motion_ai`의 멈춤 대기를 부르게), 작업을 올리고 → cancel → 작업 `state == "stopped"`, 바로 다음 `/api/motion-v2/plan`이 409가 아님. 없는 id · v1 작업 id는 400.
- [ ] 시험: `test_claude_code_is_killed_when_stopped` — `subprocess.Popen`을 흉내 낸 느린 프로세스로 `_ask_claude_code`를 부르고 다른 스레드에서 이벤트를 켜면 `Stopped`가 나고 `kill()`이 불린다.
- [ ] 구현: `_ask_claude_code`는 `Popen` + `communicate(timeout=0.2)` 반복(전체 `CLAUDE_TIMEOUT` 유지), 이벤트가 켜지면 `kill()` 후 `Stopped("멈췄습니다")`. `_ask_api`는 `stream`의 이벤트를 돌며 이벤트가 켜지면 `stream.close()` 후 `Stopped`(지금까지의 사용량은 기록하지 않아도 됨). 스레드 로컬로 이벤트를 든다.
- [ ] 구현: `worker`는 `motionv2`·`motionv2plan`을 `stopper(job_event)`로 감싸고 `Stopped`를 `state="stopped", message="멈춤"`으로 끝낸다. 대기 중에 멈춘 작업은 꺼낼 때 건너뛴다. cancel은 상태가 `queued`면 바로 `stopped`, `running`이면 이벤트를 켜고 끝날 때까지 최대 5초 기다려 상태를 돌려준다.
- [ ] `.venv/bin/python -m pytest tests/test_motion_v2.py -q` 통과, 커밋 `Motion maker v2: a make or a plan can be stopped, and the queue takes the next at once`

### Task 2: 작업 여러 개 저장 · 시안 나무 · 삭제 규칙 (page.html 데이터 층)

**Files:**
- Modify: `tools/pose_rig_lab/page.html` (`DRAFT_KEY` 주변, `keepDraft`, `loadMade`, `make`, `askPlan`, `mayDrop`, `dropMade`, `saveMade`, `openMaker`, `btnNewMotion`, `btnMadeEdit`)

**Interfaces:**
- Produces (페이지 전역): `WORKS_KEY = "pose-rig-lab.motion-works"`(목록: `[{id, at}]`), `WORK_KEY = (id) => "pose-rig-lab.motion-work." + id`; `works`(메모리의 목록), `made.id`, `made.at` 시각은 `made.touched`; `keepDraft()`는 지금 `made`를 저장(비었으면 그 작업 삭제); `openWork(id)`, `dropWork(id)`; `liveVersions(m)`(gone 빼고); `deleteVersion(i)`(삭제 규칙, 묻기 포함); `pathTo(n)`(처음 시안부터 n까지의 번호 배열); 시안에 `plan`(만든 연출안) · `gone`.
- 만들기 · 연출안은 시작할 때의 작업을 `to`로 잡고, 끝나면 `to`에 넣고 `to`를 저장한다. `to !== made`면 화면은 다시 그리지 않고 목록의 작업 내역만 다시 그린다.

- [ ] 예전 키 `pose-rig-lab.motion-draft`를 처음 열 때 작업 하나로 옮기고 지운다(시안 하나짜리 형식 포함, 지금 `loadMade`의 변환 그대로).
- [ ] 20개를 넘으면 가장 오래된 살아 있는 시안부터 삭제 규칙으로 지운다(묻지 않음). 저장이 실패하면 오래된 작업부터 `refs`의 `data`를 지워 다시 저장, 그래도 실패하면 `makeSay("저장 공간이 부족합니다. 작업 내역에서 오래된 작업을 지워 주세요", true)`.
- [ ] 「+ 새 모션 만들기」는 묻지 않고 새 작업. 「편집」은 그 모션(`name` 또는 `base`)의 작업이 있으면 연다.
- [ ] 저장하면 그 작업 삭제(`dropWork`). 「모두 삭제」는 묻고 시안만 비움(지금 「시안 버리기」).

### Task 3: 만들기 화면 (기록 · 짧은 카드 · 이력 · 입력창 · 끌어다 놓기 · 만드는 중 · 중지)

**Files:**
- Modify: `tools/pose_rig_lab/page.html` (마크업 `#maker`, CSS, `drawMade`, `drawPlan`, `askAI`, `drawRefs`)

**Interfaces:**
- Consumes: Task 1의 cancel, Task 2의 `pathTo`, `deleteVersion`, `plan`/`gone`.
- Produces: `#makeThread`(기록), `#makeTree`(이력, 줄은 `.trow`, 고른 줄 `[aria-pressed="true"]`), `#makeComposer`(입력창: `#makeRequest`, `#refChips`, `#btnPlan`, `#btnMake`, `#btnStop`), `#refDrop`(끌어다 놓기 덮개), 기록의 연출안 카드 `.plan`(편집 가능은 `.plan.live`), 항목 줄 `.plan-row`, 선택지 칩 `.plan-chips button[aria-pressed]`.

- [ ] 기록은 `pathTo(고른 시안)`의 시안만: 말풍선(요청 · 「↳ 시안 n에서 이어서」 · 첨부 이름) → 접힌 연출안 한 줄(펼치면 읽기 전용) → 시안 카드(고른 것에만 「이어서 고치기 · 연출안 고치기 · 삭제」). 끝에 편집 중인 카드, 만드는 중이면 점선 카드(「◌ 시안 n 만드는 중 · 34초」, 3px 막대, 「목록으로 나가 있어도 계속 만듭니다. 새로고침하지 마세요.」, 「중지」).
- [ ] 짧은 카드: 머리 「연출안 · 2.0초 · 5개 항목 · 닫기」, `cannot` 노란 줄, 항목 `[★이름][요약][▸ 💬 ✕]`, 칩(설명은 `title`), `read`와 안내문은 숨김(안내문은 「다시 다듬기」의 `title`).
- [ ] 이력: 이어 온 순서, 16px 들여쓰기, 곡선으로 꺾임(`border-bottom-left-radius: 9px`), 고른 시안까지 파랑, `gone`은 속 빈 점 · 점선 · 「삭제함」, 줄의 ✕는 `deleteVersion`. 편집이면 맨 위 「원본」.
- [ ] 입력창: 「↳ 시안 n에서 이어서」, 첨부 칩, 「📎 파일 · 🔗 링크」(링크 칸은 누르면 열림), 「연출안 받기」, 「바로 만들기」 — 만드는 중이면 「■ 중지」(`#btnStop`). 만들기를 마치면 글 · 첨부 · 편집 카드 비움.
- [ ] 중지: `/api/motion-v2/cancel` → 만들기 전 상태(요청 글 · 첨부 · 카드)로 되돌리고 「만들기를 멈췄습니다. 요청과 연출안을 만들기 전 그대로 되돌렸습니다.」. 그 뒤 도착한 답은 버림.
- [ ] 큰 띠 `#makeProgress`는 지운다. 끌어다 놓을 때 가운데 칸에 `#refDrop`.

### Task 4: 모션 목록의 작업 내역

**Files:**
- Modify: `tools/pose_rig_lab/page.html` (`#makeBox`, `btnDraftOpen` 삭제)

- [ ] 「+ 새 모션 만들기」 옆 `#btnWorks`(「작업 내역」+개수, 만드는 중이면 회전 표시) → `#worksList` 드롭다운: 최근 순, 이름 · 「새 모션 / 편집」 · 「시안 4개 · 마지막 시안 4 · 25분 전」(또는 「연출안만 받음」, 만드는 중 「시안 n 만드는 중 · 34초」), 붉은 휴지통(`.trash`, 만드는 중이면 막힘). 휴지통 → `confirm("「이름」 작업을 삭제할까요?\n시안 n개와 연출안이 모두 지워지며 되돌릴 수 없습니다.\n(저장한 모션은 지워지지 않습니다)")`.
- [ ] 바깥을 누르거나 Esc면 닫힘.

### Task 5: 시험 · 문서 · 빌드

**Files:**
- Modify: `tests/viewer_motion_v2.js`, `tests/test_motion_v2.py`, `docs/parts-v2.md` 「말로 모션 만들기」, `catalog/rig_test/index.html`(빌드)

- [ ] 기존 시험의 바뀐 기대를 새 동작으로: 이력(`#makeTree`), 만든 뒤 카드 없음 · 요청 칸 빔, `btnDraftOpen` 대신 작업 내역, 카드의 `.plan-row`/칩, 만드는 중 표시(`#makeProgress` 대신 점선 카드).
- [ ] 새 확인: 시안 2에서 이어서 만든 시안이 이력에서 2 아래에 붙음, 고른 시안의 연출안이 기록에 보임, 삭제 규칙(gone), 작업 내역 두 개 · 휴지통 삭제, 만드는 중 다른 작업을 열어도 결과가 요청한 작업에 들어감, 중지하면 카드 · 요청이 되돌아옴.
- [ ] `.venv/bin/python tools/pose_rig_lab/build.py --page-only` → `.venv/bin/python -m pytest tests/test_motion_v2.py tests/test_lab.py -q` 통과.
- [x] 목업 `tools/pose_rig_lab/prototype_plan_card.html` 삭제.
