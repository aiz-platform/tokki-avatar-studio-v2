# 파츠 v1 삭제 목록 (읽기 전용 조사, 2026-12-29)

- 기준: `worktree-parts-split`의 작업 폴더(커밋 `fc12377` + 다른 작업의 미커밋 변경). `studio_server.py`와 `check_all.py`를 지금 다른 작업이 고치고 있어 줄 번호는 밀릴 수 있다. 함수 이름으로 찾는다.
- [확인] = 코드에서 import · fetch · 실행 호출을 읽었다. [추정] = 읽은 것에서 미루어 봤다.
- 시험 · 서버 · 내보내기 · 엔진 빌드는 하나도 돌리지 않았다. 「지워도 된다」는 모두 코드를 읽은 결과다.

## 결론

1. `tests/test_v1_border.py`의 `V1` 24개(지금 9,190줄)는 지울 수 있다. **단 하나, `tools/motion_layers.py`는 지우면 안 된다.** v2가 읽는 `catalog/motion_layers.json`을 만드는 도구다.
2. 지금 바로 지우면 v2가 깨지는 곳이 일곱 가지다(2절). 가장 큰 것은 시험이다: v2 시험이 v1 시험 파일에서 서버 fixture를 가져다 쓴다.
3. `catalog/rig_engine.js`는 v1 화면 파일이지만 엔진 기준 그림을 그리는 데 쓴다. 지우지 말고 옮긴다.
4. 모션 타입(`motion_types`)은 연기 계산 · 엔진 묶음 · Rust 엔진에 퍼져 있다. 맨 마지막 단계로 따로 뗀다.
5. 아이템별 Lottie(v2)에 바디템 · 든 것이 아직 없다(`docs/v2-only.md` 2절). 이것이 끝나기 전에는 `lottie_release`를 지우지 않는다.

## 1. v1만 쓰는 것

### 1-1. 파이썬

| 파일 | 부르는 곳(시험 빼고) | 판정 |
|---|---|---|
| `pipeline/motion_ai.py` | `studio_server` | [확인] 삭제 |
| `pipeline/motion_brief.py` · `motion_plan.py` · `motion_parts.py` · `motion_style.py` · `motion_edit.py` | 서로, `studio_server`, `tools/motion_layers.py`(`motion_plan` · `motion_parts`), `tools/user_motion_fixtures.py` | [확인] 2절 B-2 뒤 삭제 |
| `pipeline/motion_data.py` | `user_motions`, `studio_server` | [확인] 삭제 |
| `pipeline/motion_graphics.py` | `catalog_rig.py:449-455`, `user_motions`, `motion_*`, `studio_server` | [확인] 2절 B-3 뒤 삭제 |
| `pipeline/user_motions.py` | `motion_v2`, `catalog_rig`, `engine_bundle`, `engine_package`, `studio_server` | [확인] 2절 B-1 · B-3 뒤 삭제 |
| `pipeline/motion_types.py` | `catalog_rig`, `acting`, `engine_bundle`, `rig_package`, `checks`, `lottie_release`, `studio_server` | [확인] 마지막 단계 |
| `pipeline/lottie_release.py` | `studio_server`만 | [확인] v2 Lottie가 다 된 뒤 삭제 |
| `pipeline/checks.py` | `check_all`, `arm_front_check`, `tools/judgment_sim/whole_proto.py` | [확인] 삭제. `whole_proto.py`는 깨진다(연기 실험 도구: 6절) |
| `pipeline/build.py` · `register.py` · `compose_svg.py` | `run.sh`만 | [확인] 삭제할지 6절에서 결정 |
| `tools/outfit_check.py` · `outfit_regions.py` · `outfit_frames.py` · `arm_front_check.py` | `check_all`(앞 둘과 마지막), `outfit_check` | [확인] 삭제. `tests/test_regions.py`의 시험 하나(375줄 근처)가 `outfit_check`를 쓴다 |
| `tools/motion_graphics_reference.py` | 없음(직접 실행) | [확인] 삭제 |
| `tools/user_motion_fixtures.py` | 없음(엔진 기준용 `tests/fixtures/user_motions/`를 만듦) | [확인] 엔진 기준에서 v1 디자이너 모션을 뺄 때 함께 삭제 |
| `tools/joint_split/`(`server.py` · `export.py` · `page.html`) | `studio_server`(`/lab/joints/`, `/api/lab/joints/package`), `app/build.sh` | [확인] 삭제 |
| `tools/render_server.js` | `pipeline/checks.py:57`, `app/page_script.js`의 `SCRIPTS`, `app/build.sh:129` | [확인] `checks.py`와 함께 삭제. **`V1` 목록에 없다** |
| `tools/render_frames.js` | `pipeline/build.py:138`, `tests/test_viewer.py:514`(`lottie_web_frames`: 남는 시험도 씀) | [확인] 남긴다. |

