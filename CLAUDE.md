# avatar-studio

## 공통

- 응답은 항상 한글로 출력, 장황하게 설명하지 않고, 한국 사람이 이해하기 쉽게 핵심위주로 출력함. 
- **스튜디오와 앱은 파츠 v2만 쓴다**(v1은 2026-12-29에 지웠다. 지우기 전은 태그 `parts-v1-last`, 이름은 v1에서 왔지만 남는 코드는 `docs/v2-only.md`). 화면의 여러 탭이 쓰는 것은 `store.js` · `ask.js`에 둔다. 연기는 화면이 없다: 계산은 엔진이 쓰므로 남아 있다.
- 그림(Figma 에셋)은 바꿀 수 없다. 에셋에 없는 모양은 기존 파트의 위치·크기에서 계산해 그려 넣는다.
- 모션·액팅을 만들 때는 **다른 모션과 자연스럽게 이어져야 하고, 눈·입·머리·효과가 하나의 동작으로 어우러져야
  한다.** 시작과 끝은 쉬는 얼굴로 이어지고, 바뀌는 순간은 한 프레임에 튀지 않는다. 동시에 여러 부위가 따로 놀지 않게
  함께 들어가거나(감정이 바뀔 때 깜빡임과 고개가 같이), 순서를 두어 한 가지씩(메롱: 혀 → 윙크 → 눈 뜸 → 혀 들어감) 움직인다.
  겹치는 동작끼리 같은 부위를 다투면(윙크 중 깜빡임, 두 눈 찡긋 위 윙크) 하나만 남긴다.
- 수치는 처음부터 확정하지 않는다. 만든 뒤 스튜디오에서 보고 조정한다. 사용자가 여러 번 보고 정한
  값(볼 홍조의 크기·진하기 등)은 바꾸기 전에 확인을 받는다.
- 여러 감정·아이템에 넓힐 일은 대표 몇 개를 먼저 만들어 보이고, 사용자가 보고 괜찮다고 하면 넓힌다.
- 모든 의상에 맞추는 것이 목표지만, 안 되는 아이템을 억지로 맞추느라 다른 옷의 완성도가 떨어지면 그 아이템만 예외로
  팔·다리 움직임을 포기한다.
  공통 규칙에 그 아이템용 예외를 덧대지 않는다.
- 어색하다는 말이 거듭 나오면 방법을 덧대지 말고 되돌린다. 그 뒤 사용자가 정한 최소안으로 간다.
  시도했다가 뺀 방법은 이유와 함께 가이드에 남긴다.
