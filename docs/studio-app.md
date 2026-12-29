# 스튜디오 맥 앱

작성일: 2026-11-24. 설계: `docs/superpowers/specs/2026-11-24-studio-mac-app-design.md`. 코드: `app/`(Electron 창), `pipeline/app_paths.py`(쓰는 곳),
`tools/studio_server.py`의 앱 모드(`AVATAR_APP=1`).

Avatar Studio 앱은 저장소 · Python · 터미널 없이 스튜디오를 쓰게 하는 맥 앱이다. `.dmg` 하나를 설치하면 창 하나에 스튜디오 화면이 뜬다. Python과 패키지는
앱 안에 들어 있다. 앱을 새 버전으로 바꿔도 작업은 앱 밖의 사용자 폴더에 남는다.

- 1~10절: 디자이너용(설치와 사용)
- 11~16절: 개발자용(빌드, 앱에 넣는 것, 막는 기능, 작업 zip을 저장소에 반영하는 법)

## 디자이너용

### 1. 필요한 것

- Apple Silicon 맥(M1 이후)과 macOS 14 이상. 인텔 맥과 macOS 13 이하에서는 열리지 않는다.
- 디스크: `.dmg` 약 256 MB, 설치한 앱 약 583 MB(`e1b6ec1` 빌드 기준). 불러온 카탈로그는 버전마다 따로 쌓인다.
- 이 맥에 따로 설치할 것은 없다(Python, Homebrew, Node, 저장소가 필요 없다). 예외는 모션 만들기에서 「이 맥의 Claude Code」 방식을 고를 때뿐이고, 이때는 이 맥에 Claude Code가 있어야 한다(4절).

### 2. 설치

1. `Avatar Studio-<버전>.dmg`를 연다.
2. `Avatar Studio` 앱을 옆의 `Applications` 폴더로 끌어 넣는다.
3. 앱을 연다. 처음에는 3절처럼 맥이 막는다.

### 3. 처음 열 때 막히면

앱에 Apple의 서명(Developer ID)과 공증이 없어서, 처음 열면 맥이 「확인되지 않은 개발자」라며 막는다. 한 번만 허용하면 된다.
막는 창의 문구와 단추 이름은 macOS 버전마다 다르다. 아래 순서는 macOS 14 · 15에서 확인하지 않았다.

1. 막는 창을 닫는다(「완료」).
2. 「시스템 설정 → 개인정보 보호 및 보안」을 열고 아래로 내려가 「Avatar Studio」 항목의 「그래도 열기」를 누른다.
3. 암호나 Touch ID를 물으면 입력하고, 확인 창이 다시 뜨면 「열기」를 누른다.

「그래도 열기」가 나타나지 않거나 앱이 「손상되었습니다」로 막히면 터미널에서 아래 명령을 실행하고 앱을 다시 연다.

```
xattr -dr com.apple.quarantine "/Applications/Avatar Studio.app"
```

### 4. 쓰는 법

- 처음 열면 「스튜디오를 켜는 중…」이 뜨고, 서버가 준비되면 「카탈로그 없음 · 카탈로그 불러오기」 화면이 나온다. 개발자에게 받은
  마스터 카탈로그 json을 불러오는 것으로 시작한다(`docs/catalog-versions.md`). 불러올 때 카탈로그의 에셋을 내려받으므로 인터넷이 필요하다.
- 화면과 동작은 저장소 스튜디오의 같은 탭과 같다. 없는 탭은 9절이다.
- 앱은 하나만 뜬다. 앱을 한 번 더 열면 열려 있는 창이 앞으로 온다.
- **창을 닫으면 앱이 끝나고, 서버와 돌고 있던 작업(생성 · AI 요청)도 함께 멈춘다.** 작업이 끝난 뒤에 닫는다.
- 카탈로그를 전환하면 서버가 스스로 다시 켜지고 화면이 새로 읽힌다. 창은 그대로다.
- 「Lottie 내보내기」 · GIF는 `~/Documents/Avatar Studio/Exports/<날짜_NN>/`에 쓴다. 저장하면 「Lottie를 저장했습니다」 같은 알림 막대가 뜨고,
  그 막대(「클릭하면 Finder에서 엽니다」)를 누르면 Finder가 그 파일을 보여 준다.
- 모든 아이템의 Lottie 내보내기(「출시」 메뉴, 형식 Lottie)도 앱에서 쓴다. 앱의 이 탭에는 「엔진 빌드」가 없다. 파이썬만 쓰고 Node나 Chrome이 필요 없어서 앱 모드에서 막지 않는다. 같은 내보내기 폴더에 `<날짜_NN>/lottie-release/`
  (모든 아이템의 파츠 Lottie · `release.json` · 보기 페이지)를 쓰고, 알림 막대는 `<날짜_NN>` 폴더를 연다. 몇 분 걸린다. 사용법과 한계는 `docs/lottie-release.md`다.
  앱을 빌드해 실제로 돌려 본 적은 없다(엔드포인트가 앱 모드에서 열려 있다는 시험만 있다).