이름은 v1 같지만 **남는 것** [확인]
- `auto_rig` · `regions` · `splitting` · `weights` · `special_limbs.json`: 새 옷 변환(`parts_v2.py`, `parts_v2_legs.py`, `draft.py`)이 `catalog_rig.item_rig`로 쓴다.
- `motions` · `generated` · `joint_rules`: v2 얼굴과 v2 모션의 원본이다. `motions`는 `joint_rules.conform`을 거친다.
- `export_svg` · `smil_bake` · `dotlottie` · `lottie_compat` · `morph` · `bake` · `fragments`.
- `accessories` · `hair_motion` · `hair_plan` · `item_brief` · `item_plan` · `parts_v2_avatar`.
- `acting` · `chat_classify` · `rig_pose` · `rig_package` · `expressions` · `face_channels`: `engine_bundle`이 쓴다.

### 1-2. 연기 화면만 쓰는 파이썬

- `pipeline/chat_interrupt.py`, `pipeline/dialogue_writer.py`, `tools/model_loader.py`: 부르는 곳이 `studio_server`의 연기 부분뿐이다 [확인].
- 엔진의 `controls.rs`는 `chat_interrupt.mix`와 같은 계산을 따로 갖고 있다. 삭제하면 파이썬과 비교할 기준이 없어진다 [확인: CLAUDE.md, `tests/test_chat_interrupt.py`].
- `V1` 목록에 없다. 삭제 여부는 6절.

### 1-3. 화면

| 대상 | 판정 |
|---|---|
| `catalog/studio/motion.js`(711) · `create.js`(1,318) · `plan.js`(631) · `brief.js`(341) · `rig.js`(744) | [확인] 삭제. v2만 쓰는 스튜디오는 불러오지 않는다(`boot.js`의 `V1_SCRIPTS`) |
| `catalog/studio/acting.js`(432) · `chat.js`(726) | [확인] 삭제. 연기를 빼기로 했다 |
| `catalog/rig_engine.js`(335) | [확인] **삭제 말고 이동.** 2절 B-5 |
| `catalog/studio/lottie_scenes.js` | [확인] 남긴다. `tools/pose_rig_lab/page.html:5175`가 불러온다 |
| `catalog/release/`(`index.html` · `viewer.js`) | [확인] `lottie_release`가 결과 폴더에 복사하는 보기 페이지. 함께 삭제 |

`catalog/viewer.html`에서 지울 부분 [확인]
- 파츠 고르기 메뉴 987-995, 메뉴 1023-1039의 `rig` · `acting` · `chat` · `motion`(v1) 항목
- 프레임 1048 `brief-overlay`, 1050 `btn-create-boxes`, 1052 `acting-now`, 1053 `motion-info`, 1054 `btn-rig-zoom`, 1076 `motion-perf`
- `panel-motion` 1103-1162, `panel-create` 1163-1225, `panel-acting` 1226-1265, `panel-rig` 1266-1299, `panel-chat` 1300-1449
- `panel-lab` 1500-1504는 **남긴다**: v2 모아보기도 이 칸에 열린다(`main.js:197`의 `LAB_PAGES`). v1 주소만 지운다
- 점검 항목 네 줄 1515 · 1516 · 1519 · 1520(모션 움직임 · 표정 연기 · 옷 움직임 · 앞으로 접은 팔)
- 출시의 `release-motions` 1565-1587

### 1-4. 서버 엔드포인트 (부르는 화면이 v1뿐) [확인]

