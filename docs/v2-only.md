# 파츠 v2만 쓰기: v1을 떼어 내는 순서

목표(2026-12-29 사용자 결정): v2가 쓰는 v1 코드를 v2로 통합하고, v1 없이 v2만 쓴다. 두 버전을 나란히 관리하려는 것이 아니다.
v1 코드는 아래 순서가 끝날 때까지 오류만 고친다. 지우기 전에 사용자에게 확인받는다.

## 1. 남는 코드와 없어지는 코드

이름이 v1에서 왔어도 v2가 실행하는 코드는 남는다. v1과 함께 없어지는 파일의 목록은 `tests/test_v1_border.py`의 `V1`이다(24개, 9,655줄).

| 구분 | 무엇 |
|---|---|
| 남음: v2 자신 | `tools/pose_rig_lab/`, `parts_v2_*`, `motion_v2`, `outfit_drafts`, `memos`, `part_check`, `ref_link`, `engine/core/src/v2` |
| 남음: v2도 쓰는 것 | 카탈로그(`catalog_*`), 얼굴 · 헤어 · 액세서리를 리깅하는 `auto_rig` · `regions` · `splitting` · `weights` · `generated`, 감정 모션 `motions`(v2 얼굴과 v2 모션의 원본), `joint_rules`, `accessories`, `hair_motion`, 그리기(`export_*`, `bake`, `morph`), 연기(`acting`, `chat_*`, `rig_pose`), 엔진 묶음(`engine_bundle`, `rig_package`) |
| 없어짐 | v1 모션 만들기(`motion_ai` · `motion_edit` · `motion_plan` · `motion_brief` · `motion_graphics` · `motion_parts` · `motion_style` · `motion_data` · `user_motions`), v1 몸의 모션 타입(`motion_types`), Lottie 릴리즈(`lottie_release`), v1 의상 점검 도구, 모아보기 v1(`tools/joint_split/`), 화면 `rig_engine.js` · `motion.js` · `rig.js` · `create.js` · `plan.js` · `brief.js` · `package.js` |
| 함께 쓰는 곳(v1 부분만 지움) | `tools/studio_server.py`, `tools/check_all.py`, `tools/engine_package.py` |

남는 코드가 없어질 코드에서 아직 가져다 쓰는 이름은 같은 시험의 `TIES`에 있다(12곳). 새로 더 쓰면 시험이 실패하고, 끊었으면 목록에서 지우라고 실패한다. 목록은 줄이기만 한다.

## 2. 아직 v1으로 도는 기능

| 기능 | 지금 | v2로 옮기는 방법 |
|---|---|---|
| 연기(대본 · 대화) | 서버가 v1 조각으로 Lottie를 만든다(`studio_server.perform` · `chat` → `catalog_rig.live_compose`) | **일단 옮기지 않는다**(2026-12-29 사용자 결정): v2 스튜디오에는 연기 메뉴가 없다. 연기 계산(`acting` · `chat_*`)은 엔진이 쓰므로 남긴다. 나중에 옮긴다면: 연기 계산은 그대로 쓴다. 웹용 엔진(`engine/ffi/web`)이 이미 v2 옷을 입고 연기와 대화를 재생하므로(`V2Kit` · `WornBody.wearing` · `wear` · `play` · `Chat`), 화면을 그 엔진으로 그린다. 앱과 같은 그림이 된다 |
| 아이템 움직임의 「입혀 보기」 | v1 옷을 입혀 보인다(`item_preview`) | v2 페이지가 이미 하는 「편집 조합의 얼굴 · 헤어 · 액세서리」(`parts_v2_avatar`)로 보인다. 저장 전 설정으로 그리는 길을 더해야 한다 |
| 점검의 「표정 연기」 | v1 조합으로 본다(`checks.check_acting`) | 연기와 함께 v2에서 뺀다 |
| 엔진 패키지 | 묶음에 v1 옷과 v2 옷이 모두 들어간다. v1 옷(`items/`의 top · bottom · setup · shoes · socks · spitem)이 묶음 29 MB의 절반(14 MB)이다 | v1 옷을 뺀다. 앱이 v1 옷을 쓰지 않는지 앱 개발 쪽에 먼저 확인한다 |
| 출시의 아이템 파츠 Lottie | v1만 있다(`lottie_release`) | 옮길지 없앨지 사용자가 정한다. 앱의 모션 재생은 엔진이 한다 |
| 모션의 「릴리즈 표시」 | v1 모션에만 있다(`user_motions`). v2는 페이지에 있는 모션만 `v2/kit.json`에 들어가고, 디자이너가 말로 만든 v2 모션(`motion_v2`)은 엔진 묶음에 들어가지 않는다 | 디자이너의 v2 모션을 묶음에 넣는 길을 만든다. 표시로 고를지는 사용자가 정한다 |

v2가 없는 옷은 `spitem004` 하나다(사용자가 나중에 정하기로 했다). `shoes002`는 v2의 샘플 신발이 그 그림이다.

## 3. 순서

단계마다 따로 커밋하고, 앞뒤로 `tools/output_hashes.py`가 「바뀐 것 없음」인지 본다. 어디서 멈춰도 스튜디오는 그대로 돈다.

1. (끝) 출력 해시, v2 옷 · 모션을 git 데이터로(`tools/pose_rig_lab/made/`), 이 목록과 경계 시험.
2. **빌려 쓰는 것 옮기기.** AI에게 묻는 부분(`motion_ai`의 `_ask_api` · `_ask_claude_code` · 사용량 · 중지 · 이미지)을 새 파일로, 아이템과 헤어의 연출안(`ask_item_plan` · `ask_hair_plan`)도 v1 만들기 밖으로 꺼낸다.
   화면은 `fetchJson` · `manifest` · `refreshManifest` · `selectedItems` 등 다른 화면이 함께 쓰는 것을 `motion.js`에서, `planChoice` · `planClone` 등 아이템 화면이 쓰는 것을 `plan.js` · `create.js`에서 `avatar-core.js`로 옮긴다. 끝나면 `TIES`에서 `motion_ai`가 사라진다.
3. **아이템 움직임의 입혀 보기를 v2로**, 디자이너가 만든 v2 모션을 엔진 묶음에.
4. **엔진 패키지에서 v1 옷 빼기**, 출시의 파츠 Lottie 정리.
5. **v1 지우기.** `--parts=v2`를 기본으로 하고, 태그를 남긴 뒤 화면 → 서버의 v1 부분 → `V1`의 파일 → 문서 순으로 지운다.