- 확인 방법:
  - 스튜디오: `./studio.sh --open`. 서버는 실행할 때의 코드로 리깅하므로, 파이프라인을 고쳤으면 다시
    실행한다. 모션을 바꾸면 그 모션의 아이템 조각이 낡은 것이 되므로 스튜디오에서 다시 생성한다.
  - 카탈로그: 이 맥에 불러온 버전은 `catalogs/<버전>/`(git 제외)에 하나씩 있고 `catalogs/current`가 지금 버전을 가리킨다
    (`pipeline/catalog_store.py`, `docs/catalog-versions.md`). 처음 열면 「카탈로그 없음」 화면이 뜨니 마스터 json을 불러온다
    (터미널은 `./fetch_catalog.sh <json>`). 전환하면 서버가 다시 켜진다. 모션 조각(`rigged/`)·점검 기록·아이템 모션 설정은 버전마다 따로다.
    새 버전은 기본 몸·얼굴, 기준 아바타, 레이어 규칙이 이전 버전과 같을 때만 그림이 같은 아이템의 모션 조각을 이전 버전에서 가져오고
    (`pipeline/catalog_art.py`), 새 아이템은 「신규」, 그림이 바뀌었는데 설정이 있는 아이템은 「다시 맞춰야 함」으로 표시한다.
    시험·엔진 기준 파일은 `tests/fixtures/catalog/`(0.52.5)로만 돈다(`AVATAR_CATALOG_DIR`, `tests/conftest.py`).
  - 스튜디오 메뉴(2026-12-28): 아이템 [아이템 · 세트](움직임은 아이템을 고르면 목록 아래 바에 나오는 「모션 수정」 · 「모션 추가」 단추), 모션 [모션](만들던 작업은 모션 탭 · 아이템 탭 목록 위 왼쪽의 「작업 내역 ▾」), 리깅, 검수 [모아보기 · 점검], 출시(내보내기). 탭을 더하면
    `catalog/viewer.html`의 `#modes`(메뉴는 `data-menu`)와 `main.js`의 `TAB_NOTES`(탭에 마우스를 올리면 나오는 한 줄 설명)에 함께 넣고, 시험은 `tests/open_tab.js`로 탭을 연다.
    화면에 쓰는 이름(2026-12-28): 한 벌 옷은 「셋업」(문서와 코드의 일체형), 만든 모션과 연출안은 「시안 1」, 아이템 쪽은 「움직임」, 자세 목록은 「포즈」, 디자이너 포즈 동작01~06은
    「한 다리 들기」 같은 이름(`POSE_LABEL`: `main.js`와 `tools/pose_rig_lab/page.html`, 같아야 한다). 기록 · 메모 · 코드에는 원래 이름(동작01)이 남는다.
    화면의 모양(2026-12-28): 화면을 바꾸는 탭은 `.seg`(회색 바탕에 흰 칸), 거르기·고르기는 `.chips`(옅은 파랑, 글자는 검정) 두 가지만 쓴다. 글자 크기는 11·12·13·14·16·20px만 쓴다. 얼굴 이름은 `itemLabel`(「인상 1-01」)로 보인다.
  - 스튜디오 **점검 탭**(`tools/check_all.py`): 평소에는 대표 점검, 전체 점검은 공통 규칙을 바꿨을 때처럼 필요할 때만 한다.
    항목 · 기준 · 걸리는 시간 · 기록은 `docs/parts-v2.md`의 「점검 탭」부터 「조합 점검」까지에 있다.
    항목의 화면 이름은 `checks.js`의 `CHECK_GROUPS`, 문제 아님으로 숨긴 것은 `catalog/check_ignores.json`에 있다.
  - **점검 체크리스트** `docs/check-checklist.md`: 점검에서 나온 문제를 고치면 `catalog/check_fixed.json`에 경우(묶음·대상·모션·종류)·원인·
    고친 곳·다시 안 생기게 한 장치를 적고 `tools/check_all.py --checklist`로 문서를 다시 만든다. 같은 경우가 다시 나오면 점검 결과에
    「전에 고친 문제가 다시 생김」, 숨긴 것이 다시 나오면 「이전에 숨김」으로 나온다.
  - **메모**(`pipeline/memos.py`): 디자이너가 옷의 포즈와 v2 모션의 프레임에 남긴 말. 상단 「메모 ▾ → 메모 보기」에 모이고(하나씩 · 전체 복사), 「메모 내보내기 · 불러오기」의 메모만 담은 파일(`memo-….zip`)로 오간다. 메모마다 쓴 사람의 id(앱에 로그인한 계정)가 남는다.
  - 걸린 시간: 스튜디오 서버가 요청·작업·화면 단계마다 걸린 시간을 `build/studio_timing.jsonl`에 남긴다.
    `.venv/bin/python tools/timing_report.py`로 어디서 시간이 드는지 본다(`--since HH:MM`, `--last N`).
  - 시험과 점검이 켜는 Chrome은 `tools/chrome_path.js`의 전용 Chrome이다(`./run.sh`가 설치, 버전도 거기에; `./studio.sh`도 켤 때 부른다). 맥의 Google Chrome을 화면 없이 켜지 않는다: 남으면 맥이 이미 켜진 것으로 봐서 사용자의 Chrome이 열리지 않는다.
  - 테스트: `.venv/bin/python -m pytest tests/`. 여러 시험이 쓰는 도우미(스튜디오 서버 · 조각 저장소)는 `tests/studio_fixtures.py`에 두고 다른 시험 파일에서 가져오지 않는다.
  - **모션 전후 비교**(`tools/pose_rig_lab/motion_compare.py --expect <바꾸려던 모션·옷>`): 모션 · 그리는 규칙 · 옷 데이터를 고쳤으면 커밋하기 전에 돌린다. 바꾸려던 것 말고
    달라진 모션이 없어야 하고(끝코드 0), 보지 못한 옷이 없어야 한다. 예상하지 않은 변화와 전후 그림(`build/motion_compare/index.html`)은 사용자에게 알리고, 통과시키려고 `--expect`에 더하지 않는다. 결함은 「모션 점검」이 따로 찾는다(`docs/parts-v2.md`).
  - **출력 해시**(`tools/output_hashes.py`, 약 1분): 모든 아이템 조각과 코드 모션, v2의 얼굴·헤어·모자·든 것을 `tests/fixtures/output_hashes.json`과 비교해 바뀐 아이템과 모션의 이름을 보여 준다(`tests/test_output_hashes.py`).
    실패하면 나온 이름을 스튜디오에서 보고 사용자에게 알린다. 의도한 변경이고 사용자가 괜찮다고 할 때만 `--accept`로 다시 쓴다. 통과시키려고 다시 쓰지 않는다.
  - **출시 점검**(`tools/release_check/release_check.py`): 맥 앱이나 앱 개발 쪽에 넘길 파일을 만들기 전에 돌린다. 내보낸 엔진 데이터와 Lottie를 엔진 · iOS · Android에서 재생해
    스튜디오 그림과 비교한다. 출시 전에 할 점검의 순서와 통과 기준은 `docs/release-check.md`에 있다.
  - **점검 뒤 결함 기록**: 점검에서 찾은 결함은 고치든 안 고치든 그 작업 안에서 기록한다.
    1. 적는 곳: 스튜디오 화면에서 보이는 결함은 `catalog/check_fixed.json`에 적고 `tools/check_all.py --checklist`로 `docs/check-checklist.md`를 다시 만든다.
       내보낸 파일(Lottie · 엔진 데이터)이나 점검 도구에서만 생기는 결함은 `docs/release-check.md`의 「결함과 고친 방법」에 한 줄을 더한다.
    2. 적는 것: 날짜, 무엇이 보였나(옷 · 모션 · 프레임), 원인, 고친 방법(파일과 함수), 다시 안 생기게 막는 것(시험이나 점검의 이름).
    3. 고치면 그 결함을 다시 찾아낼 시험이나 점검을 하나 더하고, 고치기 전 코드에서 실패하는지 본다. 기계가 판정하지 못하는 것(표정이 어울리는지)은 그렇게 적고 사람이 볼 화면을 쓴다.
    4. 고치지 않은 것은 `docs/release-check.md`의 「남은 것」에 크기와 이유를 적고 사용자에게 알린다.
    5. 점검이 틀린 경우(문제가 아닌데 걸림)도 원인을 적는다. 통과시키려고 기준이나 허용 오차를 넓히지 않는다.
    6. 새 결함을 고치기 전에 두 문서에서 같은 증상과 「해 봤다가 뺀 방법」을 먼저 찾아본다.
  - **놓친 것 관리**(`docs/missed.md`, 모든 맥에서 이어서 쓴다): 작업이 끝났다고 말하기 전과 맥 앱 · 엔진 패키지를 만들기 전에 그 문서의 「끝내기 전에 볼 것」을 따른다.
    빠뜨린 것을 사용자가 짚거나 스스로 찾으면 그 작업 안에서 「놓친 것」 표에 한 줄을 더하고 함께 커밋한다(커밋은 요청받았을 때). 개인 메모리에만 적지 않는다. 같은 것을 두 번 놓치면 글이 아니라 시험이나 스크립트로 막는다.
  - 맥 앱(`app/`): 빌드 `./app/build.sh`(커밋하지 않은 변경이 있으면 멈춤, `--dirty`로 허용), 확인 `./app/verify.sh`, 셸 시험 `cd app && npm test`. 앱의 Python 패키지 버전은 `app/python-constraints.txt`로 고정한다(`requirements.txt`를 바꾸면 함께 고친다, `app/README.md`). 설치·사용·빌드 설명은 `docs/studio-app.md`.
  - git worktree(`catalogs/`가 없음)에서는 도구(`tools/face_sheet.py`, `output_hashes.py` 등)에
    `AVATAR_CATALOG_DIR=tests/fixtures/catalog`를 준다. 안 주면 「카탈로그를 먼저 불러오세요」로 멈춘다.