- 모션 만들기: `/api/motion-create`, `/preview`, `/revert`, `/face`, `/import`, `/base-marks`, `/api/motion-plan`
- 만든 모션: `/api/user-motions`(와 `/<name>/export`), `/api/motion-drafts`(와 `/delete`, `/<id>`). `history.js`도 부른다(2절 B-7)
- 출시: `/api/lottie-release`(와 `/check`), `/api/export/data`
- 모션 타입: `/api/motion-types`(GET · PUT)
- 리깅: `/api/rig`, `/api/rig/package`, `/api/rig/options`, `/api/rig/channels`, `/api/joint-rules`
- 모아보기 v1: `/lab/joints/`, `/api/lab/joints/package`
- 연기: `/api/acting`, `/api/acting/write`, `/api/chat`, `/api/chat/options`, `/api/chat/prepare`, `/api/models`, `/api/models/acting`
- v1 점검 하나씩: `/api/checks`

이름이 v1 같지만 **남기는 것** [확인]
- `/api/motion-create/export-gif` · `/api/export/lottie`: `itemedit.js:150`(아이템 움직임 내보내기)
- `/api/rig/reflect` · `/api/rig-test/build`: 리깅 테스트 페이지와 `package.js`
- `/api/motion-ai/settings` · `/api/jobs` · `/api/manifest` · `/api/check-runs`

### 1-5. 데이터

| 파일 | 판정 |
|---|---|
| `catalog/motion_graphics_reference.json` · `motion_create_examples.json` | [확인] 삭제(v1 만들기만 읽는다) |
| `catalog/motion_layers.json` | [확인] **남긴다**(2절 B-2) |
| `catalog/motion_types.json`(설정) | 모션 타입과 함께(마지막 단계) |
| `catalog/body_rigs.json` | [확인] 읽는 코드가 없다. `docs/catalog-versions.md`에만 나온다. 지금도 지울 수 있다 |
| `catalog/check_combos.json` | [확인] **남긴다.** `engine_bundle.fixture_combos`가 엔진 기준 조합으로 읽는다 |
| `catalog/acting_samples.json` · `chat_compare.json` | 연기 화면 · 점검 · 시험만 읽는다. 6절 |
| `catalog/chat_samples.json` · `recipes.json` · `direction_presets.json` | [확인] 남긴다(엔진 기준과 `acting.py`) |
| `catalog/joint_rules.json` · `fixes.json` · `special_limbs.json` | [확인] 남긴다 |
| `catalog/check_ignores.json` · `check_fixed.json` | 파일은 남고 v1 묶음의 항목만 뺄 수 있다. `item_types.py`가 `check_fixed.json`을 읽는다 |

### 1-6. 시험

v1만 보는 시험(함께 삭제) [확인: import 기준]
- `test_motion_ai` · `_brief` · `_data` · `_edit` · `_graphics` · `_parts` · `_plan` · `_style` · `_create_page` · `_create_server`(앞부분 fixture는 옮긴 뒤)
- `test_motion_types` · `test_motion_types_viewer` · `test_user_motions`
- `test_lottie_release` · `test_lottie_release_server` · `test_viewer_release` · `test_data_export_server`
- `test_checks`, `motion_graphics_samples.py`
- JS: `viewer_acting` · `viewer_area` · `viewer_chat*`(5개) · `viewer_checks` · `viewer_create_logic` · `viewer_engine_load` · `viewer_motion_actions` · `viewer_motion_perf` · `viewer_motion_type` · `viewer_release` · `viewer_release_page` · `viewer_rig`

남기고 일부만 고치는 시험
- `test_motion_layers`: 남긴다(`parts` 부분만 뺀다).
- `test_lab`: 자세 목록 시험 두 개는 삭제, `POSE_LABEL` 시험은 옮겨서 남긴다.
- `test_viewer.py`(1,516줄): v1 화면 시험과 공용 도우미가 섞여 있다. `engine_render.js`를 쓰는 엔진 비교 시험은 B-5와 같이 정한다.
- `test_check_all` · `test_app_mode` · `test_work_export` · `test_work_import` · `test_engine_bundle` · `test_engine_package` · `test_studio_server` · `test_regions` · `test_app_paths` · `test_celebrate` · `test_rig_pose`: v1 항목만.
- `test_v1_border`: 마지막에 삭제.

### 1-7. 문서 · 앱 · 엔진

