# 파츠 v2만 쓰기

스튜디오와 맥 앱은 파츠 v2만 쓴다. v1은 2026-12-29에 지웠다(사용자 결정). 지우기 전 상태는 태그 `parts-v1-last`에 있고, 지운 것의 목록과 순서는 `docs/v1-removal.md`에 있다.

## 1. 이름은 v1에서 왔지만 남은 코드

| 구분 | 무엇 |
|---|---|
| v2 자신 | `tools/pose_rig_lab/`, `parts_v2_*`, `motion_v2`, `outfit_drafts`, `memos`, `part_check`, `ref_link`, `engine/core/src/v2` |
| v2가 쓰는 것 | 카탈로그(`catalog_*`), 얼굴 · 헤어 · 액세서리를 리깅하고 새 옷을 변환하는 `auto_rig` · `regions` · `splitting` · `weights` · `generated`, 감정 모션 `motions`(v2 얼굴과 v2 모션의 원본), `joint_rules`, `accessories`, `hair_motion`, 그리기(`export_*`, `bake`, `morph`), 연기 계산(`acting`, `chat_*`, `rig_pose`: 엔진이 쓴다), 엔진 묶음(`engine_bundle`, `rig_package`, 기준 그림을 그리는 `engine/fixtures/rig_engine.js`), AI 호출(`ai_client`) |
| 화면 없이 남긴 것 | 연기의 서버 엔드포인트와 모델 도구(`chat_interrupt`, `dialogue_writer`, `model_loader`). 나중에 다른 방식으로 쓴다(사용자 결정) |

## 2. 기능마다 어떻게 됐나

| 기능 | v2만 쓸 때 |
|---|---|
| 연기(대본 · 대화), 점검의 「표정 연기」 | **뺀다**(2026-12-29 사용자 결정). 연기 계산은 엔진이 쓰므로 남긴다. 나중에 넣는다면 웹용 엔진(`engine/ffi/web`)이 이미 v2 옷을 입고 연기와 대화를 재생하므로 화면을 그 엔진으로 그린다 |
| 아이템 움직임의 「입혀 보기」 | 그대로 쓴다. 얼굴 · 스킨 컬러 · 헤어와 기본 몸만 그리고 v1 옷을 쓰지 않는다 |
| 엔진 패키지 | 언제나 v1 옷을 뺀다(`engine_bundle.py --all --no-outfits`, 기본 속옷만 남김). `v2/`를 뺀 묶음이 26 MB에서 10 MB로 준다. |
| 디자이너가 만든 v2 모션 | 모션 탭에서 「출시에 넣기」를 누른 것이 엔진 패키지의 `v2/kit.json`에 들어간다 |
| 출시의 모션 내보내기(아이템 파츠 Lottie · 데이터) | v2에도 필요하다(2026-12-29 사용자 결정). 상의 · 하의 · 신발 · 양말 · 셋업 · 스페셜과 얼굴 · 표정 · 헤어 · 모자 · 머리 장식 · 안경 · 수염 · 얼굴 장식 · 바디템 · 든 것은 출시의 「Lottie 파일」로 나온다(`docs/item-lottie-v2.md`). 옷의 데이터는 「엔진 데이터 (JSON)」로 나온다. v1의 것(`lottie_release`)은 지웠다 |

v2가 없는 옷은 없다. `spitem004`는 원본 Lottie를 그대로 재생한다(엔진도). `shoes002`는 v2의 샘플 신발이 그 그림이다.
