# 파츠 v2만 쓰기: v1을 떼어 내는 순서

목표(2026-12-29 사용자 결정): v2가 쓰는 v1 코드를 v2로 통합하고, v1 없이 v2만 쓴다. 두 버전을 나란히 관리하려는 것이 아니다.
v1 코드는 아래 순서가 끝날 때까지 오류만 고친다. 지우기 전에 사용자에게 확인받는다.

## 1. 남는 코드와 없어지는 코드

이름이 v1에서 왔어도 v2가 실행하는 코드는 남는다. v1과 함께 없어지는 파일의 목록은 `tests/test_v1_border.py`의 `V1`이다(23개, 9,099줄).

| 구분 | 무엇 |
|---|---|
| 남음: v2 자신 | `tools/pose_rig_lab/`, `parts_v2_*`, `motion_v2`, `outfit_drafts`, `memos`, `part_check`, `ref_link`, `engine/core/src/v2` |
| 남음: v2도 쓰는 것 | 카탈로그(`catalog_*`), 얼굴 · 헤어 · 액세서리를 리깅하는 `auto_rig` · `regions` · `splitting` · `weights` · `generated`, 감정 모션 `motions`(v2 얼굴과 v2 모션의 원본), `joint_rules`, `accessories`, `hair_motion`, 그리기(`export_*`, `bake`, `morph`), 연기 계산(`acting`, `chat_*`, `rig_pose`: 엔진이 쓴다), 엔진 묶음(`engine_bundle`, `rig_package`), AI 호출(`ai_client`), 화면의 공용 부분(`store.js` · `ask.js` · `jobs.js`) |
| 없어짐 | v1 모션 만들기(`motion_ai` · `motion_edit` · `motion_plan` · `motion_brief` · `motion_graphics` · `motion_parts` · `motion_style` · `motion_data` · `user_motions`), v1 몸의 모션 타입(`motion_types`), Lottie 릴리즈(`lottie_release`), v1 의상 점검 도구, 모아보기 v1(`tools/joint_split/`), 화면 `rig_engine.js` · `motion.js` · `rig.js` · `create.js` · `plan.js` · `brief.js`, 연기 화면 `acting.js` · `chat.js` |
| 함께 쓰는 곳(v1 부분만 지움) | `tools/studio_server.py`, `tools/check_all.py`, `tools/engine_package.py`, `package.js` · `history.js` · `checks.js` |

남는 파이썬 코드가 없어질 코드에서 아직 가져다 쓰는 이름은 같은 시험의 `TIES`에 있다(7곳). 새로 더 쓰면 시험이 실패하고, 끊었으면 목록에서 지우라고 실패한다. 목록은 줄이기만 한다.
화면은 `boot.js`의 `V1_SCRIPTS`가 목록이다. v2만 쓰는 스튜디오(`--parts=v2`)는 이 파일들을 불러오지 않으므로, 남는 화면이 v1 화면의 것을 쓰면 `tests/test_app_mode.py`가 오류로 잡는다.

## 2. 기능마다 어떻게 됐나

| 기능 | v2만 쓸 때 |
|---|---|
| 연기(대본 · 대화), 점검의 「표정 연기」 | **뺀다**(2026-12-29 사용자 결정). 연기 계산은 엔진이 쓰므로 남긴다. 나중에 넣는다면 웹용 엔진(`engine/ffi/web`)이 이미 v2 옷을 입고 연기와 대화를 재생하므로 화면을 그 엔진으로 그린다 |
| 아이템 움직임의 「입혀 보기」 | 그대로 쓴다. 얼굴 · 스킨 컬러 · 헤어와 기본 몸만 그리고 v1 옷을 쓰지 않는다 |
| 엔진 패키지 | v2만 쓰는 스튜디오에서 빌드하면 v1 옷을 뺀다(`engine_bundle.py --all --no-outfits`, 기본 속옷만 남김). `v2/`를 뺀 묶음이 26 MB에서 10 MB로 준다. 두 버전을 함께 쓰는 스튜디오의 빌드는 그대로다 |
| 디자이너가 만든 v2 모션 | 모션 탭에서 「릴리즈에 넣기」를 누른 것이 엔진 패키지의 `v2/kit.json`에 들어간다 |
| 출시의 모션 내보내기(아이템 파츠 Lottie · 데이터) | v2에도 필요하다(2026-12-29 사용자 결정). 상의 · 하의 · 신발 · 양말 · 셋업 · 스페셜과 얼굴 · 표정 · 헤어 · 모자 · 머리 장식 · 안경 · 수염 · 얼굴 장식 · 바디템 · 든 것은 「아이템별 Lottie 내보내기」로 나온다(`docs/item-lottie-v2.md`). v1의 것(`lottie_release`)은 v2만 쓰는 스튜디오에서 숨겨 두었고, 나머지를 만든 뒤 지운다 |

v2가 없는 옷은 없다. `spitem004`는 원본 Lottie를 그대로 재생하고, 엔진(`v2_kit.js`)에만 아직 없다. `shoes002`는 v2의 샘플 신발이 그 그림이다.

## 3. 순서

단계마다 따로 커밋하고, 앞뒤로 `tools/output_hashes.py`가 「바뀐 것 없음」인지 본다. 어디서 멈춰도 스튜디오는 그대로 돈다.

1. (끝) 출력 해시, v2 옷 · 모션을 git 데이터로(`tools/pose_rig_lab/made/`), 이 목록과 경계 시험.
2. (끝) 빌려 쓰는 것 옮기기: AI 호출은 `ai_client.py`, 화면의 공용 부분은 `store.js` · `ask.js`.
3. (끝) 디자이너의 v2 모션을 엔진 패키지에, v2만 쓰는 스튜디오의 패키지에서 v1 옷 빼기.
4. (끝) 아이템별 Lottie를 v2 옷과 모션으로 내보내기. v1을 두고도 끊을 수 있는 연결 끊기(`docs/v1-removal.md` 2절의 B-1 · B-2 · B-6 · B-7).
5. **v1 지우기.** 앱은 v1 옷을 쓰지 않는다(2026-12-29 사용자 확인). 지우기 직전에 사용자에게 확인받는다. `--parts=v2`를 기본으로 하고, 태그를 남긴 뒤 화면 → 서버의 v1 부분 → `V1`의 파일 → 문서 순으로 지운다.
   남은 `TIES`(모션 타입, 디자이너 v1 모션, 새 그림)는 v1 옷을 그릴 때만 쓰는 것이라 이때 함께 없앤다.