- 문서 삭제 후보: `docs/motion-creator.md`, `docs/lottie-release.md`. `docs/emotion-motion-guide.md`는 `tools/motion_layers.py`가 모션 표를 읽으므로 **남긴다** [확인]. `docs/outfit-regions.md`는 남는 `regions.py`의 설명이라 남기고 점검 도구 부분만 고친다.
- 앱 [확인]: `app/build.sh`의 118-119줄 설명과 129줄의 `tools/joint_split/*`, `tools/render_server.js`. `app/page_script.js`의 `SCRIPTS` 마지막 항목과 `render_server.js` 전용 부분(`setContent` · `screenshot` 등: 다른 네 스크립트가 쓰는지는 그때 확인). `--parts` 처리(`build.sh`, `verify.sh`, `main.js`, `lib.js`, `version.json`).
- 엔진 Rust [확인]: 통째로 지울 파일은 없다. `core/src/v2/`는 `EngineError`만 가져다 쓴다. `worn.rs`가 v1에서 온 얼굴 · 헤어 · 액세서리 합성(`assemble` · `draw` · `performance`)에 v2 몸을 얹는다. 모션 타입 부분은 3절.
- 엔진 예제 [확인]: iOS `Wardrobe.swift` · `WardrobeCheck.swift`, `engine/scripts/example-bundle.sh`(`--all`로 v1 옷까지 담음).

## 2. 삭제를 막는 것: v2가 아직 v1에서 가져다 쓰는 것

2026-12-29에 B-1 · B-2 · B-6 · B-7을 풀었다. 남은 B-3 · B-4 · B-5와 표식은 v1 화면이 도는 동안 v1도 쓰는 것이라(v1 모션 목록, v1 모션의 엔진 묶음, 리깅 탭의 그리기, v1 Lottie 가져오기)
먼저 떼면 v1이 깨진다. 4절의 6단계에서 v1과 함께 푼다(B-5는 3단계, 표식은 4단계).
- B-2는 표와 조금 다르게 풀었다: v1 만들기가 `parts`를 아직 쓰므로 `motion_ai._layers`가 읽을 때 잰다. AI에 보내는 글은 전과 같다.
- B-6: `test_chat_interrupt.apart_by`는 그대로 둔다(연기 기능과 그 시험은 남는다). `conftest.py`의 `motion_types`는 7단계에서 뺀다.

| | 어디 [모두 확인] | 가장 작은 해결 |
|---|---|---|
| B-1 | `pipeline/motion_v2.py:24,30,500`이 `user_motions.LABEL_MAX`와 `USER_MOTIONS_DIR / "v2"`를 쓴다 | 두 값을 `motion_v2.py`에 직접 둔다. **폴더 `user_motions/v2/`와 `AVATAR_USER_MOTIONS_DIR`은 그대로 둔다.** 바꾸면 디자이너가 저장한 v2 모션이 사라진 것처럼 보인다 |
| B-2 | `motion_v2.py:26,82,115`와 `tools/pose_rig_lab/studio_motions.py:374`가 `catalog/motion_layers.json`을 읽는다. 만드는 도구 `tools/motion_layers.py`는 `V1` 목록에 있고 `motion_plan` · `motion_parts`를 쓴다 | v2는 `label` · `frames` · `about`만 읽는다. 도구에서 `parts`를 빼고 `V1` 목록에서 내린다. 표에 없는 모션의 `parts_line`은 이름으로 대신한다 |
| B-3 | `pipeline/catalog_rig.py`: `user_motions` 135 · 140 · 147-148 · 295, `motion_graphics` 449-455, `motion_types` 59 · 155 · 193-208 · 330 · 475 · 493-503 · 726 · 747. `all_motions()`는 `item_lottie.py:325`가, `drawn_rig`는 `parts_v2_avatar.item_layers`가 거쳐 간다 | `all_motions` · `motion_labels`는 코드 모션만 돌려준다. `drawn_rig`는 리그를 그대로 돌려준다(코드 모션은 `graphics`가 없어 결과가 같다). 모션 타입은 마지막 단계까지 둔다 |
| B-4 | `engine_bundle.py`의 `user_motions.released` · `code_tests`, `tools/engine_package.py:58`과 `info()`의 `user_motions` | v1 디자이너 모션을 넣는 부분을 지운다. `--no-outfits`를 언제나 쓰게 한다(지금은 `AVATAR_PARTS=v2`일 때만, 170줄) |
| B-5 | `engine/fixtures/render_reference.js`가 `catalog/rig_engine.js`로 기준 그림을 그리고, `engine_bundle.SOURCES_BESIDE`도 이 파일을 본다. `tests/engine_render.js`도 쓴다 | `engine/fixtures/rig_engine.js`로 옮기고 세 곳의 경로를 고친다. 내용은 바꾸지 않는다 |
| B-6 | 시험 도우미. `test_motion_create_server`의 `server` · `_raw` · `_worker`를 v2 시험 등 15개 안팎이 쓴다. `test_viewer`의 `run_server` · `lottie_web_frames` · `CHROME` · `ROOT`를 `test_item_lottie`, `test_item_lottie_merge`(새 파일), `test_motion_check`, `test_outfit_drafts` 등이 쓴다. `test_equivalence`의 `SELECTIONS`는 `test_export_avatar`가, `test_chat_interrupt.apart_by`는 `test_idle`이 쓴다. `conftest.py`는 `motion_types`를 import한다 | `tests/studio_fixtures.py` 하나로 옮기고 import만 바꾼다. **첫 단계로 한다** |
| B-7 | `history.js`의 `loadWorks`가 v2만 쓰는 스튜디오에서도 `api/motion-drafts`를 부른다. 엔드포인트를 지우면 작업 내역에서 404가 난다 | 모션 쪽 요청을 지운다 |