- 처음 내보낼 때(Lottie · GIF · 작업 내보내기) 맥이 Avatar Studio의 문서 폴더 접근을 묻는다. 허용한다. 허용하지 않았으면 내보내기가 「내보내기 폴더(…)에 쓸 수
  없습니다」로 멈춘다. 그때는 「시스템 설정 → 개인정보 보호 및 보안 → 파일 및 폴더」에서 Avatar Studio의 「문서 폴더」를 켠다.
- 세트 파일 내보내기처럼 브라우저가 내려받던 것은 저장 창이 뜬다.
- 바깥 주소의 링크는 기본 브라우저로 열린다. 앱 창에는 스튜디오만 보인다.
- 서버가 예기치 않게 멈추거나 켠 지 60초가 지나도 답하지 않으면 창에 「스튜디오 서버가 멈췄습니다」, 로그 파일 위치, 「다시 시작」이 뜬다.
- 모션 만들기의 AI 연결은 상단 「설정」에서 정한다(`docs/motion-creator.md` 1절). API 키와 연결 방식은 데이터 폴더의 `.env.local`에 저장되고, 앱을 다시 열어도
  남는다. 「이 맥의 Claude Code」는 앱이 터미널의 `PATH`를 받지 못하므로 로그인 셸의 `PATH`와 흔한 설치 위치에서 `claude`를 찾는다. 찾지 못하면 설정 화면에
  「이 맥에서 claude(Claude Code)를 찾지 못했습니다」가 뜬다. 그때는 API 키 방식을 쓴다.
- 아이템 모션을 저장하면 「개발자에게 넘기려면 상단 「작업 ▾」의 「작업 내보내기」를 누르세요」가 뜬다(8절).

### 5. 파일이 있는 곳

| 무엇 | 위치 |
|---|---|
| 작업 전체(데이터 폴더) | `~/Library/Application Support/Avatar Studio/` |
| 내보내기 | `~/Documents/Avatar Studio/Exports/` |
| 로그 | `~/Library/Logs/Avatar Studio/server.log` |

데이터 폴더 안:

| 이름 | 내용 |
|---|---|
| `catalogs/` | 불러온 카탈로그 버전마다 폴더 하나. 그 버전의 아이템 움직임 설정 · 모션 조각도 이 안에 있다. 점검 기록(`check_runs/`, 보관한 것은 `check_kept/`)도 여기에 생긴다 |
| `user_motions/` | 모션 만들기에서 저장한 내 모션(`u_….json`), 지운 모션은 `.trash/` |
| `sets/` | 저장한 세트 |
| `build/` | 시안 · 아이템 버전 기록 · 가져온 Lottie · 만든 그림 조각 · AI 사용 기록 · 걸린 시간 기록 |
| `.env.local` | 모션 만들기 AI 설정(API 키 포함). 앱이 켜질 때 읽는다. 남에게 보내지 않는다 |
| `catalog/motion_types.json` | 스튜디오에서 저장한 스페셜 아이템의 모션 타입(저장한 적이 있을 때만) |
| `electron/` | 앱 창(Electron)이 스스로 쓰는 파일. 작업이 아니다 |

내보내기 폴더에는 `<날짜_NN>/`(Lottie · GIF, 릴리즈는 그 안의 `lottie-release/`)과 `work-<날짜_NN>.zip`(8절)이 쌓인다. 로그는 10 MB를 넘으면 앱을 켤 때 `server.log.1`로 넘어가고
새 `server.log`가 시작된다. 앱은 자기 묶음(`Avatar Studio.app`) 안에는 아무것도 쓰지 않는다.

### 6. 새 버전 설치

1. 앱을 끝낸다(창을 닫는다).
2. 새 `.dmg`를 열고 `Avatar Studio`를 `Applications`로 끌어 넣어 기존 앱을 바꾼다.
3. 앱을 연다. 3절처럼 다시 막히면 같은 방법으로 연다.

작업은 데이터 폴더에 있으므로 그대로 이어진다. 앱의 버전은 「Avatar Studio」 메뉴 → 「Avatar Studio 정보」에서 본다. 저장한 적 없는 설정(예:
`catalog/motion_types.json`)은 새 버전이 가진 시작 설정을 따른다.

### 7. 앱과 작업 지우기