- 맥 앱(`docs/studio-app.md`): 저장소 뿌리(`ROOT`) 아래에 쓰는 코드는 `pipeline/app_paths.py`의 `data_path`를 거친다. 앱은 자기 묶음(`ROOT`) 안에 쓰지 않고 `AVATAR_DATA_DIR` 아래에만 쓴다.
  리깅 테스트 페이지를 그리는 점검 스크립트는 `app_paths.page_script`로 부른다(앱에서는 앱의 Electron이 돌린다). 그 밖에 Node나 Chrome이 필요한 기능은 앱 모드(`AVATAR_APP=1`)에서 숨기고 엔드포인트를 `studio_server.APP_LEFT_OUT`에 더한다.
- 작업 zip(「작업 내보내기 · 불러오기」)의 호환은 앱 버전이 아니라 `studio_server.WORK_FORMAT`으로 본다. 예전 스튜디오나 앱이 새 파일을 잘못 읽거나 내용을 잃게 바꿀 때만
  (기존 항목의 이름 · 뜻 · 단위 · 위치) 1 올리고, 예전 번호의 파일도 읽히게 한다. 더하기만 했으면 올리지 않는다. 구조가 바뀌면 `tests/test_work_import.py`의
  `test_the_form_of_a_work_zip_changes_only_on_purpose`가 실패한다: 올릴지 정해 사용자에게 알린 뒤에만 `WORK_SHAPE_ACCEPT=1`로 기준을 다시 쓴다. 이름은 그대로이고 뜻이나 단위만 바뀐 것은 시험이 모르니 직접 챙긴다.
- 커밋은 아이템 하나 또는 감정 하나(같은 원인이면 묶음)에 하나. 제목은 바뀐 움직임을 영어 문장으로
  쓴다(`Accessories: the octopus hat's nose sniffs`, `Sulky: stare at the middle of the screen, ...`).

## 작업 방식 (사용자가 정한 것)

어느 맥에서 하든 지킨다. 사용자가 작업 방식을 새로 정하거나 바꾸면 개인 메모리가 아니라 여기를 고친다.

- **main 병합은 그때마다 허가를 받는다.** 「커밋, 푸시해」는 작업 브랜치까지로 본다. PR 병합, main에 직접 병합하거나 푸시하는 것은 따로 묻는다.
- **점검은 바꾼 범위와 대표만 한다.** 대표는 모양 타입마다 고른다(`check_all.py --types`, `tools/pose_rig_lab/item_types.py`). 같은 모양이어도 무늬가 있거나 길이가 다르면 다른 타입이고, 문제가 자주 난 아이템을 더한다.
- **공통 규칙은 승인받은 뒤 바꾼다.** 변환기 · 그리는 규칙 · 의상 영역 · 관절 규칙처럼 여러 옷에 걸리는 것이다. 먼저 바뀌는 옷과 자세의 수, 점검 결과의 전후(나빠진 옷 포함), 예전에 일부러 정한 규칙을 되돌리는지, 되돌리는 방법을 알리고 묻는다.
  사본으로 비교하는 것은 묻기 전에 해도 된다. 아이템 하나의 데이터만 고치는 것은 해당하지 않는다.
- **완료 보고에는 확인할 곳을 적는다**: 여는 명령, 메뉴와 탭, 볼 아이템과 자세.
- **5분을 넘는 시험과 점검은 10분마다 한 줄로** 진행률과 실패 수를 알린다.
- **결함은 실제 기기에서 보이는 것부터 고친다.** 확대해야 보이는 것은 낮은 순위로 기록한다. 점검이 말한 것은 실제 화면에서 먼저 확인하고, 화면의 결함과 점검 도구의 오류를 나눠 한 번에 묶어 보고한다.

## 액세서리 모션

액세서리 보조 모션(`pipeline/accessories.py`, 설정 `accessory_parts.json`: 버전 폴더와 git 두 곳, 아래 탭 문단)을 추가하거나 고치기 전에
`docs/accessory-motion-guide.md`를 읽는다. 자주 틀린 규칙:

- 느리고 잔잔하게 만든다. "느리게"는 주기를 늘리지 않고 30프레임 안에서 움직이는 구간을 길게 해서 만든다.
- 계속 반복하지 말고, 했다가 쉰다. 큰 동작은 모션 한 번에 한 번만 하고 60프레임 안에 끝낸다.
- 회전은 아주 살짝만 준다. 빙빙 도는 모션은 실제로 도는 물건에만 쓴다.
- 손에 든 아이템은 앞·뒤 레이어(`<id>`, `<id>_back`)를 한 뼈에 붙인다. 그러지 않으면 갈라져 보인다.
- 반복 주기는 30프레임의 약수, 0프레임은 가만히 있는 자세.
- 움직이면 '모션' 배지가 있어야 한다. 배지 없이 움직이면(설정 없이 꼬리 뼈를 따라 휨) 설정을 넣거나 움직이지 않게 고친다.
- 단단한 물건(아이스크림·부채·칼·막대)은 휘거나 출렁이지 않는다. 몸 뒤 백아이템은 `tailsway`가 있을 때만 꼬리로 휜다.

종류를 새로 만들거나 바꾸거나 지우면 가이드의 종류 표와 사례도 함께 고친다.

스튜디오 아이템 탭에서 고른 헤어 · 악세사리 · 바디템의 「모션 수정」 · 「모션 추가」(`catalog/studio/items.js`, `/api/item-motion/*`)은 아이템 하나의 보조 모션을 아바타와 상관없이
만들고, 지금 쓰는 카탈로그 버전 폴더의 `accessory_parts.json`(헤어는 `hair_motion.json`)을 읽고 쓴다(`catalogs/<버전>/`). git의 `catalog/accessory_parts.json` ·
`catalog/hair_motion.json`은 시험의 설정, 맥에서 처음 카탈로그를 불러올 때 복사하는 시작 설정이다(`accessory_parts.json`은 엔진 기준 파일
`engine/scripts/fixtures.sh`의 설정이기도 하다).
git 파일을 고치면 시험과 앞으로의 첫 불러오기가 바뀌고, 스튜디오가 지금 쓰는 버전은 바뀌지 않는다. 스튜디오가 쓰는 설정을 바꾸려면 버전 폴더의 파일을
고치거나 스튜디오에서 저장한다. 고치기 전에 `docs/item-motion.md`를 읽는다.

- 헤어(`pipeline/hair_motion.py`, `hair_plan.py`, 가이드 6절)는 늘어진 헤어(앞머리는 귀 아래까지 오는 것만)가 기본으로 끝만 휘어 고개를 따라 출렁인다(정수리 · 이마 위는 고정, 0 · 마지막 프레임은
  쉬는 모양). 설정은 `hair_motion.load()`로만 읽는다. `with_hair`는 리그 · 모션의 사본에만 더하고 `item_rig`에 넣지 않는다(엔진 묶음이 바뀌지 않게). 엔진은 묶음의 `hair/<아이템>.json`(`engine_bundle.hair_pack`)으로 같은 계산을 해서 휜다.
  움직임 계산을 바꾸면 `hair_motion.VERSION`을 올린다.
- 아이템 전용 움직임(`u_<아이템>_<번호>`, `accessories.MOVES`)은 숫자 데이터다. 새 움직임 종류를 코드로 만들지 않고 `MOVES`에 더한다.
- 프리뷰는 `accessories.overridden`으로 저장 전 설정을 쓴다. `load()`를 거치지 않고 설정 파일을 직접 읽는 곳을 만들지 않는다.
- 아이템 탭의 목록(`avatar.js`의 `renderGrid`, 「움직임 있음 / 없음 / 신규 / 할 일」로 거름) → 목록 아래 바의 「모션 수정」 · 「모션 추가」 → 아이템 편집 화면(`itemedit.js`, 아바타 모션 편집 화면과 같은 3단:
  아이템만 / 입혀 보기 프리뷰, 이력, 내보내기, 모션이 있으면 빨간 「삭제」: 묻고 나서 설정을 비워 저장)이다. 편집 화면에서 나갈 때 바꾼 카드가 있으면 묻는다(탭 단추도).
- 화면은 요청 → 연출안 카드다(아바타 모션과 같은 방식: 부분마다 문장 · 선택지 · 코멘트 · ✕ · 「다시 다듬기」). AI는 연출안을 받을 때 한 번만
  부르고, 카드를 설정으로 바꾸는 것은 서버(`item_plan.brief_of_plan` → `item_brief.rules_of`)가 한다. 요소 id를 화면에 보이지 않는다(부분은 프리뷰 박스로 고른다).
- 같은 요소의 같은 쪽을 두 종류가 고르면 서버가 거절한다(`item_brief.clash`). 뒤의 종류가 움직이지 않기 때문이다.

## 의상 팔·다리 영역

의상이 팔·다리 모션에서 끌려가거나 조각이 남는 문제(`pipeline/regions.py`, `pipeline/splitting.py`)를 고치기 전에
`docs/outfit-regions.md`를 읽는다. 특히 **실패 사례** 표와 **반복하지 않기 위한 작업 순서**. 자주 틀린 규칙:

- 숫자만 보고 끝내지 않는다. 옷 화면의 「움직여 보기 · 고치기」에서 확대해서 본다.
- 규칙 하나를 고치면 전에 고친 아이템(top005·top011·top013·top021·top025·top029·top034·setup011·setup018·setup019·setup033)을 모두 다시 본다.
- 그려진 선은 길이 방향으로 자르지 않는다. 경계를 넘는 가는 조각은 제자리(몸통·소매)로 돌려보낸다.
- 새로 고친 사례는 가이드의 실패 사례 표와 `tests/test_regions.py`의 `REGRESSIONS`에 더한다.

## 관절 규칙

팔·다리를 어디서 얼마나 굽히는지는 `pipeline/joint_rules.py` 한 곳에 있다. 각도를 직접 돌려 보며 정한 방식(가중치로 휨)이고, 엔진·모션·연기 계산이
이 값을 읽는다. 파츠 v2 옷의 관절 범위는 따로다(리깅 테스트 「관절 허용 범위」, `tools/pose_rig_lab/joint_rules_v2.json`, 기본 자세에서 돌린 양). 각도를 다른 파일에 따로 적지 않는다.