함께 풀 것 [확인]
- `/api/export/lottie`의 `export_marker`가 `motion_data`와 `read_draft`를 쓴다. 이 표식을 읽는 곳은 v1의 Lottie 가져오기뿐이다. 표식 쓰기를 지우면 `itemedit.js`의 내보내기는 그대로 된다. `test_export_avatar`는 함께 삭제한다.
- `itemedit.js:150`의 `motion-create/export-gif`는 이름만 v1이다. 그대로 두거나 `/api/export/gif`로 바꾼다.

## 3. 함께 쓰는 파일: 일부만 지울 곳

### `tools/studio_server.py`(6,646줄) [확인: 함수 호출 관계]

| 줄 | 무엇 |
|---|---|
| 460-474 | v1 모듈 import 11개 |
| 503 | `IMPORT_LABEL_MAX`(`user_motions.LABEL_MAX`) |
| 674-726, 752-758 | `studio_marker` · `export_avatar` · `export_marker`와 쓰는 곳 |
| 941-960, 1079-1230, 1277-1310, 1394-1515 | 작업 파일(zip)의 v1 모션 · 모션 타입 · 릴리즈 표시. v2 모션 · 메모 · 세트 · 시안 부분은 남긴다(6절 3) |
| 1630-1874 | 연기 · 모델 · `rig_pose_play` |
| 1903 · 1915 · 1923 · 1925 | `MOTION_POSTS` · `CREATE_ACTIONS` · `PARTS` · `APP_LEFT_OUT`의 v1 항목 |
| 2167-2370, 2384-2532, 2579-3530 | v1 모션 만들기. **남길 것이 섞여 있다**: `clean_draft_selection` 2376, `create_label` 2421(v2 연출안 6295와 아이템 연출안 6299도 씀), `delete_drafts` 2538, `works_of` 2558 |
| 4221-4327 | `user_motion_action` · `mark_motions` |
| 4328-4365 | `rig_package` · `lab_joint_package` |
| 4366-4437, 4446-4609 | 연기 · 채팅. `ensure_items` 4401 · `unmade_items` 4383 · `clean_selection` 4439는 남긴다 |
| 4610-4628, 6060, 6077 | 모션 타입 |
| 5171-5175 | `user_motions.dir_mtime()` 한 항 |
| 5223~ | 작업자의 `create` · `plan` · `check` · `release` · `data` 분기. `generate`와 v2 · 아이템 작업은 남긴다 |
| 5359, 5562 | `run_check` · `clean_check` |
| 5620-5829 | Lottie 릴리즈와 데이터 내보내기. `clean_release` 5629는 `start_item_lottie`가 쓰므로 남긴다 |

### 그 밖의 파이썬 [확인]

- `tools/check_all.py`: 묶음 `motions` · `acting` · `parts` · `arm`과 `run_parts` 358, `run_arm` 389, `_store`~`_make` 416-451, `run_motions` 454, `checked_samples` 478, `run_acting` 488, `combos` 297, `base_selection` 301, 상수 `QUICK_PARTS` · `ACTING_FACES` · `PART_LABELS` · `CHECKED_SAMPLE`. `motion_check.py`가 이 파일을 import하므로 파일은 남는다.
- `pipeline/acting.py`: `motion_types.variant` · `stripped`(1249, 1313, 2079-2081, 2981, 3016).
- `pipeline/engine_bundle.py`: 모션 타입 65-73, 193, 333, 390-402, 514-550, 740, 834-838, 905, 932, 1062-1073, 2305, 2433, 2441.
- `pipeline/rig_package.py`: 29, 251, 255, 338.