- 앱만 지우기: `Applications`의 `Avatar Studio`를 휴지통으로 옮긴다. 작업은 남는다. 같은 버전이든 새 버전이든 다시 설치하면 이어진다.
- 작업까지 지우기: 앱을 끝내고 아래 세 폴더를 휴지통으로 옮긴다. 데이터 폴더에는 앱 창의 자체 파일(`electron/`)도 있어서 폴더 하나를 지우면 모두 지워진다.
  - `~/Library/Application Support/Avatar Studio/`
  - `~/Documents/Avatar Studio/`
  - `~/Library/Logs/Avatar Studio/`
- **데이터 폴더를 지우면 불러온 카탈로그, 내가 만든 모션, 세트, 아이템 움직임 설정, 저장한 API 키가 모두 사라진다. 되돌릴 수 없다.** 지우기 전에 8절의 작업 내보내기로
  zip을 만든다. 그 zip은 `~/Documents/Avatar Studio/` 안에 생기므로 위 폴더와 함께 지워진다. 지우기 전에 zip을 그 밖(예: 바탕화면)으로 옮기거나 개발자에게 보낸다.
  쓰던 API 키는 따로 적어 둔다(zip에는 키가 없다).

### 8. 작업 내보내기 · 불러오기

이 맥의 설정과 내가 만든 것을 파일 하나에 모두 저장하고, 그 파일을 다른 맥이나 앱에서 한 번에 불러온다. 스튜디오와 맥 앱의 파일은 서로 통한다.
상단 「설정」 옆의 「작업 ▾」 메뉴에 「작업 내보내기」, 「작업 불러오기…」, 「최근 내보낸 것」(최근 10개, 누르면 Finder에서 연다)이 있다.

「작업 내보내기」를 누르면 묻지 않고 모두 담아 `~/Documents/Avatar Studio/Exports/work-<YYYY-MM-DD_NN>.zip`(저장소 스튜디오는 `output/`)을 만들고 Finder에서 보여 준다.
같은 날 다시 누르면 번호가 `_02`, `_03`으로 올라간다.

담기는 것(있는 것만):

- `manifest.json`: 앱 버전, 만든 시각, 지금 카탈로그 버전(폴더 이름과 `version`), zip의 파일 목록
- `catalog/`: 지금 카탈로그 버전의 아이템 움직임 설정(`accessory_parts.json`), 헤어 설정(`hair_motion.json`), 설정을 저장한 아이템 표시(`reviewed.json`)
- `settings/`: 스페셜 아이템의 모션 타입(`motion_types.json`), 코드 모션의 릴리즈 표시(`code_tests.json`), 점검에서 「문제 아님」으로 숨긴 것(`check_ignores.json`)
- `outfits/outfit_values.json`: 의상 조정(상의 맞춤 · 엉덩이 폭 · 다리 허용 범위)과 조각 수정. 앱은 앱에서 저장한 것만, 저장소 스튜디오는 git 파일의 값 전부
- `user_motions/`: 내가 만든 모션(휴지통에 있는 것은 빠진다). 파츠 v2의 모션은 그 안의 `v2/`에 있다
- `sets/`: 저장한 세트
- `drafts/`: 올린 SVG 시안. 버전마다 그림, 고친 조각, 메모와 「괜찮음」 표시
- `memos/`: 옷과 모션에 남긴 메모(`memos.json`)와 읽는 글(`메모.md`: 처리하지 않은 것만. 개발자가 Claude에게 그대로 준다). 「모션 점검」에서 「이대로 괜찮음」을 누른 것은 `kept.json`
- `history/`: 작업 내역의 시안(모션 시안, 아이템 버전)과 베이스로 가져온 Lottie

담기지 않는 것: **API 키와 `.env.local`**(AI 설정은 맥마다 다시 한다), 카탈로그와 에셋, 모션 조각(`rigged/`), 휴지통, 점검 기록과 기준 그림(`check_base/`), 관절 허용 범위(git 파일이라 앱에서 바꿀 수 없다).

「작업 불러오기…」로 파일을 고르면 무엇이 들어올지 먼저 보여 준다(아직 아무것도 바꾸지 않는다). 묶음마다 「새로 추가」, 「파일의 내용으로 바뀜」, 「같아서 그대로」, 「사본으로 추가」, 「불러올 수 없음」(이유는 펼쳐서 본다)의 수가 나온다.
「불러오기」를 누르면 모두 들어온다. 하나씩 고르지 않는다.

