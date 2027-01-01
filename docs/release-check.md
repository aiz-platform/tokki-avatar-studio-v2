# 출시 점검

맥 앱이나 앱 개발 쪽에 넘길 파일을 내보내기 전에 하는 점검, 그때 찾은 결함과 고친 방법, 다시 생기지 않게 막는 장치를 적는다.
스튜디오 화면에서 보이는 옷 · 모션의 결함은 `docs/check-checklist.md`(점검 탭)에 있고, 여기에는 **내보낸 파일에서만 생기는 결함**과 출시 전 순서를 둔다.

## 출시 전에 하는 순서

| 순서 | 명령 | 통과 기준 |
|---|---|---|
| 1. 화면 점검 | `.venv/bin/python tools/check_all.py` (약 36분) | 새 문제 0개, 「전에 고친 문제가 다시 생김」 0개 |
| 2. 모션 전후 비교 | `.venv/bin/python tools/pose_rig_lab/motion_compare.py --expect <바꾼 모션>` | 바꾸려던 것 말고 달라진 모션 0개 |
| 3. 엔진 기준 | `engine/scripts/fixtures.sh` → `cd engine && cargo test --release` | 실패 0개 |
| 4. 내보낸 파일 | `.venv/bin/python tools/release_check/release_check.py` | 끝코드 0 |
| 5. 시험 | `.venv/bin/python -m pytest tests/` | 실패 0개 |

한 번에 하나씩 돌린다. 저마다 화면 없는 Chrome(`tools/chrome`, `./run.sh`가 설치하는 전용 Chrome)을 여러 개 띄워 느려지고, 3 · 4 · 5는 같은 임시 폴더(`build/rig_test_avatar`)를 써서 함께 돌리면 파일이 없다는 오류로 실패한다.

## 출시 점검 도구 (`tools/release_check/release_check.py`)

「출시」 탭의 모든 모션(감정 · 동작)을 실제로 내보내 재생하고 스튜디오 그림과 비교한다. 결과는 `build/release_check/<날짜_시각>/result.json`에 남는다.

| 부분 | 무엇을 하나 | 문제로 보는 것 |
|---|---|---|
| `engine` | 「엔진 데이터」를 내보내 모든 옷 × 모든 모션을 Rust 엔진으로 그린다 | 스튜디오와 다른 옷(엔진 시험의 허용 오차 그대로) |
| `lottie` | 「Lottie 파일」을 내보내 옷차림을 무작위로 겹쳐 본다. 날마다 다른 아이템을 고른다(`--seed`로 같은 것을 다시) | 3×3px이 통째로 다른 곳이 30곳을 넘는 옷차림 |
| `players` | 그 옷차림을 하나로 합쳐 lottie-ios(시뮬레이터)와 lottie-android(에뮬레이터)로 재생한다 | 읽기 오류 · 경고, 기준 그림과 150px 넘게 다른 화면 |

- **평소에는 바꾼 모션만 본다**: `release_check.py --motions squat sway`(2개에 약 15분). 모든 모션(46개)은 약 2시간 걸리므로 공통 규칙(층 번호, 묶는 규칙, 그리는 순서)을 바꿨거나 마지막 출시 직전에만 돌린다.
- 엔진만: `release_check.py engine`(모든 모션, 약 2분).
- 옷은 스튜디오 페이지도 엔진의 Rust로 그린다(2026-12-31). 그래서 `engine`은 옷 데이터를 내보내고 읽는 것과 화면에 칠하는 것이 맞는지를 본다. 휘는 규칙 자체가 틀렸으면 양쪽이 똑같이 틀리므로 여기서 나오지 않는다. 그것은 모션 전후 비교(`motion_compare.py`)와 점검 탭이 찾는다.
- `players`에는 Xcode, `xcodegen`, Android SDK와 **켜진 Android 에뮬레이터**가 있어야 한다. 없어서 돌리지 못하면 통과가 아니라 문제로 적는다.
- 아이템은 한 번에 일부만 본다. 모든 아이템을 모든 모션으로 내보내면 모션 하나에 30분쯤 걸린다.