- 코드 모션과 연기에서 어깨는 고정이다. 숨쉬기 정도(2.5°)만 흔들리고, 자세는 팔꿈치·엉덩이·무릎으로 만든다.
  파츠 v2의 포즈와 모션은 위팔도 돈다(`docs/parts-v2.md` 「관절 허용 범위」).
- 팔꿈치는 양쪽 모두 바깥으로 들거나 몸 앞으로 접는다. 접으면 그 팔의 앞 사본을 켠다(오른팔 +, 왼팔 − 방향).
- 다리는 옆으로 벌리기·모으기와 무릎 굽히기만 된다. 치마·코트·로브 밑에서는 다리가 옷 옆으로 나오지 않는 각도까지만(`leg_limits`).
- 앞뒤 순서는 몸 < 다리(왼 < 오른) < 왼팔 < 오른팔. 쉬는 자세의 그림은 바꾸지 않고, 모션에서 필요할 때만 올린다.
- 모든 모션·액팅·리깅 포즈는 `joint_rules.conform`을 거친다(`motions.ALL`, `acting._motion`, `rig_pose.pose_motion`).
  범위를 넘는 키는 범위 끝으로 잘린다. 새 모션은 처음부터 범위 안의 각도로 만든다. 범위를 넘는 값을 넣고 자동으로 잘리게 두지 않는다.
- 저장되는 모션의 다리 각도는 모든 치마·코트에서 다리가 옷 밖으로 나오지 않아야 한다(아이템마다 따로 구워져 조합별로
  줄일 수 없다).
- 팔꿈치·엉덩이·무릎의 범위는 `catalog/joint_rules.json`에 있다(화면은 없다. 파일을 고치고 서버를 다시 켠다). 고치면
  엔진 기준 파일을 다시 만들고(`engine/scripts/fixtures.sh` → `cargo test`), 엔진과 파이프라인 그림이 같은지
  (`tests/test_viewer.py`의 `test_the_rig_engine_draws_what_the_pipeline_draws`) 확인한다.

## 몸 앞으로 오는 팔 (턱 괴기)

팔은 몸 뒤층에 그려져서, 팔을 몸 앞으로 모으는 모션은 그 팔의 앞 사본(`auto_rig.arm_front_copies`, 양쪽 팔 모두 있고 왼팔 사본이
오른팔 사본 아래)을 켠다. 사본·윤곽선·팔 모션을 고치기 전에 `docs/emotion-motion-guide.md` 3.5.1절을 읽는다. 자주 틀린 규칙:

- 쉬는 자세에서 사본을 켜기 전후의 그림이 같아야 한다. 다르면 손이 올라가기 시작할 때 깜빡인다(스웨터 몸판·줄무늬·민소매 가장자리).
- 사본에 원래 팔에 붙은 것을 모두 담는다. 장갑·든 것(아래팔 아래 뼈의 파트)을 빠뜨리면 사라진다.
- 사본 한 층 안에서는 아래팔을 위팔보다 나중에 그린다. 아니면 접힌 아래팔 위로 위팔 솔기 선이 보여 팔이 뒤로 접힌 것 같다.
- 윤곽선은 옷의 선과 같게(검정 15%) 사본 뒤에 그리고, 팔이 움직이는 중에만 켠다. 사본에 없는 선을 쉬는 팔에 켜지 않는다.
- 사본의 앞뒤: 아래팔 사본은 모든 위팔 사본 위, 쉬는 자세용 조각(가장자리·덮개)은 그 위, 모두 모자·안경·표정 아래.
- **손에 든 아이템**(오른손 또는 두 손: 바벨·방망이·쥐 인형·꿀단지)은 손 동작 모션 동안 사라졌다가 쉬는 자세로 돌아오면
  나타난다(4프레임에 걸쳐). 자동이다(`auto_rig.held_items`, `motions.with_held`): 새 아이템·새 모션도 따른다. 장갑처럼
  손을 덮어 끼는 것은 제외. 왼손에만 든 것(요술봉·풍선)은 왼팔이 움직이는 동안만 사라진다(`held_L`). 양팔로 안아 몸을 덮는
  것(상자 item016)은 의상으로 잘못 분류되므로 `catalog/fixes.json`의 `heldWhole`에 적는다: 자르지 않고, 팔이나 다리가 움직이는
  동안 사라진다(`held_all`). 손 동작을 새로 만들면
  든 아이템(item013·item021·Item031, 왼손 item023)으로 확인한다.
  쉬는 자세의 앞뒤와 달라지면 켜는 순간 튄다.

## 파츠 v2 조각 고치기