- **불러오기 직전에 지금 작업을 자동으로 저장한다**(내보내기와 같은 곳의 `work-….zip`, 이름은 끝난 뒤 알림에 나온다). 저장하지 못하면 불러오지 않는다. 바뀐 것을 되돌리려면 그 파일을 불러온다. 새로 추가된 것은 되돌려도 남는다.
- 둘 다 있고 내용이 다르면 파일의 내용으로 바뀐다. 여기에만 있는 것은 그대로 남는다.
- 바뀐 내 모션과 SVG 시안은 휴지통에도 남는다. 모션의 릴리즈 표시도 파일을 따른다. 바뀐 v1 모션의 아이템 조각은 지워지니 다시 생성한다.
- 내 모션이나 세트의 파일이 깨져 읽을 수 없으면 그대로 두고, 불러온 것을 사본(`u_이름_2`, `세트id-2`)으로 넣는다.
- 아이템 움직임 설정(악세사리·바디템·헤어)은 파일을 만든 카탈로그 버전이 지금 쓰는 버전과 같을 때만 들어온다. 다르면 창에 안내가 뜨고 빠진다.
  상단 「카탈로그 ▾」에서 그 버전으로 바꾼 뒤 다시 불러온다. 이 카탈로그에 없는 아이템, 읽을 수 없는 모션·세트·시안도 빠진다.
- 아이템 움직임 설정이 들어오면 그 아이템을 다시 생성한다. SVG 시안은 조각을 다시 만들고 점검한다(확정한 버전, 없으면 마지막 버전. 다른 버전은 열어서 「다시 점검」).
- 작업 내역의 시안은 원래 만든 때로 들어온다. 새 것을 만들 때 최근 50개만 남는 것은 전과 같다.
- 작업 파일이 아니거나 안의 파일이 JSON이 아니면 아무것도 불러오지 않는다. 32 MB까지다.

**메모.** 디자이너는 아이템의 「포즈 보기」와 모션(파츠 v2)의 「메모」에서 개발자에게 전할 말을 남긴다. 모션의 메모는 멈춘 프레임과 입은 옷이 함께 남는다. 상단 「메모 ▾」의 「메모 보기」에 모두 모이고(단추의 숫자는 처리하지 않은 메모), 「열기」는 그 포즈나 프레임을 연다.
메모마다 오른쪽 「복사하기」, 목록 위 「전체 복사」가 어느 옷 · 모션의 어디에 남긴 메모인지(입은 것, 답, 처리함까지) 글로 복사한다.
메모는 이 맥에만 저장되니 파일로 보낸다. 「메모 내보내기」는 메모와 답만 담은 `memo-<YYYY-MM-DD_NN>.zip`을 만들고, 「메모 불러오기」는 파일에서 메모와 답만 넣은 뒤 「메모 보기」를 연다(작업 파일을 골라도 메모만 들어온다. 내 메모의 말이 바뀔 때만 먼저 저장한다).

1. 디자이너: 모션의 「모션 점검」으로 고칠 곳을 먼저 본다. 전할 것은 그 줄의 「메모로 남기기」(점검이 한 말이 적힌 채 열린다)로, 괜찮은 것은 「이대로 괜찮음」으로 표시한 뒤 「메모 내보내기」로 만든 파일을 보낸다.
2. 개발자: 「메모 불러오기」로 들이고 하나씩 열어 고친 뒤 「처리함」을 누른다. 전할 말은 「개발자의 답」 한 줄(200자)로 남긴다. 다시 「메모 내보내기」로 보낸다.
3. 디자이너: 불러오면 「처리함」 표시와 답이 붙는다. 같은 자리에 메모를 다시 쓰면 할 것으로 돌아가고 답은 지워진다.

「이대로 괜찮음」은 점검이 그때 한 말과 입은 옷이 같을 때만 통한다(`pipeline/memos.py` `kept`): 모션이나 옷이 바뀌어 말이 달라지면 다시 나온다. 「관절이 튐」과 「시작·끝 자세」는 옷과 상관없어 모든 옷에 통한다. 불러오면 내 것에 더해지고, 「다시 볼 것으로」 되돌린 것은 zip으로 전해지지 않는다. 점검 탭의 숨기기(`catalog/check_ignores.json`)와는 따로다.

같은 자리의 메모나 답이 서로 다르면 파일의 것으로 바뀐다. 올린 시안의 메모는 「메모 보기」에 없고 시안에 담겨 간다. 시안 화면에서 그 시안 것만 내보낼 수도 있다.

### 9. 앱에 없는 것