### 화면 [확인: 이름이 정의된 곳과 쓰는 곳을 비교]

| 파일 | 지울 부분 |
|---|---|
| `boot.js` | `V1_SCRIPTS`와 고르는 분기 |
| `main.js` | `LEFT_OUT_MODES`, `TAB_NOTES`의 연기 · 리깅, `RIG_ZOOM`, `setParts`와 파츠 메뉴, `setMode`의 `create` · `acting` · `rig` · `chat` · `motion`, `LAB_PAGES`의 v1 |
| `avatar.js` | `partsSystem` · `PARTS_ONLY` · `PARTS_KEY`, 330-334, `renderGrid`의 v1 표시, `acting-now` |
| `store.js` | 226-234 재생 단추의 리깅 · 연기. 조각(manifest) 부분은 남긴다 |
| `checks.js` | 15-90(점검 하나), 묶음 네 개, 93-95, 320-350의 v1 열기 |
| `jobs.js` | 35-38, 59-68 |
| `history.js` | 모션 쪽(`motionWorks` 등, 189-243) |
| `package.js` | 8-190 모션 릴리즈, 243-244 |
| `settings.js` 88, `items.js` 201 · 564, `work.js` 72 · 119 · 160 · 312, `drafts.js` 24 · 32 | v1 이름을 쓰는 줄 |

### Rust 엔진 [확인]

- 모션 타입: `assemble.rs:95-109`, `pose.rs:18-29`, `body.rs`의 `motion_type` 인자, `bundle.rs:177,232,530-534,860,1006`, `motion.rs:6-15`, `engine.rs`.
- `worn.rs:192`는 `"human"` 타입을 찾는다. v2 옷은 늘 `human`이므로, 묶음에 `human`만 담으면 Rust를 고치지 않아도 된다 [추정].

## 4. 지우는 순서

모든 단계 뒤: `.venv/bin/python -m pytest tests/`, `tools/output_hashes.py`(「바뀐 것 없음」), 커밋 하나.

| 단계 | 할 일 | 더 돌릴 것 |
|---|---|---|
| 0 | v2 아이템별 Lottie를 끝내고 커밋한다. 사용자 확인을 받고 태그를 남긴다 | `item_lottie.py --check` |
| 1 | (끝, 2026-12-29) 막는 것을 먼저 푼다: B-6 · B-1 · B-2 · B-7. 아무것도 지우지 않는다 | |
| 2 | (끝, 2026-12-29: 기본으로 하는 대신 `--parts`를 없앴다) `--parts=v2`를 기본으로 한다(`studio.sh`, 서버). 앱의 이름과 id는 6절 5를 정한 뒤 | `test_app_mode.py` |
| 3 | (끝, 2026-12-29) 화면: B-5(`rig_engine.js`를 `engine/fixtures/`로), v1 스크립트 7개, `viewer.html`의 칸, 3절의 화면 줄, 화면 시험 | `engine/scripts/fixtures.sh` → `cargo test`(B-5), `test_app_mode.py`(없어진 이름을 쓰면 오류가 난다), 스튜디오를 열어 메뉴마다 한 번씩 |
| 4 | (끝, 2026-12-29) 서버: 표식(2절 끝), 1-4의 엔드포인트, 작업 분기, zip의 v1 부분 | `test_work_import.py`, `test_item_motion_server.py`, `test_motion_v2.py` |
| 5 | (끝, 2026-12-29. `checks.py`의 그리기 · 깜빡임 · 급변 판정과 `render_server.js`는 연기 시험이 써서 남겼다) 점검: `check_all`의 네 묶음, 의상 점검 도구 4개, `joint_split/`, `app/build.sh` · `page_script.js`의 해당 줄 | 스튜디오 점검 탭의 빠른 점검, `app/build.sh` → `app/verify.sh` |
| 6 | (끝, 2026-12-29. AI 연결 설명은 `docs/ai-connection.md`로, `ai_client` · `dotlottie` 시험은 `test_ai_client.py` · `test_dotlottie.py`로 옮겼다) `lottie_release` · `catalog/release/`, 모션 만들기 모듈, `user_motions`, `motion_graphics`, B-3 · B-4, `tests/fixtures/user_motions/`와 만드는 도구, v1 데이터 | `fixtures.sh` → `cargo test`, 엔진 패키지 한 번 |
| 7 | (끝, 2026-12-29. 묶음 형식이 5가 됐다) 모션 타입: `motion_types.py`, `acting` · `engine_bundle` · `rig_package` · `catalog_rig`, Rust | `fixtures.sh` → `cargo test --features gpu`, iOS · 웹 예제 |
| 8 | (끝, 2026-12-29. `run.sh`: `run.sh`는 설치만 한다. `parts/mouth.svg`는 얼굴 시험이 써서 `tests/fixtures/`로 옮겼다) 문서, CLAUDE.md, `test_v1_border.py` | `git grep`으로 지운 파일 이름이 남았는지 |