옷 화면(아이템 탭에서 옷 고르기 → 「포즈별로 보기」 → 「움직여 보기 · 고치기」)의 「조각 수정」 카드에서 v2 옷의 조각을 점 편집하거나 디자이너 SVG로 바꾼다(`tools/pose_rig_lab/parts_edit.js`,
저장은 `tools/pose_rig_lab/part_overrides.json`, `PUT /api/rig-test/parts`). 고치기 전에 `docs/parts-v2.md`의 「조각 고치기」를 읽는다.
`page.html`이나 `parts_edit.js`를 고치면 `tools/pose_rig_lab/build.py --page-only`로 페이지를 다시 만든다.
v2로 변환한 옷과 모션은 git의 데이터다(`tools/pose_rig_lab/made/`). `build.py --convert <옷>` · `--motions`로 시킬 때만 다시 변환하고, `git diff`에 나온 옷을 확인한다. 손으로 고치지 않는다.
페이지의 그림에 새 태그나 필터를 쓰면 「Lottie 내보내기」(`pipeline/parts_v2_lottie.py`)도 읽게 한다. 모르는 것은 거절한다(`docs/parts-v2.md` 「Lottie 내보내기」).
「출시」의 「Lottie 파일」 내보내기(`tools/pose_rig_lab/item_lottie.py`)를 고치기 전에 `docs/item-lottie-v2.md`를 읽는다. 페이지가 그리는 순서를 바꾸면 이 도구의 `--check`로 겹친 그림이 같은지 본다.
**옷이 휘는 규칙과 효과의 규칙은 Rust로 고친다**(`engine/core/src/v2`: 옷은 `draw.rs` · `bend.rs` · `item.rs`, 효과는 `effects.rs`). 스튜디오 페이지도 이 코드로 그린다. 보며 고치는 동안에는 `tools/pose_rig_lab/build.py --quick`(약 2초, wasm-pack 필요) 뒤 화면을 새로 고친다.
커밋하기 전에 `build.py --page-only`(Rust가 바뀌었으면 약 20초)로 다시 만들고, 만든 파일 `tools/pose_rig_lab/engine_wasm.js`와 `catalog/rig_test/index.html`을 함께 커밋한다. 얼굴 · 헤어를 고쳤으면 `engine/scripts/fixtures.sh` → `cd engine && cargo test`로 본다.
앱이나 Lottie가 아직 그리지 못하는 새 효과를 쓴 모션은 출시되지 않게 `motion_effects.ahead`와 `effects.rs`의 `Effect::ahead`(페이지가 이것을 쓴다)에 더한다(`docs/parts-v2.md` 「엔진이 직접 그리기」). 조각이나 모션만 고쳤으면 `tools/pose_rig_lab/v2_kit.js`로 다시 내보낸다.
바꾸거나 고친 조각은 「Claude 검사」(`pipeline/part_check.py`, AI 작업 큐 `partcheck`)가 리포트 카드와 수정 제안을 준다. AI의 수정 제안은 숫자 데이터(옮기기·크기·색·되돌리기·
M/L/C/Z 경로)로만 받고 `part_check.clean_report`를 거친다. 화면은 AI의 글을 `esc`로만 넣는다.

디자이너가 올린 SVG와 카탈로그의 아이템에서 시작한 것(「시안」, 아이템 탭의 「+ SVG 올리기」 · 「이걸로 새로 만들기」: `pipeline/outfit_drafts.py`, `item_effect.py`, `tools/pose_rig_lab/draft.py`, `catalog/studio/drafts.js`)을 고치기 전에
`docs/parts-v2.md`의 「시안」을 읽는다. 올린 SVG는 밖에서 온 입력이다: `clean_svg`가 허용한 태그와 속성만 받고, 고쳐서 받지 않고 거절한다.
헤어 · 모자 · 장식 · 얼굴 · 수염 · 등 · 손 · 상의 · 하의 · 셋업 · 신발 · 양말의 「말로 만들기」(`pipeline/words_make.py`)는 AI가 도형을 더하고 자르는 숫자(레시피)만 답하고 코드가 그린다. 그림 규칙은 그 파일의 종류별 지시문(`ASKED`)에 있다. 옷의 몸판 · 소매 · 바지 · 신발 · 양말은 몸에 맞춘 도형(`pipeline/words_clothes.py`)으로만 그린다: 모양을 바꾸면 겨드랑이 · 어깨 · 무릎을 포즈에서 확대해 본다.
베이스가 있는 시안은 베이스의 번호로 계산한다(`outfit_drafts.stand_in`). 아이템 번호로 정하는 예외를 새로 만들어도 시안용을 따로 두지 않는다.

## 모아보기

리깅 테스트 페이지의 모아보기(`catalog/rig_test/index.html?view=grid`, `tools/pose_rig_lab/page.html`)다. v2로 바꾼 옷(상의는 샘플 바지, 하의는 샘플 셔츠와, 일체형은 한 벌 통째로)을
리깅 테스트의 포즈로 한 줄에 옷 하나씩, 고른 포즈를 그 줄 폭에 맞춰(포즈 하나 최대 240px) 그린다. 서버 없이도 열린다.

- 팔·다리를 관절에서 둥근 끝 조각으로 잘라 돌리는 방식은 해 봤다가 뺐다. 다시 시도하지 않는다. 이유는
  `docs/outfit-regions.md`의 "해 봤다가 뺀 방법"에 있다.
- 이 페이지를 고치면 고치기 전후로 같은 옷·같은 자세의 그림이 같은지 비교한다(그리기 코드를 정리하다 결과가 달라진 적이 있다).
- 굽힘의 결함은 바깥쪽에만 보인다. 자세는 양방향으로 본다.

## 감정·상태 모션

감정·상태 모션(`pipeline/motions.py`, `pipeline/generated.py`)을 추가하거나 고치기 전에
`docs/emotion-motion-guide.md`를 읽는다. 자주 틀린 규칙:

- 어떤 아바타 조합에도 맞는 공통 모션으로 만든다.
- 0프레임과 마지막 프레임은 쉬는 얼굴. 들어감(`on`) → 유지 → 돌아옴(`off`), `face_span`을 적는다.
- 효과는 필요한 영역에만(무서움 그림자는 눈까지), 한 줄로 쭉 가지 말고 끊어서 자연스럽게.
- 그래픽(땀방울·하트·기호)은 플랫하게: 테두리 없는 단색 면이나 단순한 선. 테두리·하이라이트·흰 테두리를 넣지 않는다. 그라데이션은 FX 레이어에서만 쓴다.
- 팔은 위팔을 거의 두고 팔꿈치에서 접는다.
- 입 모양은 얼굴 그림의 기본 입을 따른다. 그림에 없는 이를 만들지 않는다(인상 3은 이 없이 벌어진다).
- 동물 탈 귀는 감정 모션의 `motions.ears`로 감정을 거든다. 15° 이하로 하고, 쫑긋은 몸이 들썩이는 순간에 맞춘다.
  새 감정을 만들면 귀도 정한다(액세서리 가이드 "감정별 귀").