## 결함과 고친 방법

| 날짜 | 무엇이 보였나 | 원인 | 고친 방법 | 다시 안 생기게 막는 것 |
|---|---|---|---|---|
| 2027-01-01 | 모션 전후 비교가 셋업과 스페셜의 그림이 바뀌어도 「변화 없음」이라고 함(2026-12-30에 만든 뒤로 줄곧. 상의 · 하의 · 신발 · 양말은 맞았음) | 셋업을 먼저 입히고 나머지 칸을 비웠는데, 칸을 비우면 셋업이 벗겨짐. 두 페이지 모두 기본 차림을 비교함 | 나머지 칸을 먼저 비우고 볼 옷을 마지막에 입힘(`motion_compare_run.js`의 `putOn`) | `tests/test_motion_compare.py`의 `test_a_one_piece_outfit_and_a_special_one_are_worn_to_be_compared`(셋업과 스페셜의 색을 바꾸고 찾는지 봄) |
| 2026-12-31 | 페이지의 옷을 엔진 코드로 바꾸는 중에: 민소매 `setup051` · `setup055` · `top029`의 몸통 옆선 끝이 페이지에서만 0.5쯤 짧음(앱은 맞았음, 배포 전에 고침) | 어깨 살을 점검용 표시 묶음으로 싸 두어, 옆선을 자르는 계산이 그 살을 못 봄(클립은 묶음 안의 도형을 읽지 않음) | 표시는 살을 그리는 자리에서만 붙임(`engine/core/src/v2/draw.rs`의 `skin_upper`를 쓰는 곳) | `engine/core/src/v2/mod.rs`의 `the_pages_marks_change_nothing_drawn` |
| 2026-12-31 | 페이지의 옷을 엔진 코드로 바꾸는 중에: 모션 점검의 「뒤로 숨긴 손」 · 「발목」이 결함이 있어도 찾지 못함(배포 전에 고침) | 두 점검이 JS 그림의 재료(`MARKUP`)를 색칠해 찾았는데, 엔진은 그 재료를 읽지 않음. 배경을 빼 달라는 요청도 페이지가 무시함 | 그려진 SVG의 이름표로 손과 신발을 찾아 칠함(`motion_check.js`의 `mcPainted`), 배경은 요청대로 뺌(`page.html`의 `engineSvg`) | `tests/test_motion_check.py`의 `test_a_motion_broken_on_purpose_is_found_and_a_calm_one_is_not` |
| 2026-12-31 | 엔진: 온몸을 덮는 특수 의상(`spitem001`~`004`)을 입으면 몸 앞에 그리는 바디템이 보이지 않음. 스튜디오에서는 보임 | 옷 그림에서 몸통 자리를 알려 주는 표시를 특수 의상일 때 넣지 않음 | 특수 의상 바로 뒤에 표시를 넣음(`engine/core/src/v2/draw.rs`의 `draw`) | `engine/core/src/v2/mod.rs`의 `what_is_on_the_body_has_its_place_over_an_item_worn_whole` |
| 2026-12-31 | 엔진: 몸이나 머리에 붙인 「뿌리기」 효과(`scatter`, `on`이 `body` · `head`)가 몸을 따라가지 않고 제자리에 있음. 스튜디오에서는 따라감. 지금 있는 모션에는 이런 효과가 없음 | 같은 규칙이 페이지와 Rust에 따로 있는데, Rust는 「그리기」 효과만 뼈에 붙임 | 효과의 종류와 상관없이 뼈에 붙임(`engine/core/src/v2/effects.rs`의 `Effect::at`) | `engine/fixtures/worn_reference.py`의 `snow`를 몸에 붙임. `cargo test --test worn`의 `a_worn_bodys_motions_are_the_pages`가 고치기 전 코드에서 6장면 실패함 |
| 2026-12-31 | 엔진 패키지의 묶음에 쓰지 않는 예전 파일 209개(v1 옷 188개, 휘지 않는 헤어 21개, 15.8MB)가 들어 있음 | 묶음을 만들 때 `build/engine_bundle`을 비우지 않아, 12-27에 만든 파일이 남음 | 만들기 전에 폴더를 비움(`engine_package.py`의 `bundle`) | `tests/test_engine_package.py`의 `test_what_an_earlier_bundle_left_is_not_in_the_package` |
| 2026-12-31 | 스쿼트 · 점프 스쿼트 · 런지에서 눈이 두리번거리고 땀이 나며 표정이 시무룩함 | 운동 모션에 「긴장」 얼굴을 넣음 | 차분히 듣는 얼굴(`listen`)로 바꿈(`page.html`의 `POSE_FACES`) | 모션마다 얼굴을 고른 이유를 `docs/parts-v2.md`에 적음. 얼굴이 어울리는지는 기계가 판정하지 못하므로 모션 탭에서 사람이 본다 |
| 2026-12-31 | 「흔들흔들」에서 이목구비가 어지럽게 움직임 | 몸이 흔들리는데 얼굴 방향과 깜빡임도 따로 움직임 | 얼굴을 고정함(`face.turn` · `face.blink` 없앰) | 위와 같음 |
| 2026-12-31 | Lottie: 양말이 신발 위로 올라옴 | 하의에 따라 양말의 층 번호가 다른데 그림이 같다는 이유로 한 파일로 묶음 | 층 번호까지 같을 때만 묶음(`item_lottie.py`의 `alike`) | `tests/test_item_lottie.py`의 `test_a_sock_of_another_leg_is_not_shared_though_it_looks_the_same` |
| 2026-12-31 | Lottie: 상의를 넣어 입는 치마의 허리가 리본 띠와 안은 인형을 덮음 | 허리의 층 번호(199)가 몸에 두른 아이템(101~103)보다 큼 | 허리를 100.25로 내림(`TUCK`) | `tests/test_item_lottie.py`의 `test_what_is_in_a_hand_lies_by_its_arm`, 출시 점검의 `lottie` |
| 2026-12-31 | Lottie: 스쿼트가 가장 깊은 순간에 다리와 밑단이 어긋남 | 옷의 모양이 같은지 프레임 5개로만 보아 그 순간을 놓침 | 프레임 11개로 봄(`SAMPLES`) | 출시 점검의 `lottie`가 모든 모션을 봄 |
| 2026-12-31 | 엔진 데이터: 「어지러움」의 머리가 스튜디오와 0.06px 다름(눈에 보이지 않음) | 소수 5자리로 줄이면서 이웃한 두 값이 같아져 움직임이 그 사이에서 멈춤 | 줄이면 같아지는 두 값은 줄이지 않음(`v2_kit.js`) | 출시 점검의 `engine` |
| 2026-12-31 | 「왼쪽 · 오른쪽으로 이동」에서 꼬리가 있는 스페셜 옷(spitem003)의 꼬리가 스튜디오에서는 흔들리고 엔진에서는 가만히 있음. 걸음을 되풀이하면 꼬리가 묶음이 바뀔 때 튐 | 엔진이 직접 만든 표정의 모션에는 꼬리의 시간을 넣지 않았고, 꼬리의 주기(60프레임)가 걸음의 주기(16프레임)와 다름 | 걸음 모션의 꼬리는 걸음에 맞춰서만 흔들고(`page.html`의 `still`), 나머지 모션은 엔진도 스튜디오와 같은 시간으로 흔듦(`engine/core/src/v2/rig.rs`의 `studio`) | 출시 점검의 `engine`, `engine/core/tests/worn.rs`의 `a_walk_goes_round_as_often_as_asked` |
| 2026-12-31 | Lottie: 「왼쪽으로 이동」의 처음과 끝에서 변기 옷(spitem001) 뒤로 손에 든 장갑(Item039)이 보임 | 옷과 입혀 본 프레임에 첫 프레임이 없었음. 걷는 동안에는 든 것이 사라져, 손이 있는 옷과 같은 모양으로 봄 | 첫 프레임도 봄(`item_lottie.py`의 `samples_of`) | `tests/test_item_lottie.py`의 `test_two_items_are_tried_at_the_rest_too`, 출시 점검의 `lottie` |
| 2026-12-31 | 엔진 비교에서 top026 × bottom028(런지), top033 × bottom013(무릎 춤)이 다르다고 나옴. 엔진 그림은 맞았음 | 비교 시험이 5/1000 크기의 부스러기를 한쪽에서만 세어 뒤의 도형이 한 칸씩 어긋났고, 옷에 다 가려진 살의 모양까지 비교함 | 부스러기를 양쪽 다 세고, 다르면 보이는 부분만 다시 비교함(`engine/core/src/v2/flat.rs`의 `apart_by`). 허용 오차는 그대로 | `flat.rs`의 `a_frame_is_compared_as_it_shows` |
| 2026-12-31 | 내보내는 중 진행이 「모션 24/2」로 나옴 | 안쪽 반복이 모션 번호를 덮어씀 | 변수 이름을 나눔(`item_lottie.py`) | 없음(표시만의 문제) |