- 연기 메뉴, 점검 탭의 「액팅」, v1 모션 탭의 `점검` 버튼(점검 탭의 「모션」으로 본다), 「출시」 메뉴의 「엔진 빌드」. 저장소 스튜디오(`./studio.sh`)에는 모두 있다(엔진 빌드는 `--engine-build`로 켰을 때).
- 시안의 「반영」(저장소의 파일을 바꾼다). 「+ SVG 올리기」부터 점검, 고치기, 「확정」까지는 앱에도 있다: 점검할 그림을 앱이 직접 그려서(`app/page_script.js`) Node와 Chrome이 없어도 결과가 스튜디오와 같다. 확정한 SVG는 내려받아 어드민에 올리고, 고친 조각과 메모는 「메모 N개 내보내기」로 개발자에게 준다.
- 카탈로그 옷의 조각을 저장한 뒤의 자동 점검과 「Claude 검사」(시안에는 둘 다 있다). 「의상 조정」 · 「조각 수정」 저장은 앱에도 있다. 저장한 뒤에는 「포즈 보기」에서 눈으로 확인한다.
- 점검 탭의 「확인된 그림」은 기준 그림이 이 맥에만 저장된다(`check_base/`). 앱을 처음 쓰면 모든 옷이 「기준 없음」으로 나오고, 보고 「기준으로 저장」한 뒤부터 비교한다. 「문제 아님」으로 숨긴 것은 `catalog/check_ignores.json`에 담기고 작업 파일로 전해진다. 기준 그림은 전해지지 않는다.
- 자동 업데이트.

### 10. 문제가 생기면

개발자에게 아래를 함께 보낸다.

1. **앱 버전**: 메뉴 「Avatar Studio」 → 「Avatar Studio 정보」에 보이는 값(`<날짜>-<커밋 해시>` 형태, 예: `20261124-e1b6ec1`).
2. **로그**: `~/Library/Logs/Avatar Studio/server.log`. 문제가 생긴 직후의 마지막 100줄 정도면 된다. 「스튜디오 서버가 멈췄습니다」 화면에도 이 경로가 적혀 있다. 로그에는 API 키가 들어가지 않는다.
3. 무엇을 하다가 어떻게 됐는지(누른 탭 · 단추, 화면에 뜬 문구).

앱이 아예 열리지 않으면 3절의 명령을 먼저 해 본다. 그래도 안 되면 앱 버전과 맥 버전(macOS 14 이상인지)을 알려 준다.

## 파츠 버전별 앱

「Avatar Studio v1」과 「Avatar Studio v2」는 파츠 버전 하나만 쓰는 앱이다. 상단에 「파츠 ▾」가 없고, 다른 버전의 화면이 나오지 않는다.

- v1 앱에는 「포즈 보기」 · 「SVG 올리기」 · 「메모」가 없다(모두 v2 옷의 기능). v2 앱의 「출시」 메뉴에는 「아이템별 Lottie 내보내기」만 있다(`docs/item-lottie-v2.md`).
- 세 앱(「Avatar Studio」, v1, v2)은 나란히 설치할 수 있다. 이 문서의 폴더 이름 `Avatar Studio`는 앱 이름을 따라 `Avatar Studio v1` · `Avatar Studio v2`가 된다.
- 새로 설치한 앱은 비어 있다. 쓰던 작업은 예전 앱의 「작업 내보내기」로 저장하고 새 앱의 「작업 불러오기」로 넣는다. 카탈로그는 새 앱에서 다시 불러온다.

## 개발자용

### 11. 구조

- `app/main.js` · `lib.js`가 창을 만들고 빈 포트에 서버(`tools/studio_server.py`)를 앱 안의 Python으로 띄운다. 창을 닫으면 서버의 프로세스 그룹을 통째로 끝낸다.
  동작과 파일은 `app/README.md`의 「동작」 · 「파일」에 있다.
- 서버 환경은 `AVATAR_APP=1`, `AVATAR_DATA_DIR=~/Library/Application Support/Avatar Studio`, `AVATAR_OUTPUT_DIR=~/Documents/Avatar Studio/Exports`,
  `PYTHONDONTWRITEBYTECODE=1`(`app/lib.js`의 `serverEnv`)이다. `AVATAR_DATA_DIR`와 `AVATAR_OUTPUT_DIR`는 앱이 직접 정해서, 앱을 연 환경에 같은 이름이 있어도
  앱의 값을 쓴다. 그 밖의 `AVATAR_*_DIR`(`AVATAR_CATALOGS_DIR`, `AVATAR_SETS_DIR` 등)는 환경에 있으면 그대로 서버에 넘어가 데이터 폴더보다 먼저 쓰인다.
- 앱에는 `.env.local`을 환경에 넣어 주는 `./studio.sh`가 없다. 서버가 켜질 때 데이터 폴더의 `.env.local`에서 설정 화면의 값(`MOTION_AI`, `ANTHROPIC_API_KEY`,
  `MOTION_AI_MODEL`, `MOTION_AI_EFFORT`, `MOTION_AI_MAX_TOKENS`)과 `AVATAR_ASSET_BASE_URL`만 환경에 넣는다(`studio_server.load_app_settings`, `APP_ENV_NAMES`).
  환경에 이미 있는 값이 먼저다. `AVATAR_DATA_DIR`가 없으면(저장소) 읽지 않는다.