- 7단계는 하지 않아도 v2만 쓰는 스튜디오가 된다. 앱 개발 쪽과 맞춘 뒤 해도 된다.
- 6 · 7단계에서 `output_hashes`는 v1 옷 조각이 빠져 실패할 수 있다. 나온 이름이 v1 옷과 그 모션뿐인지 보고, 사용자 승인 뒤에만 `--accept`한다. 얼굴 · 헤어 · 모자 · 든 것이 나오면 멈춘다.

## 5. `docs/v2-only.md`가 코드와 다른 곳

1. 「24개, 9,655줄」: 지금 24개 `.py`는 9,190줄이다. `joint_split/page.html`(538줄)을 더하면 9,728줄이다.
2. `tools/motion_layers.py`를 v1 전용으로 센다. v2가 읽는 파일을 만드는 도구다(B-2). `TIES`는 파이썬 import만 보므로 이 파일 의존을 잡지 못한다.
3. `rig_engine.js`를 「없어짐」으로 적었다. 엔진 기준 그림이 쓴다(B-5).
4. 「함께 쓰는 곳」에 빠진 것: `viewer.html`, `main.js`, `avatar.js`, `boot.js`, `store.js`, `jobs.js`, `items.js`, `settings.js`, `work.js`, `drafts.js`, `app/build.sh`, `app/page_script.js`, 엔진 예제.
5. 「없어짐」에 빠진 것: `tools/render_server.js`, `catalog/release/`, v1 데이터 파일, `run.sh` 묶음(`V1`에는 `build` · `compose_svg` · `register`가 있다).
6. 시험 도우미 의존(B-6)을 적지 않았다. 5단계를 막는 가장 큰 일이다.
7. 순서가 「화면 → 서버 → 파일」인데, 먼저 푸는 단계(1단계)가 없다.
8. 「`TIES`는 v1 옷을 그릴 때만 쓴다」: `motion_v2`의 둘(이름 길이, 저장 폴더)은 v2 모션을 저장할 때 쓴다.
9. `TIES` 8곳, `V1_SCRIPTS`를 v2만 쓰는 스튜디오가 불러오지 않는다는 설명은 코드와 맞다.

## 6. 정하지 못한 것

### 사용자가 정한 것 (2026-12-29, 조사 에이전트와의 대화에서)

- 아래 2 · 3번: v1 모션과 예전 작업 zip의 v1 모션은 필요 없다. 삭제해도 된다. `user_motions/v2/`는 v2 모션이므로 남긴다.
- 아래 4번: 나간 앱은 v1 옷을 쓰지 않는다. 7단계(모션 타입 · Rust)를 미룰 이유가 없다.
- 아래 1번: 연기는 화면 코드만 지운다. 기능은 남겨 나중에 다른 방식으로 쓴다. `chat_interrupt` · `dialogue_writer` · `model_loader`와 모델 도구 · 학습 자료 · 그 시험 · 샘플 데이터를 남긴다. 1-2절과 1-5절의 「삭제 후보」보다 이 결정이 앞선다.
  서버의 연기 엔드포인트(`/api/acting*`, `/api/chat*`, `/api/models*`)도 일단 남긴다(사용자 결정). 1-4절과 3절의 표에서 연기 부분(`studio_server.py` 1630-1874, 4366-4609의 연기 · 채팅)은 지우지 않는다.
  이 부분은 `motion_types`를 쓰므로(1739, 1863-1870, 4563줄) 7단계에서 함께 고친다. `rig_pose_play`(1838)는 `/api/rig`의 것이라 연기가 쓰는지 보고 정한다.