## 남은 것 (고치지 않음)

| 무엇 | 크기 | 고치지 않은 이유 |
|---|---|---|
| 점검 탭 「외곽선」 900건: 옆선 · 밑단의 작은 꺾임과 턱, 1px보다 가는 틈 | 대부분 1px 안팎 | 2026-12-27 점검에도 있던 것이고 새로 생긴 것은 0건. 확대해야 보이며, 고치려면 여러 옷에 걸린 휘는 규칙을 바꿔야 해서 다른 옷이 나빠질 수 있다 |
| 「조합」 7건: 도복(setup005 · 006)과 setup036 · 037 등의 옆선, setup057 밑단, shoes022 × bottom012의 살 | 폭 0.45~0.75px | 위와 같음 |
| 「모션」 3건: 점프 스쿼트의 팔이 한 프레임에 37° 돎, 「화남」 · 「역겨움」에서 발바닥이 6° 기욺 | | 뛰는 순간의 팔과 몸을 기울이는 동작이라 의도한 움직임이다 |
| 내보낸 Lottie를 겹치면 밑단이 1~2px 밀리는 옷차림 | 30곳 이하 | 없애려면 상의 파일이 평균 2.1가지에서 3.6가지로 늘어난다 |
| 엔진은 신발도 양말도 없으면 맨발 대신 샘플 신발을 그림 | | 엔진에 맨발이 아직 없다(`docs/engine-app-guide.md`) |
| 휴대폰에서 잰 속도 | | 시뮬레이터와 에뮬레이터로만 재생했다. 실제 기기에서는 재지 않았다 |

## 다시 생기지 않게 관리하는 방법

1. **결함을 찾으면** 먼저 어디에서만 보이는지 나눈다. 스튜디오 화면에서도 보이면 점검 탭의 일이고(`catalog/check_fixed.json`에 적고 `tools/check_all.py --checklist`), 내보낸 파일에서만 보이면 위 「결함과 고친 방법」에 한 줄을 더한다.
2. **고칠 때마다** 그 결함을 다시 찾아낼 시험이나 점검을 하나 더하고, 고치기 전 코드에서 실패하는지 본다. 이름을 마지막 칸에 적는다. 기계가 판정하지 못하는 것(표정이 어울리는지)은 그렇게 적고 사람이 볼 화면을 쓴다.
3. **출시할 때마다** 위 순서를 1부터 돌린다. 하나라도 문제가 나오면 고치고 그 단계부터 다시 한다. 통과시키려고 기준(30곳, 150px, 엔진의 허용 오차)을 넓히지 않는다.
4. 출시 점검은 날마다 다른 아이템을 고르므로, 문제가 나오면 결과에 적힌 `seed`로 같은 옷차림을 다시 만든다.