- 스튜디오 서버가 쓰던 곳은 `pipeline/app_paths.py`의 `data_path()`를 거친다. `AVATAR_DATA_DIR`가 없으면 저장소 뿌리라서 `./studio.sh`는 예전과 똑같이 쓴다.
  `run.sh` 같은 명령줄 도구는 지금도 저장소 아래에 쓴다.
  스튜디오가 저장하는 git의 설정(`catalog/motion_types.json`)은 `app_paths.writable_setting`이 데이터 폴더에 저장하고, 저장한 적이 없으면 소스의 파일을 읽는다.
  의상 조정과 조각 수정(`tools/pose_rig_lab/`의 `top_fits` · `hip_widths` · `item_rules` · `part_overrides`)은 앱에서 바꾼 옷의 값만 데이터 폴더의 `outfit_values.json`에 두고
  앱 묶음의 값 위에 덮어 읽는다(`studio_server.outfit_values` · `write_outfit`). 그래서 앱에서 손대지 않은 옷은 새 버전 앱의 값을 따른다.
- 앱은 묶음 안에 아무것도 쓰지 않는다. `tests/test_app_like_run.py`가 아무도 쓸 수 없는 소스 복사본으로 서버를 돌려 확인한다.

### 12. 빌드와 확인

Apple Silicon 맥에서 한다. 명령과 개발 실행(`npm start`)은 `app/README.md`가 정본이다. 여기에는 요약만 둔다.

```
(cd app && npm install)          # 처음 한 번
./app/build.sh                   # → dist/Avatar Studio-<YYYYMMDD>-<git 짧은 해시>.dmg
./app/build.sh --parts=v2        # 파츠 v2만 쓰는 앱 「Avatar Studio v2」 (v1도 같다)
./app/build.sh --dirty           # 커밋하지 않은 변경이 있어도 빌드, 버전 끝에 -dirty
./app/verify.sh "app/build/electron/mac-arm64/Avatar Studio.app"   # 만든 앱 확인 (build.sh가 마지막에 돌린다)
(cd app && npm test)             # lib.js 시험 (node:test)
```

- Node: 이 맥의 24(`~/.nvm`)로 확인했다. 최소 버전은 확인하지 않았다. Node와 Electron(45.4.1) · electron-builder(26.18.0, `app/package.json`에 고정)는
  **빌드하는 맥에만** 필요하다.
- 빌드할 때마다 인터넷이 필요하다. pip가 매번 PyPI에 묻는다. 저장해 두는 것은 Python 배포본(`app/build/cache/`)뿐이다. Python 배포본은 `app/python.lock`의
  주소 · sha256으로 고정한다.
- Python 패키지는 `app/python-constraints.txt`의 버전으로 설치한다(`requirements.txt`가 끌어오는 패키지까지, 마지막으로 확인한 앱의 버전). pip는 빌드하는 맥의
  pip 설정(`PIP_*` 환경 변수, `pip.conf`)을 읽지 않는다. 버전을 바꾸는 법은 `app/README.md` 「빌드」에 있다.
- 처음 내보낼 때 맥이 보이는 문서 폴더 권한 문구는 `app/electron-builder.yml`의 `mac.extendInfo`(`NSDocumentsFolderUsageDescription`)다. 빌드가 `Info.plist`에 이 값이
  있는지 본다.
- 앱 버전은 `<YYYYMMDD>-<git 짧은 해시>`이고 `app/version.json`에 쓴다(git 제외). git이 추적하는 파일에 커밋하지 않은 변경이 있으면 빌드가 멈춘다.
- `verify.sh`는 서명, 앱 Python의 패키지 import, 앱의 서버가 임시 데이터 폴더에서 `/viewer.html` · `/app-mode.js` · `/api/catalogs`에 답하는지, 묶음에 들어가면 안 되는 것
  (`.env.local`, `catalogs/`, `build/`, `user_motions/`, `sets/`, `output/`, `__pycache__`, `node_modules`)이 없는지, 크기를 본다.
- 서명은 ad-hoc(`codesign -s -`)이다. 받는 맥이 처음 열 때 막히는 것은 의도된 동작이고 1~3절에서 안내한다.

### 13. 앱에 넣는 소스

`app/build.sh`의 `keep` 함수가 **git이 추적하는 파일**(`git ls-files`) 중에서만 고른다. 이 맥의 작업(`catalogs/`, `build/`, `user_motions/`, `.env.local`, `output/`)은 git에 없어서 들어가지 않는다.

| 들어간다 | 들어가지 않는다 |
|---|---|
| `pipeline/` 전체, `tools/pose_rig_lab/`, `tools/joint_split/`(모아보기 v1), `tools/render_server.js` | `tools/`의 다른 하위 폴더와 `*.js` · Node 패키지 파일 |
| `tools/*.py`(최상위만) | `catalog/model_contract/`, `catalog/judge_eval/`(연기 모델 데이터) |
| `catalog/`(스튜디오 화면 · 스크립트 · 설정) | `engine/`, `tests/`, `docs/`, `training/`, `parts/`, `reference/`, `sets/`, `app/`, 저장소의 스크립트와 문서 |