- 아래 5번: v2 앱은 별도 이름 · 폴더를 그대로 쓴다. 기존 앱은 쓰는 사람에게 지우게 한다. 지우기 전에 「작업 내보내기」를 안내해야 한다.
- 아래 6번: `spitem004`는 변환하지 않고 디자이너의 원본 Lottie를 v2에서 그대로 재생한다(2026-12-29에 넣음, `docs/parts-v2.md` 「특수 의상」). 엔진도 그린다.
- 아래 7번: `run.sh`는 설치 부분만 남기고 옛 모션 만들기와 그 그림 · 결과 파일을 지운다.
- 아래 8번: 코드 모션의 「테스트」 표시 기능을 지운다. 코드 모션은 모두 엔진 묶음에 들어간다.
- v1 코드 삭제를 시작했다(2026-12-29 사용자 승인). 맥에 저장된 v1 모션 파일은 지우지 않았다(따로 묻는다).

### 사용자가 정할 것

1. **연기 계산과 모델.** 엔진이 `acting` · `chat_classify` · `rig_pose`를 쓰므로 남기는 것이 기본이다. 화면만 쓰던 `chat_interrupt` · `dialogue_writer` · `model_loader`, 실험 도구(`chat_compare` · `judge_eval` · `judge_fallback` · `record_judge` · `judgment_sim/` · `face_distance` · `sync_model_contract`), `training/`을 지울지. 권장: 모델 도구는 남긴다. `record_judge`는 아이폰 모델 시험의 답을 만든다.
2. **각자 맥에 저장된 v1 데이터.** `user_motions/*.json`, `.trash`, `.marks`, `build/motion_drafts`, `build/motion_imports`, `catalogs/*/rigged`의 v1 옷 조각. 코드를 지워도 파일은 남고 열 수 없게 된다. 권장: 파일은 지우지 않는다. 지우기 전에 「작업 내보내기」를 안내한다. **`user_motions/v2/`가 같은 폴더 안에 있으므로 폴더째 지우면 안 된다.**
3. **예전 작업 파일(zip).** v1 모션이 든 zip을 열 때 거절할지, v1 부분만 건너뛰고 알릴지. 권장: 건너뛰고 알린다.
4. **앱 개발 쪽.** 이미 나간 앱이 v1 옷이나 모션 타입이 든 묶음을 쓰는지. 쓰면 7단계를 미룬다. `docs/engine-app-guide.md`도 고쳐야 한다.
5. **맥 앱의 이름과 id.** `--parts=v2` 앱은 id가 `com.avatarstudio.app.v2`이고 데이터 폴더가 따로다. v2를 기본으로 하며 id를 바꾸면 쓰던 사람의 작업이 안 보인다.
6. **`spitem004`.** v2가 없는 유일한 옷이었다. 지금은 스튜디오, 아이템별 Lottie, 엔진에 모두 있다.
7. **`run.sh` 묶음.** `run.sh`, `parts/`(38개), `output/`의 추적 파일(61개), `avatar.png`, `build` · `compose_svg` · `register`. CLAUDE.md가 「감정 모션 전체 보기」로 안내한다. 의존성 설치(`.venv`, `tools/node_modules`)도 `run.sh:17-34`가 하므로 [확인] 그 부분은 남기거나 다른 곳으로 옮겨야 한다.
8. **코드 모션의 「릴리즈 표시」**(`user_motions/.marks/code.json`). 지우면 테스트로 내려 둔 코드 모션도 엔진 묶음에 들어간다. 이 표시를 v2에 남길지.

### 확인하지 못한 것

- 실제로 지웠을 때 시험이 통과하는지. 아무것도 돌리지 않았다.
- 사용자 맥에 v1 모션과 시안이 몇 개 있는지. 이 워크트리에는 없고 원래 폴더는 보지 않았다.
- v2만 쓸 때 `catalog_rig.generate`가 v1 옷 조각을 아직 만드는지. 만들면 시간과 용량만 들고 고장은 아니다 [추정].
- `auto_rig` · `regions` 안에서 v1 모션에만 쓰는 부분(앞 사본 · 윤곽선 · 든 것 숨기기)을 뗄 수 있는지. 새 옷 변환 결과가 바뀔 위험이 있어 남기는 쪽으로 적었다.
- `.env*`와 `app/auth.config.json`은 지시대로 열지 않았다. `.env.sample`은 파일 이름 검색에만 걸렸다. v1 설정 이름이 있으면 8단계에서 뺀다.