감정을 새로 만들거나 크게 바꾸면 가이드의 모션 표도 함께 고친다.

## 모션 만들기

모션 탭의 「+ 새 모션 만들기」와 「편집」으로 디자이너가 말로 부탁해 모션을 만든다(`pipeline/motion_v2.py`, 화면은 `tools/pose_rig_lab/page.html`, AI 호출은 `pipeline/ai_client.py` · `local_settings.py`).
고치기 전에 `docs/parts-v2.md`의 「말로 모션 만들기」와 `docs/ai-connection.md`를 읽는다. 자주 틀린 규칙:

- 디자이너가 만든 모션은 `user_motions/v2/`(git에서 빠짐, 각자 맥에만)에 있다. 시험이나 도구가 이 폴더를 보게 만들지 않는다(`AVATAR_USER_MOTIONS_DIR`을 빈 폴더로).
  「출시에 넣기」를 눌러 출시 점검(`pipeline/release_gate.py`)을 지난 것만 엔진 패키지의 `v2/kit.json`에 들어간다. 지우면 `user_motions/v2/.trash/`로 옮길 뿐이다.
- AI는 모션 데이터(채널의 키 · 얼굴 이름)만 만든다. 코드를 실행하지 않고, 받은 것은 `motion_v2.clean_motion`을 거친다. AI의 답은 이미 돈이 들었다: 맞출 수 있는 것은 맞추고 「맞춘 것」에 적으며, 거절은 모르는 이름과 형식이 틀린 값에만 한다.
- AI가 쓴 글은 화면에 `esc`로만 넣는다.
- 밖에서 온 Lottie(참고 첨부)는 `drawScenesInFrame` + `lottieForScenes`로만 그린다(`catalog/studio/lottie_scenes.js`: 샌드박스 프레임, 네트워크 없음, 표현식 끔). 페이지의 lottie-web에 그대로 주지 않는다.
- AI를 부르는 작업(`CREATE_ACTIONS`)은 전용 작업 큐에서 한 번에 하나만 돈다(돌고 있으면 409). 일반 작업 큐에 올리지 않는다: `claude -p`가 몇 분 걸리는 동안 생성 · 점검 · 미리보기가 기다린다.
- AI를 부르거나 파일을 지우는 엔드포인트는 다른 사이트의 요청을 받지 않는다(이 서버가 아닌 `Origin`은 403, JSON이 아닌 POST는 415).
  `claude -p`는 사용자의 MCP · 훅 · CLAUDE.md · 스킬 · 설정 파일을 올리지 않는 옵션(`ai_client.CLAUDE_ISOLATION`)으로 부른다. Claude Code가 바뀌면 `claude --help`로 다시 본다.
- API 키는 `.env.local`의 `ANTHROPIC_API_KEY`에만 둔다. 응답 · 로그 · 오류 문구 · 타이밍 기록 · 사용 기록 · 커밋에 넣지 않는다. 설정 값에 줄바꿈이나 줄 구분 문자가 있으면 거절한다.
- 코드 모션(`motions.ALL`)을 고치거나 더하거나 감정 모션 가이드의 모션 표를 고치면 `.venv/bin/python tools/motion_layers.py`로 `catalog/motion_layers.json`(AI가 얼굴을 고를 때 읽는 이름표 · 길이 · 설명)을 다시 쓴다
  (안 하면 `tests/test_motion_layers.py`가 실패).

## 얼굴 연기(액팅)

얼굴 채널·표정·연기자(`pipeline/face_channels.py`, `pipeline/expressions.py`, `pipeline/acting.py`)와 스튜디오
서버의 연기 엔드포인트(`/api/acting*` · `/api/chat*`, 화면은 v1과 함께 지웠다)를 고치기 전에 `docs/face-acting.md`를 읽는다. 자주 틀린 규칙:

- 액팅의 감정 표정은 감정 모션의 얼굴에서 가져온다(`expressions.py`). 새로 그리지 않고, 모션에 없는 것만 채널로 보탠다.
  모션 표정을 고치면 액팅도 바뀌니 `tools/face_sheet.py --expressions`로 함께 본다.
- 표정은 말보다 먼저 들어온다. 시선은 기본이 듣는 사람이고, 피했다가 말 차례를 넘길 때 돌아온다.
- 오래 유지하는 강한 표정(`^ ^` 눈 등)은 짧게 쓰고, 유지 구간은 약하게(가는 눈) 둔다.
- 층(감정·시선·입…)마다 곡선을 따로 두고 더한다. 한 층의 키가 다른 층의 곡선을 끊지 않게 한다.
- 채널·감정·규칙을 바꾸면 가이드의 표도 고치고, `tools/face_sheet.py --expressions`로 인상 1~4를 본다.

## 실시간 엔진 (`engine/`)

Rust 엔진은 파이썬의 얼굴 규칙과 연기 재생, 대사에서 연기 계획을 만드는 규칙(`acting.perform`의 채팅 경로), 연기 모델에 보낼
요청과 답 읽기(`chat_classify.py`의 v4 경로)를 옮긴 것이다. 파이썬을 고치면 엔진과 어긋날 수 있다. 맞추는 때는 고칠 때마다가 아니라 사용자가 괜찮다고 한 뒤, 커밋하기 전 한 번이다. 엔진을 고치기 전에
`engine/README.md`를 읽는다. 자주 틀릴 규칙:

- `pipeline/face_channels.py`, `acting.py`, `chat_classify.py`, `expressions.py`, 몸짓·기호·효과 모션과 정해진 모션 클립(`motions.py`, 묶음의 `motions/`),
  `joint_rules.py`(범위는 `catalog/joint_rules.json`), 얼굴 아이템 흐림(`fragments.py`의 `EYE_COVER_FADE`·`FACE_ITEM_FADE`, `catalog/fixes.json`의 `coversEyes`), 아이템 보조 모션(`accessories.py`, git의 `catalog/accessory_parts.json`: 기준 파일은 이 파일로 만든다), 헤어 휨(`hair_motion.py`, git의 `catalog/hair_motion.json`), `catalog/recipes.json`, `catalog/chat_samples.json`을 고치면
  `engine/scripts/fixtures.sh` → `cd engine && cargo test`를 돌린다. `pytest`만으로는 엔진과 어긋난 것이 드러나지 않는다.
  기준 파일을 다시 만들지 않고 `cargo test`만 돌리면 「기준이 소스보다 낡았다」는 시험이 바뀐 파일을 알려 주며 실패한다.
- 값만 바꾼 것(표정 세기, 클립, 상수, 단어 목록, 레시피)은 다시 내보내면 끝난다. 로직을 바꾼 것은 시험이 알려 주는
  곳(샘플·프레임·부품·함수)을 Rust에서 같이 고친다. 허용 오차를 넓히거나 경우를 빼서 통과시키지 않는다.
- 연기자가 읽는 상수를 `acting.py`에 새로 만들면 `tests/test_engine_bundle.py`가 내보내기에서 빠진 것을 알려 준다.
  Rust의 `engine/core/src/rules.rs`에도 같은 이름으로 더한다. `catalog/recipes.json`에 새 키를 더하면 Rust 타입을 고치기
  전에는 엔진이 묶음을 읽지 못한다.
- `acting.py`의 정규식은 Rust에 같은 판정을 하는 함수로 옮겨져 있다. 정규식을 고치면 `cargo test`가 그 함수를 알려 주므로
  함수도 같이 고친다.
- 메시지를 이어 붙이는 규칙(`engine/core/src/chat.rs`, `actor/live.rs`)은 파이썬에 없고 엔진에만 있다. 고치면
  `engine/README.md`의 규칙 표도 고친다.
- 연기 중단(`chat.interrupt`)의 섞기는 엔진(`engine/core/src/controls.rs`의 `mix`)과 스튜디오
  (`pipeline/chat_interrupt.py`의 `mix`)에 따로 있다. 한쪽의 섞는 규칙을 고치면 다른 쪽도 고친다. 섞는 시간은
  `acting.INTERRUPT_BLEND` 한 곳이다.
- 아이폰의 모델 실행(`engine/apple/ActingModel`)은 스튜디오의 llama-server와 같은 답을 내도록 그 서버와 같은 llama.cpp
  커밋에 고정돼 있다. 연기 모델 파일이나 스튜디오의 llama-server 버전이 바뀌면 `tools/record_judge.py`로 답을 다시 기록하고
  `engine/scripts/build-llama-apple.sh`의 커밋을 서버 버전에 맞춘 뒤 `cd engine/apple/ActingModel && swift test`를 돌린다.
- 유해 표현으로 걸러진 메시지는 엔진이 스튜디오보다 엄격하게 가린다(답이 깨졌어도 분류 줄이 있으면 가림, 답이 토큰 한도에
  잘리면 연기하지 않음). 이 차이는 일부러 둔 것이다. 판정 쪽을 고칠 때 느슨한 쪽으로 맞추지 않는다.
- 앱 개발 쪽에 넘길 iOS·Android 패키지는 스튜디오 「출시」 메뉴의 「엔진 빌드」로 만든다(`tools/engine_package.py` → `build/engine_package/`). 엔진 빌드는 `./studio.sh --engine-build`나 `.env.local`의 `AVATAR_ENGINE_BUILD=1`로 켰을 때만 보인다(앱에는 없다).
  빌드 스크립트가 만드는 파일의 위치나 이름을 바꾸면 `engine_package.py`의 모으는 곳과 `tests/test_engine_package.py`도 고친다.
- 앱 개발 쪽이 읽는 문서는 `docs/engine-app-guide.md`다(상황별로 무엇을 부르는지, 패키지를 새로 받았을 때 할 일). 앱이 부르는 함수,
  앱이 지켜야 할 것, 묶음의 내용(아이템의 위치·모양)이 바뀌면 그 문서의 해당 절과 「바뀐 것과 앱이 할 일」 표에 한 줄을 더하고, 문서
  머리의 「반영한 마지막 커밋」 해시와 날짜를 바꾼다. 스튜디오에만 있고 엔진에 없는 것은 「아직 엔진에 없는 것」 표에 둔다.
- 그리기는 「모양 계산」(`engine/core/src/draw.rs`의 `frame`)과 래스터(CPU `raster`, GPU `gpu.rs`)로 나뉜다. iOS는 Metal이 되면 GPU,
  아니면 CPU로 그린다(Android는 Vulkan 1.1 이상만 GPU로 할 계획, 지금은 CPU). 그리기를 고치면 `cargo test --features gpu`로 GPU 그림도
  기준·CPU와 비교하고, CPU 그리기는 예비로 늘 남긴다(`MobileError.Gpu`가 나면 앱이 `renderInto`로 넘어간다).
- 엔진에서 보기에 괜찮은 작은 차이는 파이썬을 고치지 않고 `engine/README.md`의 「알려진 한계」에 적는다(든 아이템: 엔진은
  평소에 보이고 손 몸짓 동안만 숨긴다).