- 새 파일은 git에 추가하고(`git add` 뒤 커밋) 빌드해야 앱에 들어간다. 추적하지 않는 새 파일은 빌드가 멈추지 않고 그냥 빠진다(작업 트리 검사가 추적하는 파일만 보기 때문이다). 앱에서 import 오류가 나면 이것부터 본다.
- Lottie 릴리즈(`docs/lottie-release.md`)가 더한 `pipeline/lottie_release.py` · `catalog/release/` · `catalog/studio/avatar-core.js`는 `keep`의 `pipeline/*` · `catalog/*`에 이미 걸려서 `build.sh`를
  고칠 필요가 없다(릴리즈 보기 페이지가 복사하는 `catalog/vendor/lottie.min.js`도 같다). **이 파일들을 커밋하기 전에 만든 앱에는 없다.** `tools/studio_server.py`가 시작할 때 `lottie_release`를 import하고
  `catalog/studio/boot.js`가 `avatar-core.js`를 불러오므로, 두 파일이 빠진 앱은 서버가 켜지지 않거나 스튜디오 화면이 뜨지 않을 것이다(읽어서 짐작한 것이고 그렇게 만든 앱으로 확인하지는 않았다).
  `--dirty`로 빌드해도 같다(`git ls-files`만 담는다). 이 파일들을 서버 · 화면 변경과 한 번에 커밋한 뒤 빌드한다.
- 서버가 `tools/` 하위 폴더의 파일을 부르게 되면 `build.sh`의 `keep`에 더해야 한다(지금은 `tools/pose_rig_lab/`과 `tools/joint_split/`).
- Python과 패키지는 `requirements.txt`를 arm64 휠로만 설치한다. 휠이 없는 패키지가 있으면 빌드가 멈춘다.
- 앱의 서버가 부를 수 있는 Node · Chrome(puppeteer) · `llama-server` · Rust 엔진은 앱에 없다. 앱에 남는 탭의 흐름은 이것을 부르지 않아야 한다. 창을 그리는
  Electron의 Chromium은 정해 둔 점검 스크립트만 쓴다(`app_paths.page_script`, `app/page_script.js`의 `SCRIPTS`).

### 14. 앱 모드가 막는 것

`AVATAR_APP=1`이면 서버가 `app_blocked`로 앱에 없는 기능의 엔드포인트를 404 `{"error": "앱에 없는 기능입니다"}`로 거절하고, 페이지는 `/app-mode.js`의 `window.AVATAR_APP`을 읽어
그 탭과 단추를 그리지 않는다. 막는 경로 목록은 **`tools/studio_server.py` 맨 위 docstring의 마지막 문단과 `APP_LEFT_OUT` · `APP_LEFT_OUT_ACTIONS`**가 정본이다. 여기에 옮겨 적지 않는다.
`AVATAR_APP`이 없으면 아무것도 막지 않는다. 시험은 `tests/test_app_mode.py` · `tests/viewer_app_mode.js`다.

- 새 기능이 Node나 Chrome을 부르면 앱 모드에서 숨기고 엔드포인트를 `APP_LEFT_OUT`에 더한다(`CLAUDE.md` 「공통」).
- 앱에 남는 탭이 부르는 엔드포인트는 막지 않는다. 그 목록도 서버 docstring의 같은 문단에 있다.

### 15. 작업 zip을 저장소에 반영

자동으로 들여오는 기능은 없다. zip을 받으면 **빈 폴더에 풀어** `manifest.json`의 `app`(앱 버전)과 `catalog`(카탈로그 버전)를 먼저 본다. 아래는 zip의 파일이 저장소의 어느 파일에 대응하는지다.

| zip의 파일 | 저장소에서 대응하는 것 | 반영 |
|---|---|---|
| `manifest.json` | 없음 | 만든 앱 · 카탈로그 버전 · 시각 확인용 |
| `catalog/accessory_parts.json` | `catalog/accessory_parts.json`(시험 설정, 처음 불러올 때의 시작 설정, 엔진 기준 파일의 설정) | `git diff`로 바뀐 아이템을 보고 옮긴다. 바꾸면 `engine/scripts/fixtures.sh` → `cd engine && cargo test`를 돌린다 |
| `catalog/hair_motion.json` | `catalog/hair_motion.json` | 위와 같다(엔진 기준 파일은 아니다) |
| `catalog/reviewed.json` | 없음(카탈로그 버전 폴더에만 있다) | 어떤 아이템의 설정을 저장했는지 보는 용도 |
| `settings/motion_types.json` | `catalog/motion_types.json` | `git diff`로 보고 옮긴다 |
| `outfits/outfit_values.json` | `tools/pose_rig_lab/`의 `top_fits.json` · `hip_widths.json` · `item_rules.json` · `part_overrides.json` | 저장소 스튜디오에서 「작업 불러오기…」를 하면 이 파일들에 들어간다. `git diff`로 보고 `tools/pose_rig_lab/build.py --page-only`로 페이지를 다시 만든 뒤 점검한다 |
| `user_motions/<이름>.json` | `user_motions/<이름>.json`(git 제외, 맥마다) | 그 폴더에 넣으면 스튜디오 모션 탭에 나온다. `motions.ALL`에는 들어가지 않는다(시험 · 전체 점검 · 엔진 묶음이 보지 않는다) |
| `sets/<id>.json` | `sets/<id>.json`(git이 추적함) | 필요한 세트만 복사한다 |
| `settings/code_tests.json` · `settings/check_ignores.json` · `drafts/` · `history/` | 없음(맥마다) · `catalog/check_ignores.json` · 없음 · 없음 | 「작업 불러오기…」로 들인다 |
| `memos/` | 없음(맥마다 `outfit_drafts/`에 있다) | 「메모 불러오기」로 들이거나 `메모.md`를 읽는다(8절 「메모」) |

- zip의 아이템 설정은 `manifest.json`의 카탈로그 버전에서 저장한 것이다. 시험은 고정본(`tests/fixtures/catalog/`, 0.52.5)으로 돌아서, 버전이 다르면 옮긴 뒤 `pytest`와 `cargo test`가 통과하는지 본다.
- 설정을 옮긴 커밋은 아이템 하나에 하나로 쪼갠다(`CLAUDE.md` 「공통」의 커밋 규칙).

### 16. 시험

앱 쪽 시험은 전체 시험(`.venv/bin/python -m pytest tests/`)에 들어 있다.

| 시험 | 보는 것 |
|---|---|
| `tests/test_app_paths.py` | `AVATAR_DATA_DIR`가 있을 때와 없을 때의 쓰는 곳 |
| `tests/test_app_mode.py` · `tests/viewer_app_mode.js` | 앱 모드에서 빠지는 탭 · 단추와 404, 앱 모드가 아니면 그대로인 것 |
| `tests/test_app_like_run.py` | 쓸 수 없는 소스 복사본과 `node`가 없는 `PATH`로 서버를 돌려, 남는 탭의 주요 흐름(카탈로그 불러오기 · 아이템 설정 저장 · 모션 만들기 · 세트 저장 · 내보내기 · 설정 저장)이 통하고 쓴 것이 데이터 · 내보내기 폴더에만 있는지, 서버를 다시 켜도 저장한 설정이 남는지 |
| `tests/test_work_export.py` | 작업 zip의 파일 목록(모두 담김) · `manifest.json` · API 키가 없음 · 휴지통 모션과 링크 파일이 빠짐 · 내보내기 폴더에 쓸 수 없을 때의 문구 |
| `tests/test_export_avatar.py` | 모션 탭에서 내보낸 Lottie의 표식에 든 아바타 조합과 조각 도장 |
| `tests/test_work_import.py` | 작업 불러오기: 들어올 것을 먼저 보이고 아무것도 쓰지 않음 · 모두 들어오고 그 전에 지금 작업을 저장함(그 파일로 되돌아감) · 바뀐 내 모션과 시안은 휴지통 · 시안·작업 내역·숨긴 점검·릴리즈 표시의 왕복 · 이상한 SVG와 기록은 빠짐 · 다른 카탈로그 버전의 아이템 설정은 빠짐 · 깨진 zip은 통째로 거절 · zip 안의 이름이 경로가 되지 않음 · 「작업 ▾」 화면(`tests/viewer_work.js`) |
| `tests/test_memos.py` · `tests/test_motion_check.py` | 메모가 작업 zip으로 오가고 「처리함」이 돌아오는지, 모션 점검이 망가진 모션을 찾는지, 스튜디오와 앱 모드에서 「모션 점검」·「메모」를 눌러 본 결과 |
| `tests/test_local_settings.py` · `tests/test_motion_ai.py` | 「이 맥의 Claude Code」 찾기와 `claude` 하위 프로세스의 `PATH` |
| `app/test/lib.test.js` (`cd app && npm test`) | `lib.js`: 포트 · 서버 환경 · 주소 판정 · 프로세스 종료 · pid 파일(지우지 못해도 시작은 계속) |

화면 확인(다른 맥이나 새 사용자 계정): `.dmg` 설치 → 처음 열기 → 카탈로그 불러오기 → 아바타 모션 생성 → 아이템 저장 → 작업 내보내기 → 창을 닫고 다시 열어 작업이 남았는지.
