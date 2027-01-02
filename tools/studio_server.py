"""Local server for the Avatar Studio: serves catalog/ and runs rigging jobs.

usage: .venv/bin/python tools/studio_server.py [--port 8765]
then open http://127.0.0.1:8765/viewer.html
A studio server already on the port is stopped first (another program there is left alone).

The viewer needs it: a page opened from file:// can neither run
the rigging pipeline nor load the rigged fragments. Listens on 127.0.0.1 only.

API (JSON)
  GET  /api/catalogs          {"current": the version this server runs on or null, "versions": [meta.json + "name",
                              ...] newest first} (pipeline/catalog_store.py: catalogs/<name>/, one folder a loaded
                              catalog)
  POST /api/catalogs/load     {"master": a master catalog json (an object with version, slots and tabs, up to 10 MB)}
                              -> {"same": name} when that very master is loaded already, else checked (400 in Korean:
                              catalog_store.check_master) and {"job": id} (202): a job (action "catalog", the general
                              queue; the master never in the job) downloading it into a version folder of its own,
                              its "result" {"name"}; a load that fails leaves nothing in the list. Loading does not
                              switch. 409 while a load is going
  POST /api/catalogs/refetch  {} -> {"job": id} (202): the assets the load of the version in use could not use downloaded
                              again (catalog_store.refetch_problems), a job as a load, its "result" {"name", "returned",
                              "left"}; the page switches to the same version for the server to read it anew
  POST /api/catalogs/switch   {"name"} -> {"restarting": true}: catalogs/current written, the answer sent and the server
                              run again, its pin taken off (every module reads the catalog's paths as it is
                              imported); 409 "작업이 끝나면 바꿀 수 있습니다" while a job is queued or running (either
                              queue), 400 for a name not in the list
  POST /api/catalogs/delete   {"name"} -> {"versions"}: that version's folder removed with its settings and work; 409 as
                              the switch, 400 for a name not in the list, the version in use or the one current names
                              (the four POSTs as 모션 만들기's: JSON only, from this server's page only)
  With no catalog loaded an API that needs one answers 409 {"error": "카탈로그를 먼저 불러오세요", "noCatalog": true},
  /viewer-data.js a stub with no catalog in it (the page shows its load screen) and /assets/... 404. As it starts the
  server clears a load cut off (catalogs/.incoming-*), moves this Mac's work of before versions into catalogs/0.52.5/
  once (catalog_store.migrate_legacy) and pins the version in use, or none, for its whole life (catalog_store.pin:
  AVATAR_CATALOG_DIR with AVATAR_CATALOG_PINNED, which its jobs inherit), then runs itself again. "current" is the
  version it runs on: a switch from the terminal (catalog_store.py use, fetch_catalog.sh) waits for a restart; the
  switch above takes the pin off before it runs itself again. An AVATAR_CATALOG_DIR given from outside is used as it is.
  GET  /api/manifest          the rigged store (format 4): motions (hash, face span), items
                              (+ "ready": the motions each item has up to date)
                              (+ "catalog": the version in use and what it changed, from its meta.json's "diff":
                              {"name" (None: none), "from" (the version it was loaded after, None: no diff),
                              "added": ["slot/id", ...], "changed" (drawn differently), "realign": {"slot/id": why}}:
                              the changed items and the ones the version before left to look at (the diff's "pending")
                              that have settings (accessory_parts.json, a hair's hair_motion.json) not saved in this
                              version yet (catalog_store.reviewed: a save, a 「삭제」 too, marks the item), why being
                              "설정이 그림과 맞지 않습니다" when the settings do not fit the new drawing
                              (accessories.errors), else "그림이 바뀌었습니다. 움직임을 확인해 주세요". Everything but
                              "name" (the folder's name, None with none in use) is empty for a folder that is no
                              version folder (the tests' catalog))
  POST /api/jobs              {"selection": {...}} or {"items": [["slot","item"], ...]},
                              optional "action": "generate" (default) | "delete",
                              "motions": [...] (default all; required for delete),
                              "force": bool (make existing motions again: overwrite), "label": "..."
                              -> {"id": ...}; jobs run one at a time, in order, so a
                              delete never races a generation on the manifest
  GET  /api/jobs              recent jobs
  GET  /api/jobs/<id>         {"state": queued|running|done|failed, "done", "total", "message", "log", "failures"}
                              (+ "fraction" for a check-all job: the run's share done, into the group going)
  GET  /api/sets              {"sets": [...]}: the saved sets (sets/<id>.json), oldest first
  PUT  /api/sets/<id>         {"name", "createdAt", "catalogVersion", "selection"} -> written to sets/<id>.json
  DELETE /api/sets/<id>       -> {"deleted": bool}
  GET  /api/rig-test/hips     {"saved": {item: mode}, "canSave": bool}: the 리깅 테스트 page's 엉덩이 폭 chosen for each
                              parts v2 bottom
  GET  /api/rig-test/parts    {"saved": {item: {index: {"from", "paths"}}}, "canSave": bool}: the 리깅 테스트 page's
                              조각 card's replaced pieces (tools/pose_rig_lab/part_overrides.json)
  PUT  /api/rig-test/parts    {"item", "index", "override": {"from", "paths": [{"d", "fill"?, ...}]} | null} -> written
                              to that file (the app's own: outfit_values), all of them back
                              (or {"item", "pieces": {index: override}}: all of the item's at once)
  GET  /api/rig-test/part-history?item=<item> [{"at", "pieces"}]: its replaced pieces before each of its last saves
  GET  /api/rig-test/adjusted {item: {"fit": [words], "pieces": n}}: the outfits with a 의상 조정 or replaced pieces
  POST /api/rig-test/parts/check {"facts", "images": {"piece", "poses"}} -> 202 a job (the AI's queue, one at a time:
                              409 meanwhile; run_part_check): the 조각 card's piece checked by Claude, its result
                              {"report": {verdict, summary, issues: [{severity, title, detail, fix}]}, "dropped", "usage"}
                              (pipeline/part_check.py). Not in the app
  GET  /api/rig-test/rules    {"saved": {bone: [lo, hi]} | null, "canSave": bool}: the 리깅 테스트's 관절 허용 범위 (파츠 v2's
                              joints' ranges, degrees from the rest pose, tools/pose_rig_lab/joint_rules_v2.json; null:
                              none saved, every joint free)
  PUT  /api/rig-test/rules    {"rules": {bone: [lo, hi]} | null} -> written there (null or {} takes the file's rules away);
                              the app: 404, another site's page: 403
  GET  /api/rig-test/item-rules {"saved": {"bottom/<id>": {bone: [lo, hi]}}, "canSave": bool}: each skirt's own 다리
                              허용 범위 (thighL · calfL · thighR · calfR, degrees from rest; tools/pose_rig_lab/item_rules.json),
                              a skirt not in it takes the page's default
  PUT  /api/rig-test/item-rules {"item": "bottom/<id>", "rules": {bone: [lo, hi]} | null} -> written there (null: back to
                              the default), all of them back; another site's page: 403
  GET  /api/rig-test/top-fits {"saved": {"top/<id>": {"length"?: "normal" | "tuck", "width"?: "drawn" | "bottom"}}, "canSave": bool}:
                              each top's own 길이 · 밑단 폭 (tools/pose_rig_lab/top_fits.json); a top not in it: as drawn
  PUT  /api/rig-test/top-fits {"item": "top/<id>", "fit": as above ("": as drawn)} -> written there (none:
                              back to as drawn), all of them back; another site's page: 403
  GET  /api/rig/reflect       {"engine": {"checked", "changed": [file]}, "rigTest": {"stale": [file]}}: the 리깅 테스트's 반영하기, 엔진 빌드:
                              the sources the engine's references were made from that changed since (engine/fixtures/
                              out/sources.json's hashes), and the files saved on the 리깅 테스트 that its page has not got
  POST /api/rig-test/build    {} -> {"stale": []}: the 리깅 테스트's page made again (build.py --page-only); the app: 404
  POST /api/rig-test/export   {"motion", "frames": [the page's drawing of each, SVG]} -> as /api/export/lottie: the
                              리깅 테스트's motion on the v2 outfits worn there, output/<YYYY-MM-DD_NN>/v2_<motion>.json
                              (export_rig_test; some seconds, up to 512 MB of body; the app has it too)
  POST /api/rig-test/export-gif {"motion", "pictures": [each frame, a PNG in base64]} -> as /api/motion-create/export-gif: v2_<motion>.gif
  POST /api/rig-test/export-data {"motion", "data"} -> as /api/export/lottie: the motion as data (v2_<motion>_data.json)
  POST /api/rig-test/avatar   {"selection" ("hair901@2": that version of a 시안), "motion": a name, or {"face", "frames", "tracks"} steered} -> {"frames", "skin", "layers"}: the face, hair, hats, glasses and
                              what is on the back and in the hands of 편집's avatar, by that motion, for the page to lay
                              on its bones (parts_v2_avatar; under a second)
  GET  /api/outfit-drafts     [시안: the items uploaded as SVG or begun from one of the catalog's (pipeline/outfit_drafts.py saved)]
  GET  /api/outfit-drafts/<key>?v=<version>  one version (the newest with no v): its state, its drawing, the places to look at
                              (a catalog's outfit made parts v2, "top001": its memos; /note, /memos and the page take it too)
  GET  /api/outfit-drafts/items  {"top/top001": how many memos}, the catalog's outfits with one
  GET  /api/outfit-drafts/svgs?key=<key>&v=<version>  a zip of its drawings, a file a layer
  POST /api/outfit-drafts/draw   {"request", "name", "slot", "whole", "images"?} | {"request", "key", "v", "images"?}: a hair or a hat drawn or changed by words (words_make.py), a job
  POST /api/outfit-drafts/mend   {"key", "v"}: 점검하고 고치기 (draft_mend.py), a job: {"v": the best, "was", "had", "count", "changed", "tried", "usage"}
  POST /api/outfit-drafts     {"slot", "name", "svg", "skirt"?} | {"slot", "name", "base": a copy of that item of the catalog} |
                              {"key", "svg", "layer"?} (the next version) -> 202 a job with "key", "v": made
                              parts v2 and checked; /again {"key", "v"}: the same for a version cut off; /trash {"key"} -> the list
                              /note {"key", "v", "pose", "with", "ok"?, "memo"?} -> {"notes"}: a picture fine as it is, a memo on it;
                              /parts {"key", "v", "item", "pieces"} -> 202: its pieces changed (as PUT /api/rig-test/parts), checked again;
                              /confirm {"key", "v", "on"}: 확정, or taken back; /adopt {"key"} -> {"item"}: put in as the catalog's item
                              drawn the same (adopt_draft: git files written);
                              GET /memos?key=<key>: the memos and their drawings, a zip
  GET  /api/memos             every memo, an outfit's or a motion's (pipeline/memos.py); POST {"motion", "label", "frame", "worn", "memo"}: one on
                              a motion's frame;
                              GET /kept, POST /keep {"motion", "frame", "kind", "says", "worn", "on"}: 모션 점검's findings fine as they are
                              (the app: 404; GET /rig_test/index.html?draft=<key>&v=<version>: the page with it in)
  GET  /api/motion-v2         [the 파츠 v2 motions made by words (motion_v2.saved)]
  POST /api/motion-v2/plan    as create, "plan"?: the one to refine, "planRequest" -> 202 a job: {"plan", "usage", "mode"}
  POST /api/motion-v2/create  {"plan"?, "request", "previous"?: the motion on show, "base"?: the page's own motion changed} -> 202 a job (the AI's queue): its "result" is
                              {"motion", "fixes", "usage", "mode"}; "drawn"?: AI가 보고 다듬기 (motion_v2.clean_request), "mended" in the result too
                              ("refs"?: what the AI is to look at (motion_v2.clean_refs), of either)
  POST /api/motion-v2/outfits {"motion", "worn"?, "whole"?: bool (전체 점검)} -> 202 a job: the motion being made seen in the outfits (의상 대응, motion_outfits.check), its "result" the outfits
  POST /api/motion-v2/tips    {"base"?, "previous", "problems"} -> 202 a job (the AI's queue): ways to mend what was found (motion_v2.ask_tips)
  POST /api/motion-v2/fix     {"base"?, "previous", "picks", "note"?} -> 202 a job (the AI's queue): those picked, made (motion_v2.ask_fix)
  POST /api/motion-v2/cancel  {"job"} -> {"state"}: a job of the five above stopped (중지): "stopped", or as it already ended; 400 for any other job
  POST /api/motion-v2/link    {"url"} -> what is at a link, to be attached: a picture, a Lottie or a page's words and picture (ref_link)
  POST /api/motion-v2/save    {"motion", "label", "request", "name"?: over that one} -> its record, kept in user_motions/v2/
  GET  /api/motion-v2/works   [the works being made (작업 내역), as the page keeps them] (motion_v2.works)
  POST /api/motion-v2/works   {"do": "keep", "work"} | {"do": "drop", "id"} -> {}: one kept in user_motions/works/, or gone for good
  GET  /api/motion-v2/trash   [{"id", "label", "trashed"}]
  POST /api/motion-v2/trash   {"do": "trash" | "release" | "test", "name"} | {"do": "restore" | "purge", "id"} -> {"motions", "trash"};
                              "release" with "ok": [what was said fine], 400 till its 출시 점검 is passed (release_gate.allow)
  GET  /api/motion-v2/release/<name> -> what its 출시 점검 found (release_gate.told); POST /api/motion-v2/outfits {"name"}: that check, a job
  PUT  /api/rig-test/hips     {"item": "bottom/<id>", "mode": "" | "match" | "half" | "orig"} -> written to
                              tools/pose_rig_lab/hip_widths.json (git: the page is built from it, docs/parts-v2.md);
                              the app answers it as a left-out feature's (the file is in its bundle)
  POST /api/check-runs        {"groups": ["move", "outline", "combo", "same", "diff"], "quick": bool, "types"?: bool (대표 점검), "changed"?: bool (바뀐 것만 점검), "before"?: a commit of /api/page-commits (diff), "items"?: [v2 outfit]} -> a job running
                              tools/check_all.py (the 점검 tab); its "result": {"run": id, ...}
  GET  /api/page-commits      [{"id", "at", "title"}]: the commits the rig page changed in, newest first (모션 전후 비교)
  GET  /api/check-runs        [{"id", "started", "finished", "quick", "groups", "kept"}], newest first: the runs
                              (build/check_runs) and the ones kept (check_kept)
  GET  /api/check-runs/<id>   the run's summary.json, "ignored" as catalog/check_ignores.json says now; its pictures
                              are at /check-runs/<id>/images/<n>.png
  PUT  /api/check-runs/<id>/keep {"name"?} -> the run copied to check_kept/<id>/ under that name; DELETE: removed
  DELETE /api/check-kept      every kept run's copy removed -> {"removed": how many}
  PUT  /api/check-ignores     {"id": issue id, "ignored": bool, "note"?, "run"?} -> catalog/check_ignores.json (and
                              docs/check-checklist.md written again)
  PUT  /api/check-base        {"run": id, "id"?: issue id} -> {"saved": how many outfits}: the pictures the run drew of that
                              issue's outfit (no id: of every open one) kept as right (check_base/, tools/check_all.py approve)
  POST /api/engine-package    {"platforms": ["ios", "android"], "model": bool, "modelFile"?: bool} -> a job running
                              tools/engine_package.py (the 패키지 tab): the engine built for the apps and collected
                              into build/engine_package ("model": the acting model on iOS, the package that runs it
                              and, unless "modelFile" is false, its file); the job has "step" (its name) and
                              "fraction" as it goes, and the one already going is given back instead of a second
  GET  /api/engine-package    {"path", "platforms": {platform: {"at", "commit", "items", "seconds", "files"}}}: the
                              package as it was last made
  POST /api/acting            {"selection": {...}, "script": {"lines": [{"speaker": "bot", "text"}]},
                               "stream"?: {"cps": chars a second the answers come in}}; a line may carry
                              "voice": {"words": [{"start", "end"}], "levels": {"fps", "values"}} (a TTS: acting.voice_plan)
                              -> {"lottie", "beats", "lines", "duration", "missing", "emotions", "gestures"}: the script
                              acted by the avatar
                              (pipeline/acting.py), made on the spot; the items need their static fragments
  POST /api/acting/write      {"sample": id} -> {"lines": [{"speaker", "text"}], "tagged"}: a new monologue on the
                              sample's theme, written by the on-device model at $WRITER_URL (llama-server, the base
                              Qwen3.5-2B) and tagged by the acting model at $ACTING_URL (dialogue_writer.py); 503
                              without the writer
  POST /api/chat              {"me": selection, "other": selection, "messages": [{"who": "me"|"other", "text"}],
                               "rate"?: syllables a second} -> both avatars acting the chat, one saying a message
                              while the other listens: {"me": {"lottie", "missing"}, "other": {...}, "duration",
                              "lines": [{"who", "text", "blocked", "label", "t0", "t1", "chars"}]}; messages classified
                              by the acting model at $ACTING_URL (llama-server), else by the actor's rules.
                              A message may be a direction instead of a text ({"who", "direct": {...}}: acted
                              without words, acting.clean_direction).
                              Or a wait ({"wait": s}: no message for that long; both avatars do idle presets by
                              themselves, told as "idle": {who: [[s, preset]]}).
                              "gains"?: {"gaze", "head", "follow"}: the eyes and the head going farther, to compare
                              (acting.clean_gains; none: the acting as it is), told back as "gains".
                              "interruptAt"?: s the acting is interrupted at (both avatars go over to waiting over
                              "interruptBlend"? s; the animations are the moments around the cut alone:
                              "interrupted": {"at", "blend", "from"} too)
  GET  /api/chat/options     what a direction of the 채팅 tab is put together from: {"feelings", "looks", "heads",
                              "gestures", "marks"}, each {name: its name in Korean}; "places": each named look's
                              [x, y]; and the presets to start from
                              ("presets": catalog/direction_presets.json, "groups": their groups' names)
  POST /api/chat/prepare      {"me": selection, "other": selection} -> {"made", "missing"}: both avatars' items made
                              (static look + talk) and rigged for the chat, back when ready (the 채팅 tab on entering)
  POST /api/export/lottie     {"motion": name, "lottie": {...}, "folder"?} -> {"path", "folder",
                              "folderName", "bytes"}: a motion as the page plays it, saved as
                              output/<YYYY-MM-DD_NN>/<motion>.json (내보내기: its first motion makes the day's next
                              folder, the rest name it in "folder"; at most 64 MB); refused when iOS / Android would
                              play it otherwise (lottie_compat)
  POST /api/timing            {"what", "ms", ...}: a step the page timed, into build/studio_timing.jsonl with the
                              server's own (every API request and its steps, every job): tools/timing_report.py
  GET  /api/motion-ai/settings the AI connection of 모션 만들기 (local_settings.ai_settings: {"mode", "keySet", "keyTail",
                              "claudeFound", "model", "effort", "maxTokens", "spentTodayUsd",
                              "spentTotalUsd"}; never the key)
  POST /api/motion-ai/settings {"mode"?, "apiKey"?, "model"?, "effort"?, "maxTokens"?} -> written to
                              .env.local and set in the server's environment (an empty apiKey keeps the key) -> the
                              settings as GET gives them
  POST /api/export/work       {} or {"only": "memos"} (memo-<YYYY-MM-DD_NN>.zip) -> {"path": "output/work-<YYYY-MM-DD_NN>.zip", "files": [the names in the zip]}: all of this
                              studio's settings and work in one zip (「작업 내보내기」, the app and the repository's studio
                              alike; the day's next number, taken by creating the file so two at once take two):
                              manifest.json {"app": $APP_VERSION, else the repository's short commit hash, "" with none,
                              "made": ISO time, "catalog": {"name": the version's folder, "version"} or null with no version
                              in use, "files": the names in the zip, "format": WORK_FORMAT}, catalog/ accessory_parts.json, hair_motion.json and
                              reviewed.json of the version in use (those there), settings/check_ignores.json,
                              user_motions/v2/*.json, user_motions/works/*.json, sets/*.json, history/items/*.json, outfits/outfit_values.json,
                              memos/, drafts/ (the SVGs
                              uploaded). Never the API key or .env.local, the catalog and its assets, the motions' pieces
                              (rigged/), the trashes or the check records. 400 in Korean for a file that cannot be read or
                              written; JSON from this server's own page only, as 모션 만들기's POSTs
  POST /api/import/work/check {"zip": a work zip in base64} -> {"manifest": {"app", "made"}, "catalog": {"zip",
                              "current", "same"}, "entries": [{"group": WORK_GROUPS' keys, "key", "name", "state":
                              new|same|differs|copy|skip, "note"}], "skipped": [names no work has]}: what 작업 불러오기
                              would take (work_import_plan), nothing written. Item settings and motions being made only from a
                              zip made on the catalog version in use; 400 in Korean for a file that is no work zip, or one of
                              a later WORK_FORMAT
  POST /api/import/work       {"zip", "only"?: "memos"} -> {"backup": the work zip this studio's work went to first, or null, "added":
                              {group: n}, "renamed": [{"group", "from", "to"}], "replaced": [{"name", "trashId"}], "job": the
                              items rigged again or null,
                              "plan"}: all of it taken, the zip's in place of what both have (a motion or a draft of mine to
                              its trash), what only this studio has left as it is (work_import_apply).
                              Both JSON from this server's own page only, as 모션 만들기's POSTs
  GET  /api/export/recent     {"exports": [{"path", "kind": folder|work, "at"}]}: the newest 10 exports (dated folders
                              and work zips), for 작업 ▾ (the path is what POST /api/export/reveal takes)
  POST /api/export/reveal     {"path": an export's "path" or "folder"} -> {"revealed": path}: that file shown selected in
                              the Finder (open -R), or that folder opened; only output/<YYYY-MM-DD_NN>, a <motion>.json /
                              .gif in it and output/work-<YYYY-MM-DD_NN>.zip, there (400 in Korean for any other path, one
                              gone, a computer that is no Mac);
                              JSON from this server's own page only, as 모션 만들기's POSTs. AVATAR_REVEAL_LOG (tests): the
                              command written to that file, not run
  POST /api/motion-create/export-gif {"motion": name, "lottie": {...}, "folder"?} -> {"path", "folder", "folderName",
                              "bytes", "frames"}: the Lottie the maker's 「Lottie 내보내기」 sends, drawn frame by frame
                              (rlottie) and written as an animated GIF, output/<YYYY-MM-DD_NN>/<motion>.gif: at the
                              Lottie's frame rate (up to 50), looping for ever, on the preview's white, 400 px wide at most
                              (up to 300 frames); to share, with no motion in it (up to 64 MB of body; 400 in Korean for
                              a Lottie that cannot be a GIF)
  GET  /api/item-lottie       the v2 motions an 아이템별 Lottie can be made of: [{"name", "label", "group", "frames"}]
                              (the page's own, and the designer's put into the release)
  POST /api/item-lottie       {"motions": [name, ...]} -> a job (action "itemlottie", the general queue): the motions of
                              every v2 top, bottom and pair of shoes as Lotties of their own (tools/pose_rig_lab/
                              item_lottie.py) in a new output/<YYYY-MM-DD_NN>/item-lottie; its "result" {"path", "folder",
                              "items", "motions"}. 409 while one is going. With "kind": "data" (action "itemdata") what the
                              engine draws them of: every v2 outfit's pieces and these motions (v2_kit.js), in .../item-data
  POST /api/item-motion/item  {"item"} -> what the 악세사리 · 바디템 tabs edit the item's own secondary motion with: its
                              saved settings as a plan among them (item_motion_info)
  POST /api/item-motion/preview {"item", "plan" or "rules", "selection", "alone"?} -> {"lottie", ..., "box"}: the item
                              moving by those settings on the face, skin and hair of the selection, or with "alone":
                              true by itself, cut to its area ("box", canvas px: item_box) (item_motion_preview)
  POST /api/item-motion/save  {"item", "plan" or "rules", "request"?, "from"?} -> the settings written to
                              the version folder's accessory_parts.json (a plan kept as a version of kind "save": "draftId")
                              and the item rigged again (item_motion_save); a plan with an ask whose way is not picked,
                              or a picked way that adds a part, is refused (item_plan.plan_block's sentence)
  POST /api/item-motion/plan  {"item", "request", "plan"?, "planRequest"?, "from"?} -> a job (one at a time with 모션
                              만들기's) asking the AI once for the item's plan (연출안), to refine the plan given
                              (run_item_plan); its result's "draftId" the version it was kept as (going on from "from")
  GET  /api/item-drafts       the item editor's versions by work (list_item_drafts: {"works": [{"drafts": [{"id",
                              "created", "request", "item", "slot", "slotLabel", "from", "kind", "catalogVersion"}]}],
                              "kept"}; "catalogVersion": the catalog version it was made in, None for one kept before)
  POST /api/item-drafts/delete {"ids": [...]} -> {"deleted": n}: those versions' files gone, as the drafts' above
  GET  /api/item-drafts/<id>  a kept version with its plan (read_item_draft); 400 for an id that is none, 404 for one
                              not kept (both GETs: 403 for an Origin that is not this server's own)
  GET  /app-mode.js           `window.AVATAR_COMMIT = "<short hash>";` (COMMIT, by the page's title), then
                              `window.AVATAR_APP = {"version": $APP_VERSION or ""};` in the app (AVATAR_APP=1), else
                              `window.AVATAR_APP = null;`, and `window.AVATAR_ENGINE_BUILD = true|false;` (ENGINE_BUILD):
                              the page (catalog/viewer.html) reads it before its scripts

The 릴리즈 tab's 엔진 빌드 (GET/POST /api/engine-package) is hidden and refused (404 {"error": ENGINE_BUILD_OFF}) unless
AVATAR_ENGINE_BUILD=1 (./studio.sh --engine-build, or the line in .env.local); never in the app (no Rust build there).

The Mac app (AVATAR_APP=1, APP_MODE: read once, as the module is imported) leaves some features out: the 연기 group (액팅,
채팅), the 점검 tab's 액팅 and the 릴리즈 tab's 엔진 빌드 (they need the model servers or the Rust build). The page does not draw them (catalog/studio/main.js) and app_blocked answers their requests, whatever the method, 404
{"error": "앱에 없는 기능입니다"} before anything else is read (APP_LEFT_OUT):
  /api/acting*            액팅 (POST /api/acting, /api/acting/write)
  /api/chat*              채팅 (POST /api/chat, /api/chat/prepare, GET /api/chat/options)
  /api/models             the model servers' addresses, which 액팅 and 채팅 show and nothing else asks
  POST /api/models/acting {"model", "adapter"?} -> 202: the acting model loading on a llama-server this studio starts
                              (액팅 · 채팅 「엔진 불러오기」, tools/model_loader.py; GET /api/models "load" says how it went);
                              400 for no such file, 409 while one loads or for a model the studio was started with
  /api/engine-package     the 릴리즈 tab's 엔진 빌드
and a POST /api/jobs of a kind of job the page would queue only from them (APP_LEFT_OUT_ACTIONS: "package"). What the tabs that stay call is never refused: /api/jobs (generate), /api/manifest, /api/sets,
/api/rig-test*, /api/motion-*, /api/item-*, /api/export/*, /api/import/work*, /api/catalogs*, /api/timing
and the pages and files. Without AVATAR_APP nothing here is refused: the studio is as it was.
"""
import argparse
import base64
import binascii
import contextlib
import copy
import datetime
import errno
import hashlib
import io
import json
import math
import os
import queue
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import uuid
import zipfile
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import accessories  # noqa: E402
import app_paths  # noqa: E402
import catalog_art  # noqa: E402
import catalog_rig  # noqa: E402
import auto_rig  # noqa: E402
import catalog_store  # noqa: E402
import hair_motion  # noqa: E402
import hair_plan  # noqa: E402
import item_brief  # noqa: E402
import item_effect  # noqa: E402
import item_plan  # noqa: E402
import check_all  # noqa: E402
import engine_package  # noqa: E402
import memos  # noqa: E402
import local_settings  # noqa: E402
import lottie_compat  # noqa: E402
import ai_client  # noqa: E402
import motion_effects  # noqa: E402
import motion_v2  # noqa: E402
import motion_outfits  # noqa: E402
import release_gate  # noqa: E402
import outfit_drafts  # noqa: E402
from catalog_model import Catalog  # noqa: E402

CATALOG_DIR = ROOT / "catalog"
PIPELINE_DIR = ROOT / "pipeline"
SETS_DIR = Path(os.environ.get("AVATAR_SETS_DIR") or app_paths.data_path("sets"))  # env: a separate folder (tests)
SET_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
SET_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
MAX_BODY = 1 << 20
LOG_LINES = 200
OUTPUT_DIR = Path(os.environ.get("AVATAR_OUTPUT_DIR") or app_paths.data_path("output"))  # env: a separate folder (tests)
RIG_TEST_FPS = 30
RIG_TEST_FRAMES = 301  # a motion of the 리깅 테스트 (10 seconds; its longest is far under)
RIG_TEST_EXPORT_MAX = 512 << 20  # its frames as the page draws them (a checked skirt: 1 MB a frame)
MAX_EXPORT = 64 << 20  # a Lottie exported (a knit skirt flaring with the legs was 18 MB)
MOTION_NAME = re.compile(r"[A-Za-z0-9_-]{1,64}")
# the item editor's versions (이력): each plan asked, refined or saved of an item (keep_item_draft), the newest kept
ITEM_DRAFTS_DIR = Path(os.environ.get("AVATAR_ITEM_DRAFTS_DIR") or app_paths.data_path("build", "item_drafts"))
ITEM_DRAFTS_KEPT = 50
DRAFT_ID = re.compile(r"[0-9a-f]{12}")
CREATE_REQUEST_MAX = 2000      # a request's characters
WORDS_IMAGES_MAX = 3  # the reference pictures of one 말로 그리기
CREATE_BODY_MAX = 24 << 20     # a request with its reference images (3 of 5 MB, base64)
LOGGED_REQUEST = 80            # a request's characters a job's label (and so its log and timing line) shows

# ---------------------------------------------------------------- timing: how long each thing took
# One JSON line per request, job and step of the page ({"at", "what", "ms", ...}) in build/studio_timing.jsonl, and
# on the console: where the time goes when a motion, an acting or a pose is made (tools/timing_report.py reads it).
TIMING_LOG = Path(os.environ.get("AVATAR_TIMING_LOG") or app_paths.data_path("build", "studio_timing.jsonl"))
timing_lock = threading.Lock()
_stages = threading.local()  # the steps of the request this thread is answering: {name: ms}


def timing(what, ms, **info):
    line = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "what": what, "ms": round(ms, 1), **info}
    try:
        with timing_lock:
            TIMING_LOG.parent.mkdir(parents=True, exist_ok=True)
            with TIMING_LOG.open("a") as f:
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
    except OSError:
        pass  # (the log is a help, not the work)
    print(f"[timing] {what} {ms / 1000:.2f}s " + " ".join(f"{k}={v}" for k, v in info.items()), flush=True)


class stage:
    """with stage("compose"): ... adds the block's time to the request's steps (logged with the request)."""

    def __init__(self, name):
        self.name = name

    def __enter__(self):
        self.t = time.time()

    def __exit__(self, *exc):
        steps = getattr(_stages, "steps", None)
        if steps is not None:
            steps[self.name] = round(steps.get(self.name, 0) + (time.time() - self.t) * 1000, 1)


jobs = {}                 # id -> job dict
job_order = []            # ids, oldest first
work = queue.Queue()
# 모션 만들기's jobs: a queue and a worker of their own (create_worker), as asking the AI may take minutes (claude -p up
# to 15) and the other tabs' jobs (a generation, the items the acting or a pose needs) must not wait behind it
create_work = queue.Queue()
# 의상 대응's (outfits_worker): it draws in Chromes for a while, and neither the AI nor a generation waits behind it
outfits_work = queue.Queue()
lock = threading.Lock()

store_info_lock = threading.Lock()
_store_info_cache = {"mtime": None, "data": None}
sets_lock = threading.Lock()


# ---------------------------------------------------------------- saved sets: sets/<id>.json
def clean_set(set_id, body):
    """A saved set as it is kept in sets/<id>.json; ValueError when it is not one."""
    if not isinstance(set_id, str) or not SET_ID.fullmatch(set_id):
        raise ValueError("set id: letters, digits, - and _ only (at most 64)")
    if not isinstance(body, dict):
        raise ValueError("a set must be a JSON object")
    selection = body.get("selection")
    if not isinstance(selection, dict) or not all(
            isinstance(k, str) and len(k) <= 64 and (v is None or (isinstance(v, str) and len(v) <= 128))
            for k, v in selection.items()):
        raise ValueError("selection must be {slot: item id or null}")
    created = body.get("createdAt")
    if not isinstance(created, (int, float)) or isinstance(created, bool):
        created = int(time.time() * 1000)
    return {"id": set_id, "name": str(body.get("name") or "").strip()[:40] or "세트", "createdAt": created,
            "catalogVersion": str(body.get("catalogVersion") or "")[:32], "selection": selection}


def list_sets():
    """Every readable set in sets/, oldest first (a broken file is skipped)."""
    out = []
    for path in SETS_DIR.glob("*.json") if SETS_DIR.exists() else []:
        try:
            out.append(clean_set(path.stem, json.loads(path.read_text())))
        except (OSError, ValueError):  # json.JSONDecodeError is a ValueError
            continue
    return sorted(out, key=lambda s: (s["createdAt"], s["id"]))


def save_set(set_id, body):
    data = clean_set(set_id, body)
    with sets_lock:
        SETS_DIR.mkdir(parents=True, exist_ok=True)
        tmp = SETS_DIR / f".{set_id}.json.tmp"
        tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
        tmp.replace(SETS_DIR / f"{set_id}.json")
    return data


def delete_set(set_id):
    if not isinstance(set_id, str) or not SET_ID.fullmatch(set_id):
        raise ValueError("set id: letters, digits, - and _ only (at most 64)")
    with sets_lock:
        path = SETS_DIR / f"{set_id}.json"
        if not path.exists():
            return False
        path.unlink()
        return True


# ---------------------------------------------------------------- 내보내기: a motion saved as a Lottie
EXPORT_FOLDER = re.compile(r"\d{4}-\d{2}-\d{2}_\d{2,3}")  # 2026-11-10_01: a day's exports numbered


def export_denied():
    """What an export the Mac does not let the studio write answers (a PermissionError: the app's exports are in
    ~/Documents, which macOS has the user allow, EPERM till then): what to turn on and where. The folder only is named."""
    return (f"내보내기 폴더({OUTPUT_DIR})에 쓸 수 없습니다. 시스템 설정 → 개인정보 보호 및 보안 → 파일 및 폴더에서 "
            f"Avatar Studio v2의 '문서 폴더'를 켜 주세요.")


def make_output_dir():
    """OUTPUT_DIR made if it is not there. ValueError, Korean: export_denied for a folder the Mac does not let the studio
    make, the reason for another failure (a full disk)."""
    try:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    except PermissionError:
        raise ValueError(export_denied()) from None
    except OSError as e:
        raise ValueError(f"내보내기 폴더({OUTPUT_DIR})를 만들지 못했습니다: {e.strerror or e}") from None


def export_folder(folder=None, today=None):
    """The output/ folder a 내보내기 writes into: the one named (an earlier motion of the same 내보내기 made it; it
    must be one of these names and be there), else a new one, today's date and the day's next number (_01, _02...).
    ValueError for a name that is not one, and for a folder that cannot be made (make_output_dir's)."""
    if folder is not None:
        if not isinstance(folder, str) or not EXPORT_FOLDER.fullmatch(folder) or not (OUTPUT_DIR / folder).is_dir():
            raise ValueError("folder: 이번 내보내기에서 먼저 만든 폴더(YYYY-MM-DD_NN)가 아닙니다")
        return folder
    day = (today or datetime.date.today()).isoformat()
    make_output_dir()
    for n in range(1, 1000):
        name = f"{day}_{n:02d}"
        try:
            (OUTPUT_DIR / name).mkdir()  # (made, not checked: two 내보내기 at once take two numbers)
            return name
        except FileExistsError:
            continue
        except PermissionError:
            raise ValueError(export_denied()) from None
        except OSError as e:
            raise ValueError(f"내보내기 폴더({OUTPUT_DIR / name})를 만들지 못했습니다: {e.strerror or e}") from None
    raise ValueError(f"{day}: 오늘 내보내기 폴더가 너무 많습니다")


def export_body(body):
    """(motion, Lottie) of the body of an export (a Lottie file's or a GIF's), ValueError for one that has a name that is
    no file name or a Lottie that is none."""
    if not isinstance(body, dict):
        raise ValueError("JSON object expected")
    motion, data = body.get("motion"), body.get("lottie")
    if not isinstance(motion, str) or not MOTION_NAME.fullmatch(motion):
        raise ValueError("motion: letters, digits, - and _ only (at most 64)")
    if not isinstance(data, dict) or not isinstance(data.get("layers"), list) or not data["layers"] \
            or not all(isinstance(data.get(k), (int, float)) for k in ("fr", "op", "w", "h")):
        raise ValueError("lottie: a Lottie animation (fr, op, w, h and its layers) expected")
    return motion, data


def export_lottie(body):
    """A motion as the page plays it, written to output/<YYYY-MM-DD_NN>/<motion>.json: the first motion of a 내보내기 makes
    the folder (export_folder), the rest of it name that folder."""
    motion, data = export_body(body)
    off = lottie_compat.problems(data)  # (what iOS / Android would play otherwise: not written)
    if off:
        raise ValueError("iOS·Android에서 다르게 재생될 부분이 있어 저장하지 않았습니다: " + "; ".join(off))
    lottie = {**data, "nm": motion}
    return write_lottie(motion, lottie, body.get("folder"))


def write_lottie(motion, lottie, folder=None):
    """The Lottie written to output/<folder>/<motion>.json (no folder: the day's next one, export_folder) -> {"path",
    "folder", "folderName", "bytes"}."""
    made = folder is None
    folder = export_folder(folder)
    out = OUTPUT_DIR / folder
    text = json.dumps(lottie, ensure_ascii=False, separators=(",", ":"))
    tmp = out / f".{motion}.json.tmp"
    try:
        tmp.write_text(text)
        tmp.replace(out / f"{motion}.json")
    except OSError as e:  # (no half file, and no empty dated folder of a 내보내기 that wrote nothing)
        tmp.unlink(missing_ok=True)
        if made:
            try:
                out.rmdir()  # (only when empty)
            except OSError:
                pass
        raise ValueError(export_denied() if isinstance(e, PermissionError)
                         else f"{motion}.json을 {OUTPUT_DIR.name}/{folder}에 쓰지 못했습니다") from None
    return {"path": f"{OUTPUT_DIR.name}/{folder}/{motion}.json", "folder": f"{OUTPUT_DIR.name}/{folder}",
            "folderName": folder, "bytes": len(text.encode())}


rig_test_state, rig_test_lock = {"rigs": {}, "head_box": None}, threading.Lock()
RIG_TEST_KEPT = Path(os.environ.get("AVATAR_RIG_TEST_KEPT_DIR") or app_paths.data_path("build", "rig_test_kept"))
RIG_TEST_KEPT_MAX = 600  # an avatar in a motion each, some 150 KB: ten avatars in every motion (the least used go first)
# (the code this server runs, not what is saved while it does)
RIG_TEST_CODE = hashlib.sha256(b"".join(p.read_bytes() for p in sorted((ROOT / "pipeline").glob("*.py")))).hexdigest()


def rig_test_kept(folder, selection, motion, drafts=None):
    """The file an avatar's drawing in a motion is kept in: named by all it is made of (the code, the catalog, the items'
    and the hair's moves, the fixes), so one made before any of it changed is not found."""
    made_of = [folder / "catalog.json", folder / "art.json", accessories.ACCESSORY_PARTS, hair_motion.HAIR_MOTION,
               *(ROOT / "catalog" / f"{n}.json" for n in ("fixes", "joint_rules", "special_limbs")), ROOT / "rig_overrides.json"]
    parts = [RIG_TEST_CODE, str(folder), *(hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else "" for p in made_of),
             json.dumps(selection, sort_keys=True), motion, json.dumps(drafts or {}, sort_keys=True)]
    return RIG_TEST_KEPT / f"{hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:32]}.json"


def keep_rig_test(path, got):
    """Kept for the next time the studio starts; a disk that is full or not to be written only costs the drawing again."""
    try:
        RIG_TEST_KEPT.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(got, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
        for old in sorted(RIG_TEST_KEPT.glob("*.json"), key=lambda p: p.stat().st_mtime)[:-RIG_TEST_KEPT_MAX]:
            old.unlink()
    except OSError:
        pass


def rig_test_avatar(body):
    """POST /api/rig-test/avatar {"selection", "motion": a motion's name, or a face steered (motion_v2.clean_face)} -> parts_v2_avatar.avatar, from build/rig_test_kept once made."""
    if not isinstance(body, dict):
        raise ValueError("요청은 JSON 객체여야 합니다")
    selection, name = clean_draft_selection(body.get("selection")), body.get("motion")
    made = motion_v2.clean_face(name) if isinstance(name, dict) else None  # (a face a motion made by words steers itself)
    if made:
        name = json.dumps(made, sort_keys=True)
    if not isinstance(name, str):
        raise ValueError("motion: 모르는 모션입니다")
    import parts_v2_avatar
    catalog, selection, drafts = outfit_drafts.worn(Catalog(), selection)  # (a 시안's "hair901@2": its base, drawn by it)
    with rig_test_lock:
        kept = rig_test_kept(catalog.dir, selection, name, drafts)
        try:
            got = json.loads(kept.read_text(encoding="utf-8"))
            os.utime(kept)
            return got
        except (OSError, ValueError):  # (none yet, or cut short: made anew)
            pass
        motions = catalog_rig.all_motions()  # (after: some 0.1 s, most of what a kept one took)
        motion = parts_v2_avatar.made_face(made, motions) if made else motions.get(name)
        if motion is None:
            raise ValueError("motion: 모르는 모션입니다")
        if rig_test_state["head_box"] is None:
            rig_test_state["head_box"] = catalog_rig.reference_head_box(catalog)
        got = parts_v2_avatar.avatar(catalog, selection, motion, rig_test_state["head_box"], rig_test_state["rigs"],
                                     parts_v2_avatar.made_wind(made, motion.frames) if made else None, drafts)
        if rig_test_kept(catalog.dir, selection, name, drafts) == kept:  # (settings saved meanwhile: not known which it was made with)
            keep_rig_test(kept, got)
        return got


def export_rig_test(body):
    """POST /api/rig-test/export {"motion", "frames"}: a motion of the 리깅 테스트 page (파츠 v2), each frame as the
    page draws it, made one Lottie (parts_v2_lottie) and written as v2_<motion>.json -> as write_lottie. It carries no
    marker: the studio's own motions are v1's, and one of the same name is not what is drawn here."""
    if not isinstance(body, dict):
        raise ValueError("JSON object expected")
    motion, frames = body.get("motion"), body.get("frames")
    if not isinstance(motion, str) or not MOTION_NAME.fullmatch(f"v2_{motion}"):
        raise ValueError("motion: letters, digits, - and _ only (at most 61)")
    if not isinstance(frames, list) or not 2 <= len(frames) <= RIG_TEST_FRAMES \
            or not all(isinstance(f, str) for f in frames):
        raise ValueError(f"frames: 2 to {RIG_TEST_FRAMES} of them expected")
    if any("data-ahead" in f for f in frames):  # (motion_effects.ahead)
        raise ValueError("빛나거나 손 · 눈 · 입에 붙거나 그라데이션이 있거나 일렁이거나 계속 나오거나 「몸 뒤」 · 「얼굴 위」에 놓은 효과는 Lottie로 저장할 수 없습니다")
    import parts_v2_lottie
    lottie = parts_v2_lottie.build(frames, f"v2_{motion}", Catalog().bindings)
    off = lottie_compat.problems(lottie)
    if off:
        raise ValueError("iOS·Android에서 다르게 재생될 부분이 있어 저장하지 않았습니다: " + "; ".join(off))
    return write_lottie(f"v2_{motion}", lottie)


def export_rig_test_data(body):
    """POST /api/rig-test/export-data {"motion", "data"}: the same motion as the engine's worn body (the page's motionData:
    the body's drawing a frame, where the head goes; parts_v2_body), written as v2_<motion>_data.json -> as write_lottie."""
    motion, data = (body.get("motion"), body.get("data")) if isinstance(body, dict) else (None, None)
    if not isinstance(motion, str) or not MOTION_NAME.fullmatch(f"v2_{motion}_data"):
        raise ValueError("motion: letters, digits, - and _ only (at most 56)")
    import parts_v2_body
    return write_lottie(f"v2_{motion}_data", parts_v2_body.build(data))


# ---------------------------------------------------------------- 내보내기: a motion saved as a GIF to share
GIF_BACKGROUND = (255, 255, 255)  # what the avatar is laid on: the preview's own background (.frame in viewer.html, #fff); a GIF has no see-through
GIF_MAX_WIDTH = 400   # px: a wider canvas is scaled down to this (aspect kept), a GIF to share being small
GIF_MAX_FRAMES = 300  # the maker's longest motion has 120
GIF_MAX_FPS = 50      # a GIF's delay is whole 1/100 s: above this a frame gets 1/100 s, which a browser plays as 1/10
GIF_MAX_SIDE = 4096   # px of the Lottie's canvas (it is drawn at that size before it is scaled)
GIF_NOT_DRAWN = "Lottie를 그리지 못했습니다"  # what the page is told when drawing fails (the cause is in the server's log)


def gif_delays(frames, fr):
    """The delay of each of `frames` frames at `fr` a second, in ms. A GIF counts in whole 1/100 s, so the frame ends are
    rounded to them and the delays are the differences (30 fps runs 30 30 40 ms...): every frame at 1/100 s rounded
    would run 10 % fast at 30 fps."""
    ends = [round(100 * i / fr) for i in range(frames + 1)]
    return [10 * (ends[i + 1] - ends[i]) for i in range(frames)]


def gif_frames(data):
    """Every frame of the Lottie, 0 .. op-1, as the GIF shows it: drawn by rlottie at the Lottie's canvas, laid on
    GIF_BACKGROUND, scaled to GIF_MAX_WIDTH if wider (LANCZOS), each with a palette of its own (Pillow's adaptive one).
    ValueError, in Korean, for a Lottie that cannot be a GIF."""
    ip, op, fr = data.get("ip", 0), data["op"], data["fr"]
    if not isinstance(ip, (int, float)) or not 0 < fr <= GIF_MAX_FPS \
            or not all(isinstance(data[k], (int, float)) and 0 < data[k] <= GIF_MAX_SIDE for k in ("w", "h")):
        raise ValueError(f"lottie: GIF로 만들 수 없는 Lottie입니다 (초당 {GIF_MAX_FPS}프레임, 캔버스 {GIF_MAX_SIDE}px까지)")
    if not 1 <= op - ip < GIF_MAX_FRAMES + 0.5:  # (rounds to 1..GIF_MAX_FRAMES; a number that is none, NaN or infinite fails it too)
        raise ValueError(f"lottie: GIF는 1~{GIF_MAX_FRAMES}프레임까지 만들 수 있습니다 (이 모션은 {op - ip:g}프레임)")
    frames = round(op - ip)
    try:
        from PIL import Image, ImageChops
        from rlottie_python import LottieAnimation
    except ImportError:
        raise ValueError("GIF를 그리는 도구(rlottie_python, Pillow)가 설치되어 있지 않습니다") from None
    try:
        animation = LottieAnimation.from_data(json.dumps(data, separators=(",", ":")))
    except Exception:  # noqa: BLE001 - what the page is told is below: the trace goes to the server's log only
        traceback.print_exc()
        raise ValueError(GIF_NOT_DRAWN) from None
    if not animation.animation_p:  # (a Lottie rlottie cannot read gives no error, only an empty picture: nothing to trace)
        raise ValueError(GIF_NOT_DRAWN)
    try:
        out = []
        for n in range(frames):
            drawn = animation.render_pillow_frame(frame_num=n)  # (premultiplied: its colours are as strong as their alpha lets them be)
            r, g, b, alpha = drawn.split()
            behind = Image.new("RGB", drawn.size, GIF_BACKGROUND)
            see_through = ImageChops.invert(alpha)
            flat = ImageChops.add(Image.merge("RGB", (r, g, b)),
                                  ImageChops.multiply(behind, Image.merge("RGB", (see_through,) * 3)))
            if flat.width > GIF_MAX_WIDTH:
                flat = flat.resize((GIF_MAX_WIDTH, max(1, round(flat.height * GIF_MAX_WIDTH / flat.width))), Image.LANCZOS)
            out.append(flat.convert("P", palette=Image.Palette.ADAPTIVE))
    except Exception:  # noqa: BLE001 - not a thing the designer can fix: no trace or path for the page, the trace in the log
        traceback.print_exc()
        raise ValueError(GIF_NOT_DRAWN) from None
    return out


def export_gif(body):
    """A motion as the page plays it, written as an animated GIF to output/<YYYY-MM-DD_NN>/<motion>.gif
    (the folder as export_lottie makes it): every frame of the Lottie at its frame rate, looping for ever, on
    GIF_BACKGROUND. It is only to share and to look at: it carries no motion, so the studio cannot take it in again. The
    Lottie is what the page sent for export_lottie, but need not be what iOS / Android play (lottie_compat is not asked).
    -> {"path", "folder", "folderName", "bytes", "frames"}."""
    motion, data = export_body(body)
    folder = None if body.get("folder") is None else export_folder(body["folder"])  # (a folder that is none is refused before any frame is drawn)
    drawn = gif_frames(data)  # (before a new folder is made: a Lottie that cannot be drawn leaves no empty one)
    return write_gif(motion, drawn, data["fr"], folder)


def export_rig_test_gif(body):
    """POST /api/rig-test/export-gif {"motion", "pictures"}: a motion of the 리깅 테스트 page, each frame a PNG in base64 as
    the browser drew it (so the effects a Lottie cannot hold are in it), written as v2_<motion>.gif -> as write_gif."""
    motion, pictures = (body.get("motion"), body.get("pictures")) if isinstance(body, dict) else (None, None)
    if not isinstance(motion, str) or not MOTION_NAME.fullmatch(f"v2_{motion}"):
        raise ValueError("motion: letters, digits, - and _ only (at most 61)")
    if not isinstance(pictures, list) or not 2 <= len(pictures) <= RIG_TEST_FRAMES or not all(isinstance(p, str) for p in pictures):
        raise ValueError(f"pictures: 2 to {RIG_TEST_FRAMES} of them expected")
    from PIL import Image
    drawn = []
    for p in pictures:
        try:
            with Image.open(io.BytesIO(base64.b64decode(p, validate=True)), formats=["PNG"]) as im:
                if im.width > GIF_MAX_WIDTH or im.height > GIF_MAX_SIDE or drawn and im.size != drawn[0].size:  # (told by its head, before it is unpacked)
                    raise ValueError
                drawn.append(im.convert("RGB").convert("P", palette=Image.Palette.ADAPTIVE))
        except (ValueError, OSError, SyntaxError):  # (what Pillow says of a broken PNG)
            raise ValueError("pictures: 같은 크기의 PNG 그림이 아닙니다") from None
    return write_gif(f"v2_{motion}", drawn, RIG_TEST_FPS)


def write_gif(motion, drawn, fr, folder=None):
    """The frames (palette pictures) as output/<folder>/<motion>.gif, `fr` a second, looping for ever (no folder: the day's
    next one, export_folder) -> {"path", "folder", "folderName", "bytes", "frames"}."""
    made = folder is None
    delays = gif_delays(len(drawn), fr)
    folder = folder or export_folder()
    out = OUTPUT_DIR / folder
    tmp = out / f".{motion}.gif.tmp"
    try:
        drawn[0].save(tmp, format="GIF", save_all=True, append_images=drawn[1:], loop=0, optimize=True,
                      duration=delays if len(delays) > 1 else delays[0])
        size = tmp.stat().st_size
        tmp.replace(out / f"{motion}.gif")
    except (OSError, ValueError) as e:  # (no half file, and no empty dated folder of a 내보내기 that wrote nothing)
        tmp.unlink(missing_ok=True)
        if made:
            try:
                out.rmdir()  # (only when empty)
            except OSError:
                pass
        raise ValueError(export_denied() if isinstance(e, PermissionError)
                         else f"{motion}.gif를 {OUTPUT_DIR.name}/{folder}에 쓰지 못했습니다") from None
    return {"path": f"{OUTPUT_DIR.name}/{folder}/{motion}.gif", "folder": f"{OUTPUT_DIR.name}/{folder}",
            "folderName": folder, "bytes": size, "frames": len(drawn)}


# ---------------------------------------------------------------- 작업 내보내기: the designer's work in one zip
WORK_FORMAT = 6  # what a work zip holds: raised when an older studio or app could no longer read it right (none said: from before there was one; 2: a motion's own face and effects; 3: effects that bend and stream; 4: effects behind the body, over the face and of gradients; 5: effects of light, and on a hand, an eye or the mouth; 6: a 시안's base, its layers, and 시안 of hair and accessories)
WORK_ZIP = re.compile(r"(?:work|memo)-\d{4}-\d{2}-\d{2}_\d{2,3}\.zip")  # work-2026-11-24_01.zip: a day's work exports numbered; memo-...: the memos alone


def repository_commit():
    """The repository's short commit hash; "" when it has none to say: the app has no .git (a git above its folder is
    not its own), and a computer may have no git program."""
    if not (ROOT / ".git").exists():
        return ""
    try:
        done = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def work_files(version):
    """[(name in the zip, file)] of the designer's work kept as files, in the zip's order: the item settings of the
    catalog version folder `version` (None: no version in use), the checks hidden as no problem, the motions made
    (user_motions/v2/: the trash is a folder of its own), the sets and the 작업 내역 (history/: the items' versions). Nothing here
    can hold the API key. A motion's, a set's or a record's file that is a symbolic link is left out (it may point at any
    file, .env.local among them)."""
    found = []
    if version is not None:
        found += [(f"catalog/{name}", version / name) for name in (*catalog_store.SETTINGS, catalog_store.REVIEWED)]
    found.append(("settings/check_ignores.json", check_all.IGNORES))
    folders = [("user_motions/v2", motion_v2.folder(), motion_v2.NAME),
               ("sets", SETS_DIR, None), ("history/items", ITEM_DRAFTS_DIR, DRAFT_ID)]
    found += [(f"{name}/{path.name}", path) for name, folder, named in folders for path in sorted(folder.glob("*.json"))
              if (named is None or named.fullmatch(path.stem)) and not path.is_symlink()]
    return [(name, path) for name, path in found if path.is_file()]


def outfit_values_all():
    """{kind: {item: value}} of the outfits' values: the app's own file as it is (null: back to the bundle's), from a
    checkout git's files whole."""
    if app_paths.in_app_data():
        return json_object(outfits_file())
    return {kind: got for kind, path in (("top_fits", TOP_FITS), ("hip_widths", HIP_WIDTHS), ("item_rules", ITEM_RULES_V2),
                                         ("part_overrides", PART_OVERRIDES)) if (got := json_object(path))}


def version_number(version):
    """The catalog version (meta.json's "version", as the master catalog names it) of a version folder; "" when unknown."""
    try:
        number = json.loads((version / "meta.json").read_text(encoding="utf-8")).get("version")
    except (OSError, ValueError, AttributeError):
        number = None
    return number if isinstance(number, str) else ""


def work_zip_file(today=None, kind="work"):
    """(name, the file open for writing) of the day's next work zip: <kind>-<YYYY-MM-DD>_01.zip, _02... Created, not
    checked for (export_folder's rule): two exports at once take two numbers. ValueError, Korean, when the day has 999,
    and for a folder the zip cannot be made in (export_denied when the Mac does not let the studio write there)."""
    day = (today or datetime.date.today()).isoformat()
    make_output_dir()
    for n in range(1, 1000):
        name = f"{kind}-{day}_{n:02d}.zip"
        try:
            return name, open(OUTPUT_DIR / name, "xb")
        except FileExistsError:
            continue
        except PermissionError:
            raise ValueError(export_denied()) from None
        except OSError:
            raise ValueError(f"{name}을(를) {OUTPUT_DIR.name}에 쓰지 못했습니다") from None
    raise ValueError(f"{day}: 오늘 작업 내보내기가 너무 많습니다")


def work_version():
    """The catalog version folder in use whose item settings the work holds; None for none (a folder that is no loaded
    version, as the tests' own catalog: there is none to name)."""
    version = catalog_store.active()
    return version if version is not None and catalog_store.is_version(version) else None


def export_work(today=None, only_memos=False):
    """POST /api/export/work {} or {"only": "memos"} (「메모 내보내기」: the memos alone, in memo-<YYYY-MM-DD_NN>.zip): all of the designer's work and settings (work_files, the outfits' values, the memos, the
    drawings uploaded) in OUTPUT_DIR/work-<YYYY-MM-DD_NN>.zip with a manifest.json that says which app (APP_VERSION, else the
    repository's commit), when, which catalog version and what files.
    -> {"path": "<OUTPUT_DIR's name>/work-<YYYY-MM-DD_NN>.zip", "files": [the names in the zip]}. Every file is read before
    the zip is made, and one that cannot be written leaves no zip: ValueError, Korean, for any."""
    version = work_version()
    contents = memos.for_zip()
    if only_memos and not contents:
        raise ValueError("내보낼 메모가 없습니다")
    for name, path in [] if only_memos else work_files(version):
        try:
            contents[name] = path.read_bytes()
        except FileNotFoundError:  # (taken away since the list was made: no longer part of the work)
            continue
        except OSError:
            raise ValueError(f"{name}을(를) 읽지 못했습니다") from None
    if not only_memos:
        outfits = outfit_values_all()
        if outfits:
            contents["outfits/outfit_values.json"] = json.dumps(outfits, indent=1, ensure_ascii=False).encode()
        contents.update(outfit_drafts.for_zip())
        contents.update(motion_v2.works_for_zip())
    catalog = None if version is None else {"name": version.name, "version": version_number(version)}
    names = ["manifest.json", *contents]
    manifest = {"app": os.environ.get("APP_VERSION") or repository_commit(),
                "made": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "catalog": catalog,
                "files": names, "format": WORK_FORMAT}
    zip_name, out = work_zip_file(today, "memo" if only_memos else "work")
    try:
        with out, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("manifest.json", json.dumps(manifest, indent=1, ensure_ascii=False) + "\n")
            for name, data in contents.items():
                z.writestr(name, data)
    except OSError as e:
        (OUTPUT_DIR / zip_name).unlink(missing_ok=True)  # (no half zip)
        raise ValueError(export_denied() if isinstance(e, PermissionError)
                         else f"{zip_name}을(를) {OUTPUT_DIR.name}에 쓰지 못했습니다") from None
    return {"path": f"{OUTPUT_DIR.name}/{zip_name}", "files": names}


# ---------------------------------------------------------------- 작업 불러오기: a work zip taken in, all of it
# The zip 작업 내보내기 wrote (on this Mac or another), sent by the page as base64 in JSON. Asked first (check): what is in
# it and how each piece stands against this studio's; then taken (apply), all of it at once: this studio's work as it was
# goes to a work zip of its own first, what is new comes in, what both have takes the zip's, and what only this studio has
# stays. A motion or a draft replaced also goes to its trash; a motion being made (작업 내역) never takes the place of mine,
# it comes in beside it. Item settings and motions being made come in only when the zip was made on the catalog version in
# use (they fit, or were looked at on, the drawings of that version). A zip of a later WORK_FORMAT is refused. A piece that cannot be taken (an item the catalog has
# not got, a motion this studio cannot read) is left out with its reason; a zip that is none, or a file in it that is not
# JSON, refuses it all, nothing written.
WORK_IMPORT_ZIP_MAX = 32 << 20     # the zip itself
WORK_IMPORT_BODY_MAX = 44 << 20    # {"zip": its base64}
WORK_IMPORT_FILES_MAX = 2000       # files in it
WORK_IMPORT_FILE_MAX = 16 << 20    # one file unpacked (a motion: USER_MOTION_BODY_MAX)
WORK_IMPORT_TOTAL_MAX = 128 << 20  # all unpacked
WORK_GROUPS = {"accessory": "악세사리·바디템 움직임 설정", "hair": "헤어 움직임 설정", "outfit": "의상 조정 · 조각 수정",
               "motion": "내가 만든 모션", "making": "만들던 모션", "set": "세트", "draft": "올린 SVG 시안", "memo": "메모",
               "kept": "모션 점검에서 괜찮다고 한 것", "ignore": "문제 아님으로 숨긴 점검", "history": "작업 내역"}
WORK_NOT_ZIP = "작업 zip이 아닙니다. 「작업 내보내기」로 만든 work-날짜_번호.zip을 골라 주세요"

WORK_LATER = "더 새로운 버전의 스튜디오나 앱에서 만든 파일입니다. 스튜디오(앱)를 업데이트한 뒤 다시 불러오세요"


def work_zip_of(body):
    """The zip's bytes of a check's or an apply's body ({"zip": base64}); ValueError (Korean) otherwise."""
    data = body.get("zip") if isinstance(body, dict) else None
    if not isinstance(data, str) or not data:
        raise ValueError("zip: 작업 zip 파일(base64)이 없습니다")
    try:
        raw = base64.b64decode(data, validate=True)
    except (ValueError, binascii.Error):
        raise ValueError(WORK_NOT_ZIP) from None
    if len(raw) > WORK_IMPORT_ZIP_MAX:
        raise ValueError(f"작업 zip이 너무 큽니다 ({WORK_IMPORT_ZIP_MAX >> 20} MB까지)")
    return raw


def read_work_zip(raw):
    """What a work zip holds: {"manifest", "accessory", "hair", "outfits" (dicts or None), "reviewed" (["slot/item"]),
    "motions" ({name: record}), "making" ({id: a motion's work}), "sets" ({id: record}), "drafts" ({key: {file: value}}), "history" ({"items/<id>": record}),
    "ignores" (a dict or None), "skipped" (names in it that are no part of a work, 파츠 v1's motions and their settings among them)}. Only the
    names 작업 내보내기 writes are read (no path is ever made of a name); ValueError (Korean) for a file that is no zip
    of a work, one too big, and a file in it that is not JSON."""
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
    except (zipfile.BadZipFile, ValueError):
        raise ValueError(WORK_NOT_ZIP) from None
    with z:
        infos = [i for i in z.infolist() if not i.is_dir()]
        if len(infos) > WORK_IMPORT_FILES_MAX:
            raise ValueError(f"작업 zip에 파일이 너무 많습니다 ({WORK_IMPORT_FILES_MAX}개까지)")
        if sum(i.file_size for i in infos) > WORK_IMPORT_TOTAL_MAX:
            raise ValueError(f"작업 zip을 풀면 너무 큽니다 ({WORK_IMPORT_TOTAL_MAX >> 20} MB까지)")

        def read(info):
            if info.file_size > WORK_IMPORT_FILE_MAX:
                raise ValueError(f"{info.filename[:80]}: 파일이 너무 큽니다 ({WORK_IMPORT_FILE_MAX >> 20} MB까지)")
            try:
                with z.open(info) as f:
                    data = f.read(WORK_IMPORT_FILE_MAX + 1)  # (the size the zip says is not trusted)
            except (zipfile.BadZipFile, OSError, RuntimeError, ValueError, EOFError):
                raise ValueError(f"{info.filename[:80]}을(를) 풀지 못했습니다") from None
            if len(data) > WORK_IMPORT_FILE_MAX:
                raise ValueError(f"{info.filename[:80]}: 파일이 너무 큽니다 ({WORK_IMPORT_FILE_MAX >> 20} MB까지)")
            try:
                return data.decode("utf-8") if info.filename.endswith(".svg") else json.loads(data.decode("utf-8"))
            except (UnicodeDecodeError, ValueError, RecursionError):
                raise ValueError(f"{info.filename[:80]}이(가) {'SVG' if info.filename.endswith('.svg') else 'JSON'}이 아닙니다") from None

        work = {"ignores": None, "drafts": {}, "history": {}, "manifest": None, "accessory": None, "hair": None, "outfits": None, "reviewed": [], "motions": {}, "making": {},
                "sets": {}, "memos": [], "kept": [], "skipped": []}
        single = {"manifest.json": "manifest", "catalog/accessory_parts.json": "accessory",
                  "catalog/hair_motion.json": "hair", "outfits/outfit_values.json": "outfits",
                  "settings/check_ignores.json": "ignores"}
        for info in infos:
            name = info.filename
            folder, _, file = name.partition("/")
            stem = file[:-5] if file.endswith(".json") else None
            if name in single:
                work[single[name]] = read(info)
                made_as = work["manifest"].get("format", 0) if isinstance(work["manifest"], dict) else 0
                if type(made_as) is not int or made_as > WORK_FORMAT:
                    raise ValueError(WORK_LATER)
            elif name == f"catalog/{catalog_store.REVIEWED}":
                items = read(info)
                items = items.get("items") if isinstance(items, dict) else None
                work["reviewed"] = [i for i in items if isinstance(i, str)] if isinstance(items, list) else []
            elif folder == "user_motions" and stem and stem.startswith("v2/") and motion_v2.NAME.fullmatch(stem[3:]):
                work["motions"][stem[3:]] = read(info)
            elif folder == "user_motions" and stem and stem.startswith("works/") and motion_v2.WORK_ID.fullmatch(stem[6:]):
                work["making"][stem[6:]] = read(info)
            elif name in ("memos/memos.json", "memos/kept.json"):
                got = read(info)
                work[name[6:-5]] = got if isinstance(got, list) else []
            elif name == "memos/메모.md":
                pass  # (the same, to read)
            elif folder == "sets" and stem and SET_ID.fullmatch(stem):
                work["sets"][stem] = read(info)
            elif draft := outfit_drafts.WORK_FILE.fullmatch(name):
                work["drafts"].setdefault(draft[1], {})[draft[2]] = read(info)
            elif folder == "history" and stem and WORK_HISTORY.fullmatch(stem):
                work["history"][stem] = read(info)
            else:
                work["skipped"].append(name[:120])
    if not isinstance(work["manifest"], dict):
        raise ValueError(WORK_NOT_ZIP)
    for key in ("accessory", "hair", "outfits", "ignores"):
        if work[key] is not None and not isinstance(work[key], dict):
            raise ValueError(f"{key}: 설정 파일이 JSON 객체가 아닙니다")
    return work


def work_entry(group, key, name, state, note=""):
    """One piece of a work: its group (WORK_GROUPS), its key, its name, and its state: "new" (this studio has none), "same"
    (this studio has it as it is), "differs" (both have it, not the same: the zip's takes its place), "copy" (a motion or a
    set whose file here cannot be read: comes in under another name) or "skip" (cannot be taken: the note says why)."""
    return {"group": group, "key": key, "name": name, "state": state, "note": note}


WORK_HISTORY = re.compile(r"items/[0-9a-f]{12}")


def clean_history(key, record):
    """An item's version of a work zip's 작업 내역 as this studio keeps it; ValueError otherwise."""
    try:
        if record["id"] == key.partition("/")[2] and 0 <= record["created"] < 1 << 33 and isinstance(record["request"], str) \
                and record["slot"] in ITEM_SLOT_LABELS and record["kind"] in ITEM_DRAFT_KINDS and isinstance(record["plan"], dict) \
                and isinstance(record["item"], str) and re.fullmatch(r"[A-Za-z0-9_]{1,64}", record["item"]):
            return record
    except (KeyError, TypeError):
        pass
    raise ValueError("작업 내역을 읽을 수 없습니다")


def clean_ignores(got):
    """{issue id: entry} of a work zip's hidden checks that read as set_ignored writes them (the rest left out)."""
    text = lambda v, most: isinstance(v, str) and len(v) <= most  # noqa: E731
    case = lambda v: text(v, 400) and v.count("|") >= 3  # noqa: E731 (check_all.write_checklist splits it)
    out = {}
    for fid, e in got.items():
        if not text(fid, 400) or not isinstance(e, dict) or type(e.get("at")) is not int or not 0 <= e["at"] < 1 << 33 \
                or not (case(e["case"]) if "case" in e else fid.count("|") >= 4) or not all(text(e.get(k, ""), 400) for k in ("note", "message")) \
                or not (e.get("run") is None or isinstance(e["run"], str) and SET_ID.fullmatch(e["run"])) \
                or not (isinstance(e.get("cases", []), list) and all(map(case, e.get("cases", [])))):
            continue
        out[fid] = {k: e[k] for k in ("note", "at", "run", "case", "cases", "message") if k in e}
    return out


def work_import_plan(work):
    """{"manifest", "catalog": {"zip", "current", "same"}, "entries": [work_entry], "skipped"}: a work zip's pieces
    against this studio's (work_import_check's answer, and what work_import_apply takes from)."""
    catalog = Catalog()
    manifest = work["manifest"]
    zip_catalog = manifest.get("catalog") if isinstance(manifest.get("catalog"), dict) else {}
    zip_version = zip_catalog.get("version") if isinstance(zip_catalog.get("version"), str) else ""
    active = catalog_store.active()
    current = version_number(active) if active is not None and catalog_store.is_version(active) else ""
    same_catalog = bool(zip_version) and zip_version == current
    other_catalog = (f"카탈로그 버전이 달라 불러오지 않습니다 (파일 {zip_version or '모름'}, 지금 {current or '모름'}). "
                     "파일과 같은 버전으로 바꾼 뒤 다시 불러오세요")
    entries = []

    def settings(group, got, here, slot_of, check, same):
        for item, value in (got or {}).items():
            key = f"{group}/{item}"
            if not same_catalog:
                entries.append(work_entry(group, key, item, "skip", other_catalog))
                continue
            slot = slot_of(item)
            if slot is None:
                entries.append(work_entry(group, key, item, "skip", "이 카탈로그에 없는 아이템입니다"))
                continue
            problems = check(item, value)
            if problems:
                entries.append(work_entry(group, key, item, "skip", f"설정을 읽을 수 없습니다: {problems[0][:120]}"))
                continue
            state = "new" if item not in here else "same" if same(here[item], value) else "differs"
            entries.append({**work_entry(group, key, item, state), "slot": slot})

    accessory_slot = lambda item: next((s for s in ITEM_SLOTS if catalog.item(s, item)), None)  # noqa: E731
    settings("accessory", work["accessory"], accessories.load(accessories.ACCESSORY_PARTS), accessory_slot,
             lambda item, rules: accessories.errors({item: rules}, catalog) if isinstance(rules, dict) and rules
             else ["설정이 비어 있습니다"], lambda a, b: a == b)

    def hair_check(item, value):
        try:
            hair_motion.clean_settings(value)
        except ValueError as e:
            return [str(e)]
        return []

    def hair_same(a, b):
        try:
            return hair_motion.clean_settings(a) == hair_motion.clean_settings(b)
        except ValueError:
            return False
    settings("hair", work["hair"], hair_motion.load(hair_motion.HAIR_MOTION),
             lambda item: hair_motion.HAIR_SLOT if catalog.item(hair_motion.HAIR_SLOT, item) else None,
             hair_check, hair_same)
    entries += outfit_entries(work["outfits"] or {})
    for name, record in work["motions"].items():
        key = f"motion/{name}"
        label = record.get("label") if isinstance(record, dict) and isinstance(record.get("label"), str) else ""
        shown = f"{label.strip()[:40]} ({name})" if label.strip() else name
        try:
            record = motion_v2.record_of(record, name)
        except (ValueError, TypeError) as e:
            entries.append(work_entry("motion", key, shown, "skip", f"모션을 읽을 수 없습니다: {str(e)[:120]}"))
            continue
        mine = motion_v2.mine(name)
        taken = (motion_v2.folder() / f"{name}.json").exists()
        entries.append(work_entry("motion", key, shown, "new" if not taken else "same" if mine == record else "differs" if mine else "copy"))
    for work_id, record in work["making"].items():
        key, title = f"making/{work_id}", record.get("title") or record.get("label") if isinstance(record, dict) else ""
        shown = f"{title.strip()[:40]} ({work_id})" if isinstance(title, str) and title.strip() else work_id
        if not same_catalog:
            entries.append(work_entry("making", key, shown, "skip", other_catalog))
            continue
        try:
            record = work["making"][work_id] = motion_v2.clean_work(record, work_id)
        except (ValueError, TypeError) as e:
            entries.append(work_entry("making", key, shown, "skip", f"작업을 읽을 수 없습니다: {str(e)[:120]}"))
            continue
        entries.append(work_entry("making", key, shown, motion_v2.work_against(record)[0]))
    sets_here = {s["id"]: s for s in list_sets()}
    for set_id, record in work["sets"].items():
        key = f"set/{set_id}"
        try:
            clean = clean_set(set_id, record)
        except ValueError as e:
            entries.append(work_entry("set", key, set_id, "skip", f"세트를 읽을 수 없습니다: {str(e)[:120]}"))
            continue
        here = sets_here.get(set_id)
        shown = f"{clean['name']} ({set_id})"
        if here is None and (SETS_DIR / f"{set_id}.json").exists():
            here = {}  # (a file this studio cannot read: not replaced)
        entries.append(work_entry("set", key, shown, "new" if here is None else "same" if here == clean else "differs" if here else "copy"))
    for draft, files in work["drafts"].items():
        key = f"draft/{draft}"
        try:
            files = work["drafts"][draft] = outfit_drafts.clean_files(draft, files, clean_part_pieces)
        except (ValueError, TypeError, KeyError) as e:
            entries.append(work_entry("draft", key, draft, "skip", f"시안을 읽을 수 없습니다: {str(e)[:120]}"))
            continue
        state = outfit_drafts.against(draft, files)
        entries.append(work_entry("draft", key, f"{files['draft.json']['name']} ({draft})", "skip" if state == "busy" else state,
                                  "점검이 끝난 뒤에 다시 불러오세요" if state == "busy" else ""))
    entries += [work_entry("memo", f"memo/{key}", name, state, note) for key, name, state, note, _ in memos.against(work["memos"])]
    count, fresh = memos.kept_new(work["kept"])
    if count:
        entries.append(work_entry("kept", "kept", f"모션 점검에서 괜찮다고 한 것 {count}개", "new" if fresh else "same"))
    if work["ignores"]:
        ignores, mine = clean_ignores(work["ignores"]), check_all.load_ignores()
        for state, n in (("new", sum(k not in mine for k in ignores)), ("same", sum(mine.get(k) == e for k, e in ignores.items())),
                         ("differs", sum(k in mine and mine[k] != e for k, e in ignores.items())), ("skip", len(work["ignores"]) - len(ignores))):
            if n:
                entries.append(work_entry("ignore", f"ignore/{state}", f"{n}개", state, "읽을 수 없습니다" if state == "skip" else ""))
    for name, record in work["history"].items():
        try:
            record = work["history"][name] = clean_history(name, record)
        except ValueError as e:
            entries.append(work_entry("history", f"history/{name}", name, "skip", str(e)))
            continue
        try:
            mine = json.loads((ITEM_DRAFTS_DIR / f"{name.partition('/')[2]}.json").read_text())
        except FileNotFoundError:
            mine = None
        except (OSError, ValueError):
            mine = {}
        said = record.get("request") or record.get("label") or name
        entries.append(work_entry("history", f"history/{name}", " ".join(said.split())[:40],
                                  "new" if mine is None else "same" if mine == json.loads(json.dumps(record)) else "differs"))
    return {"manifest": {"app": str(manifest.get("app") or "")[:40], "made": str(manifest.get("made") or "")[:40]},
            "catalog": {"zip": zip_version, "current": current, "same": same_catalog},
            "entries": entries, "skipped": work["skipped"][:50]}


def work_import_check(body):
    """POST /api/import/work/check {"zip": base64} -> work_import_plan's answer: nothing written."""
    return work_import_plan(read_work_zip(work_zip_of(body)))


def free_set_id(set_id):
    """set_id, or set_id-2, set_id-3, ... (the first no set has), within SET_ID's length."""
    n, candidate = 1, set_id
    while (SETS_DIR / f"{candidate}.json").exists():
        n += 1
        suffix = f"-{n}"
        candidate = set_id[:64 - len(suffix)] + suffix
    return candidate


WORK_REPLACE_UNREADABLE = "내 모션 파일을 읽지 못해 대체하지 못했습니다. 다시 불러와 주세요"


def replace_user_motions(entries, work):
    """The motions that take the place of mine (`entries`, of work_import_plan's), done before anything else is written: every
    one of mine is read again under user_motions_lock (taken away or broken since the plan: ValueError "<name>:
    WORK_REPLACE_UNREADABLE", a sentence of its own, never the file's words, and nothing written), then each goes to the
    trash for the zip's. -> [{"name", "trashId"}]."""
    names = [e["key"].split("/", 1)[1] for e in entries]
    with user_motions_lock:
        for name in names:
            if motion_v2.mine(name) is None:
                raise ValueError(f"{name}: {WORK_REPLACE_UNREADABLE}")
        try:
            return [{"name": name, "trashId": motion_v2.take_in(work["motions"][name], name, replace=True)[1]} for name in names]
        except ValueError:  # (its sentence may quote the file: not sent back)
            raise ValueError(WORK_REPLACE_UNREADABLE) from None


def work_import_apply(body):
    """POST /api/import/work {"zip": base64, "only"?: "memos" (「메모 불러오기」: the memos in it alone)} -> {"backup": the work zip this studio's work went to first (None: nothing to
    take), "added": {group: count}, "renamed": [{"group", "from", "to"}], "replaced": [{"name", "trashId"}], "job" (the items
    whose settings came in rigged again, a generate job as a save's; None for none), "plan" (work_import_plan's answer, read again now)}. All that is
    new here, differs or can only be a copy comes in; "same" and "skip" do not."""
    work = read_work_zip(work_zip_of(body))
    plan = work_import_plan(work)
    only_memos = body.get("only") == "memos"
    taken = [e for e in plan["entries"] if e["state"] in ("new", "differs", "copy") and (not only_memos or e["group"] in ("memo", "kept"))]
    saves = any(e["state"] == "differs" for e in taken) if only_memos else taken  # (memos: only when words of mine give way)
    backup = export_work(only_memos=only_memos)["path"] if saves else None  # (one that cannot be written refuses it all: nothing is lost)
    # (the replacements first: the one step that may find this studio changed since the plan, so it fails before any
    # other piece is written)
    replace = {e["key"] for e in taken if e["group"] == "motion" and e["state"] == "differs"}
    replaced = replace_user_motions([e for e in taken if e["key"] in replace], work)
    added, renamed, items = {g: 0 for g in WORK_GROUPS}, [], []
    reviewed = set(work["reviewed"])
    picked = lambda group: [e for e in taken if e["group"] == group]  # noqa: E731
    if picked("accessory") or picked("hair"):
        with item_motion_lock:
            if picked("accessory"):
                config = accessories.load(accessories.ACCESSORY_PARTS)
                for e in picked("accessory"):
                    config[e["name"]] = work["accessory"][e["name"]]
                with rig_test_lock:  # (as item_motion_save)
                    write_accessory_parts(config)
                    for e in picked("accessory"):
                        rig_test_state["rigs"].pop((e["slot"], e["name"]), None)
            for e in picked("hair"):
                hair_motion.save_settings(e["name"], work["hair"][e["name"]])
            for e in picked("accessory") + picked("hair"):
                key = f"{e['slot']}/{e['name']}"
                if key in reviewed:
                    mark_item_reviewed(key)
                items.append((e["slot"], e["name"]))
                added[e["group"]] += 1
    for e in picked("outfit"):
        _, kind, item = e["key"].split("/", 2)
        OUTFIT_KINDS[kind][4](item, work["outfits"][kind][item])
        added["outfit"] += 1
    for e in picked("motion"):
        name = e["key"].split("/", 1)[1]
        if e["key"] in replace:  # (done first: replace_user_motions)
            added["motion"] += 1
            continue
        got = motion_v2.take_in(work["motions"][name], name)[0]
        added["motion"] += 1
        if got != name:
            renamed.append({"group": "motion", "from": name, "to": got})
    came_as = {r["from"]: r["to"] for r in renamed}
    for e in picked("making"):
        record = work["making"][e["key"].split("/", 1)[1]]
        motion_v2.take_work(record, motion_v2.work_against(record)[1], came_as.get(record.get("name")))
        added["making"] += 1
    for e in picked("set"):
        set_id = e["key"].split("/", 1)[1]
        got = free_set_id(set_id) if e["state"] == "copy" else set_id
        save_set(got, {**work["sets"][set_id], "id": got})
        added["set"] += 1
        if got != set_id:
            renamed.append({"group": "set", "from": set_id, "to": got})
    got_memos = {f"memo/{key}": m for key, *_, m in memos.against(work["memos"])} if picked("memo") else {}
    for e in picked("memo"):
        memos.take_in(got_memos[e["key"]])
        added["memo"] += 1
    for e in picked("draft"):
        key, v = outfit_drafts.take_in(e["key"].split("/", 1)[1], work["drafts"][e["key"].split("/", 1)[1]])
        new_job([], None, False, f"시안: {work['drafts'][key]['draft.json']['name']} v{v}", "outfitdraft", inputs={"key": key, "v": v})
        added["draft"] += 1
    if picked("ignore"):
        with check_ignores_lock:
            mine, got = check_all.load_ignores(), clean_ignores(work["ignores"])
            added["ignore"] = sum(mine.get(k) != e for k, e in got.items())
            check_all.save_ignores({**mine, **got})
            check_all.write_checklist()
    for e in picked("history"):
        key = e["key"].split("/", 1)[1]
        path, record = ITEM_DRAFTS_DIR / f"{key.partition('/')[2]}.json", work["history"][key]
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(record, ensure_ascii=False))
        if "created" in record:  # (the newest are kept by the file's time: an old record comes in old)
            os.utime(tmp, (record["created"], record["created"]))
        tmp.replace(path)
        added["history"] += 1
    if picked("kept"):
        added["kept"] = len(memos.kept_new(work["kept"])[1])
        memos.take_kept(work["kept"])
    job = new_job(items, None, True, f"작업 불러오기: 아이템 {len(items)}개") if items else None
    return {"backup": backup, "added": added, "renamed": renamed, "replaced": replaced, "job": summary(job) if job else None,
            "plan": work_import_plan(work)}


# 내보내기: the exports there are, newest first (GET /api/export/recent), for 작업 ▾'s 「최근 내보낸 것」: the dated folders
# (Lottie · GIF · 아이템별 Lottie) and the work zips, each by the path POST /api/export/reveal takes
RECENT_EXPORTS = 10


def recent_exports():
    """{"exports": [{"path", "kind": "folder" | "work", "at": seconds}]}, RECENT_EXPORTS at most; none when the folder is
    not there or cannot be read."""
    found = []
    try:
        children = list(OUTPUT_DIR.iterdir()) if OUTPUT_DIR.is_dir() else []
    except OSError:
        children = []
    for child in children:
        if child.is_symlink():
            continue
        kind = "folder" if child.is_dir() and EXPORT_FOLDER.fullmatch(child.name) else \
            "work" if child.is_file() and WORK_ZIP.fullmatch(child.name) else None
        if kind is None:
            continue
        try:
            at = child.stat().st_mtime
        except OSError:
            continue
        found.append({"path": f"{OUTPUT_DIR.name}/{child.name}", "kind": kind, "at": at})
    found.sort(key=lambda e: (e["at"], e["path"]), reverse=True)
    return {"exports": found[:RECENT_EXPORTS]}


# 내보내기's notice pressed: what was exported shown in the Finder (POST /api/export/reveal). Only what the exports write:
# output/<YYYY-MM-DD_NN> (many files), a <motion>.json / .gif in it or a
# work- or memo-<YYYY-MM-DD_NN>.zip of output/ itself (작업 내보내기, 메모 내보내기)
REVEAL_FILE = re.compile(r"[A-Za-z0-9_-]{1,64}\.(json|gif)")
REVEAL_REFUSED = "path: 내보낸 파일이나 폴더(output/날짜_번호)의 경로가 아닙니다"
CAN_REVEAL = sys.platform == "darwin"  # (the Finder is the Mac's: elsewhere the notice only goes away)


def reveal_command(target):
    """The Mac's open (an argument list, no shell): a file shown selected in its folder, a folder opened."""
    return ["open", "-R", str(target)] if target.is_file() else ["open", str(target)]


def open_in_finder(target):
    """reveal_command run. With AVATAR_REVEAL_LOG set (tests) the command is added to that file as a JSON line instead and
    nothing opens. ValueError, in Korean, when it fails."""
    command = reveal_command(target)
    log = os.environ.get("AVATAR_REVEAL_LOG")
    if log:
        with open(log, "a", encoding="utf-8") as f:
            f.write(json.dumps(command, ensure_ascii=False) + "\n")
        return
    try:
        subprocess.run(command, check=True, capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        raise ValueError("Finder를 열지 못했습니다") from None


def reveal_export(body):
    """{"path": an export's "path" or "folder" as the export answered it} -> {"revealed": path}, shown in the Finder.
    ValueError, in Korean, for any other path (another folder, "..", a name no export writes), one no longer there, and
    on a computer with no Finder."""
    path = body.get("path") if isinstance(body, dict) else None
    parts = path.split("/") if isinstance(path, str) else []
    if not (len(parts) in (2, 3) and parts[0] == OUTPUT_DIR.name):
        raise ValueError(REVEAL_REFUSED)
    if len(parts) == 2 and WORK_ZIP.fullmatch(parts[1]):  # (a work zip: a file of output/ itself)
        folder = False
    elif EXPORT_FOLDER.fullmatch(parts[1]) and (len(parts) == 2 or REVEAL_FILE.fullmatch(parts[2])):
        folder = len(parts) == 2
    else:
        raise ValueError(REVEAL_REFUSED)
    target = OUTPUT_DIR.joinpath(*parts[1:])
    there = target.is_dir() if folder else target.is_file()
    if not there or not target.resolve().is_relative_to(OUTPUT_DIR.resolve()):
        raise ValueError(f"{path}이(가) 없습니다. 지워졌거나 옮겨졌습니다")
    if not CAN_REVEAL:
        raise ValueError("이 컴퓨터에서는 Finder를 열 수 없습니다")
    open_in_finder(target)
    return {"revealed": path}


# ---------------------------------------------------------------- acting: a script played on the spot
acting_lock = threading.Lock()  # one performance at a time: they share the rigs
acting_state = {"rigs": {}, "head_box": None}  # rigged with the code the server started with
MAX_LINES, MAX_TEXT = 40, 400


def clean_voice(voice):
    """A line's voice (acting.voice_plan): {"words": [{"start", "end"}], "levels": {"fps", "values"}}, or None."""
    if not isinstance(voice, dict):
        return None
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)  # noqa: E731
    out = {}
    for key in ("words", "sentences"):
        spans = voice.get(key)
        if isinstance(spans, list) and len(spans) <= 400 and all(
                isinstance(w, dict) and num(w.get("start")) and num(w.get("end")) for w in spans):
            out[key] = [{"start": float(w["start"]), "end": float(max(w["end"], w["start"]))} for w in spans]
    levels = voice.get("levels")
    if isinstance(levels, dict) and num(levels.get("fps")) and isinstance(levels.get("values"), list) \
            and len(levels["values"]) <= 20000 and all(num(v) for v in levels["values"]):
        out["levels"] = {"fps": float(levels["fps"]), "values": [max(0.0, min(1.0, float(v))) for v in levels["values"]]}
    return out or None


def clean_script(body):
    """(selection, script) of a POST /api/acting body; ValueError when it is not one."""
    selection = body.get("selection") if isinstance(body, dict) else None
    if not isinstance(selection, dict) or not all(isinstance(k, str) and (v is None or isinstance(v, str))
                                                  for k, v in selection.items()):
        raise ValueError("selection must be {slot: item id or null}")
    lines = (body.get("script") or {}).get("lines") if isinstance(body.get("script"), dict) else None
    if not isinstance(lines, list) or not 0 < len(lines) <= MAX_LINES:
        raise ValueError(f"script.lines: 1 to {MAX_LINES} lines")
    clean = []
    for line in lines:
        if not isinstance(line, dict) or not isinstance(line.get("text"), str):
            raise ValueError('each line: {"speaker": "bot", "text": "..."}')
        if line.get("speaker", "bot") != "bot":
            raise ValueError("the acting is one avatar's: a talk between two is POST /api/chat")
        out = {"speaker": "bot", "text": line["text"][:MAX_TEXT]}
        if isinstance(line.get("emotion"), str):
            out["emotion"] = line["emotion"]
        voice = clean_voice(line.get("voice"))
        if voice:
            out["voice"] = voice
        clean.append(out)
    script = {"lines": clean}
    if body.get("atOnce") is True:  # the lines' text shown whole: a long one is acted in short (acting.AT_ONCE_*)
        script["at_once"] = True
    stream = body.get("stream")
    if isinstance(stream, dict) and isinstance(stream.get("cps"), (int, float)) and not isinstance(stream["cps"], bool):
        script["stream"] = {"cps": max(2.0, min(60.0, float(stream["cps"])))}  # the answer streams in (acting.STREAM_*)
    return selection, script


FACE_WAIT = 600  # s a face made for the acting may take (a job in the queue, behind others)


def ensure_face(catalog, selection):
    """A face picked in the 액팅 tab (인상 1-4 to try) may not be made yet: make it for the acting (its static look
    and the talk, which rigs it live), as a job in the queue so it never runs alongside another. Not on a store of
    an older format: making anything clears it, which only the 모션 tab's generate should do."""
    face = selection.get(catalog_rig.FACE_SLOT)
    manifest = catalog_rig.load_manifest()
    if not face or "previousFormat" in manifest:
        return
    slot, item = catalog_rig.rig_source(catalog_rig.shared_rigs(catalog), catalog_rig.FACE_SLOT, face)
    entry = manifest["items"].get(f"{slot}/{item}", {})
    if catalog_rig.static_path(slot, item).exists() and any(
            entry.get("motions", {}).get(m, {}).get("own") for m in catalog_rig.LIVE_REFERENCE):
        return
    job = new_job([(slot, item)], ["talk"], False, f"액팅 얼굴 {face}")
    deadline = time.time() + FACE_WAIT
    while job["state"] in ("queued", "running") and time.time() < deadline:
        time.sleep(0.2)


def model_lines(lines):
    """(the script's lines with the acting model's labels, whether any has them). With the acting model on (ACTING_URL:
    ./studio.sh --model=NAME) each line is read as the chat reads a message, the lines
    before it as what the same one said: its sentences' feelings ("beats") and what it hides. A line with its emotion
    given keeps it, and tags written in the text win in their sentences (acting.parse_line). Without the model, or a
    line it does not answer: the actor's word rules, as before."""
    import acting
    import chat_classify
    if not os.environ.get("ACTING_URL") or chat_classify.fmt_of() not in chat_classify.V2_FORMATS:
        return lines, False
    out, said, used = [], [], False
    for line in lines:
        text = acting.TAG.sub("", line["text"]).strip()
        if text and "emotion" not in line:
            label = chat_classify.classify_message(text, context=[(True, t) for t in said])
            if label.get("source") == "model":
                got = chat_classify.to_line_v2({"who": "bot", "text": text}, label)
                line = {**line, **{k: got[k] for k in ("beats", "hidden") if k in got}, "label": label}
                used = True
        out.append(line)
        said.append(text)
    return out, used


def perform(body):
    """{"lottie", "beats", "duration", "missing", "model"} of a script acted by the selection's avatar (its face made
    first if it was not: ensure_face); "model": the acting model read its lines (model_lines)."""
    import acting
    selection, script = clean_script(body)
    script["lines"], modeled = model_lines(script["lines"])
    catalog = Catalog()
    with stage("ensure"):
        ensure_face(catalog, selection)
    with stage("wait"):
        acting_lock.acquire()
    try:
        if acting_state["head_box"] is None:
            acting_state["head_box"] = catalog_rig.reference_head_box(catalog)
        with stage("motion"):
            motion, perf = acting.performance_motion(script)
        with stage("compose"):
            lottie, missing = catalog_rig.live_compose(catalog, selection, motion, acting_state["head_box"],
                                                       acting_state["rigs"], acting=True)
    finally:
        acting_lock.release()
    said = [{**line, **({"label": script["lines"][line["line"]]["label"]}  # (what the model said of it: model_lines)
                        if "label" in script["lines"][line["line"]] else {})} for line in perf.lines]
    return {"lottie": lottie, "missing": missing, "duration": perf.duration,
            "beats": [vars(b) for b in perf.beats], "lines": said, "model": modeled,
            "emotions": acting.LABELS, "gestures": gesture_names(), "marks": mark_names(), "acts": acting.ACT_LABELS,
            "minP": sure_from()}


def model_info(url, fmt=None):
    """What a model server is: {"state": "none" (no URL) | "down" | "on", "url", "format", "name", "path", "where",
    "size" (bytes), "modified" (ISO date)}. The model's file is the llama-server's own (GET /props: "model_path"; a
    server without it: no name). "where": in this repository ("repo"), build/ ("build") or elsewhere ("outside");
    "path" relative to the repository when it is in it."""
    import urllib.request
    if not url:
        return {"state": "none"}
    info = {"state": "down", "url": url, **({"format": fmt} if fmt else {})}
    try:
        with urllib.request.urlopen(f"{url.rstrip('/')}/health", timeout=1.5):
            info["state"] = "on"
        with urllib.request.urlopen(f"{url.rstrip('/')}/props", timeout=1.5) as r:
            path = json.loads(r.read()).get("model_path")
    except (OSError, ValueError):
        return info
    if not path:
        return info
    file = Path(path) if Path(path).is_absolute() else ROOT / path
    info.update(name=file.name, path=str(file), where="outside")
    try:
        info["path"] = str(file.resolve().relative_to(ROOT))
        info["where"] = "build" if info["path"].startswith("build/") else "repo"
    except ValueError:
        pass
    if file.exists():
        stat = file.stat()
        info.update(size=stat.st_size, modified=time.strftime("%Y-%m-%d %H:%M", time.localtime(stat.st_mtime)))
    return info


def models_info():
    """{"acting": the acting model that reads the lines' feelings (ACTING_URL, ACTING_FORMAT), "writer": the one
    that writes 새 대사 (WRITER_URL)}: model_info of each, for the 액팅 and 채팅 tabs to say what acts them; "load":
    the 「엔진 불러오기」's state and the files it offers (model_loader.info)."""
    import chat_classify
    import model_loader
    url = os.environ.get("ACTING_URL", "")
    return {"acting": model_info(url, chat_classify.fmt_of() if url else None),
            "writer": model_info(os.environ.get("WRITER_URL", "")), "load": model_loader.info()}


def mark_names():
    """{mark or effect: its name in Korean}, for the acting and the chat to show a line as acted."""
    import rig_pose
    return {**rig_pose.MARK_LABELS, **rig_pose.EFFECT_LABELS, "gloom": "무서움 선"}


def sure_from():
    """The sureness the model's labels are acted as said from (chat_classify: a face, by face, a cue), for the labels."""
    import chat_classify
    return {"face": chat_classify.FACE_MIN_P, "faces": chat_classify.FACE_MIN_P_FOR, "cue": chat_classify.CUE_MIN_P}


def gesture_names():
    """{gesture: its first tag} (the actor's name of it in Korean), for the acting and the chat to show a line as acted."""
    import acting
    whole = {parts["motion"]: f"{acting.LABELS[acting.JOIN.get((face, 'none')) or acting.ACT_FEEL[face]]} 모션"
             for kind in ("faces", "acts") for face, parts in acting.RECIPES[kind].items() if "motion" in parts}
    return {**whole, **{g: tag for tag, g in reversed(acting.GESTURE_TAGS.items())}}  # (a recipe's motion played whole)


# ---------------------------------------------------------------- the AI connection, and the jobs that ask it
# What an AI job needs (the request whole, its pictures, the plan to refine) goes to it through create_inputs, never into
# the job itself: the job is shown to the page, printed and timed, and those carry at most LOGGED_REQUEST characters of the
# request. The API key is written to .env.local and os.environ and never answered, printed or timed.
settings_lock = threading.Lock()
user_motions_lock = threading.Lock()
create_lock = threading.Lock()  # a make asked for: checked against the one going and queued as one step
# job id -> what a job not yet run needs (as private as the request: never in the job)
create_inputs = {}
SETTING_NAMES = {"mode": "MOTION_AI", "apiKey": "ANTHROPIC_API_KEY", "model": "MOTION_AI_MODEL",
                 "effort": "MOTION_AI_EFFORT", "maxTokens": "MOTION_AI_MAX_TOKENS"}
# what the app's server takes from the data folder's .env.local as it starts (load_app_settings): the settings screen's and
# the catalog download address. A checkout has ./studio.sh, which exports the whole file
APP_ENV_NAMES = (*SETTING_NAMES.values(), "AVATAR_ASSET_BASE_URL")
MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:@-]{0,99}")
API_KEY_MAX = 400
# 모션 만들기's POSTs (and 내보내기's 「Finder에서 열기」: it runs a command on this Mac; 작업 내보내기 writes a file): JSON only, and from this server's own page only (Handler.motion_post)
MOTION_POSTS = ("/api/motion-ai/settings", "/api/motion-create/export-gif",
                "/api/item-motion/item", "/api/item-motion/preview", "/api/item-motion/save", "/api/item-motion/plan",
                "/api/export/reveal", "/api/export/work", "/api/catalogs/load", "/api/catalogs/refetch",
                "/api/catalogs/switch", "/api/catalogs/delete", "/api/item-lottie", "/api/import/work/check",
                "/api/import/work", "/api/models/acting",
                "/api/rig-test/parts/check", "/api/rig-test/build", "/api/rig-test/export", "/api/rig-test/export-gif", "/api/rig-test/export-data", "/api/rig-test/avatar",
                "/api/motion-v2/create", "/api/motion-v2/plan", "/api/motion-v2/save", "/api/motion-v2/trash", "/api/motion-v2/works", "/api/motion-v2/link",
                "/api/motion-v2/cancel", "/api/motion-v2/outfits", "/api/motion-v2/tips", "/api/motion-v2/fix", "/api/outfit-drafts", "/api/outfit-drafts/again", "/api/outfit-drafts/draw", "/api/outfit-drafts/mend", "/api/outfit-drafts/note", "/api/outfit-drafts/parts",
                "/api/outfit-drafts/trash", "/api/outfit-drafts/confirm", "/api/outfit-drafts/adopt", "/api/memos", "/api/memos/keep",
                "/api/item-drafts/delete")
CREATE_ACTIONS = ("itemplan", "partcheck", "motionv2", "motionv2plan", "motionv2tips", "motionv2fix", "wordsmake")  # the jobs that ask the AI: a queue of their own, one at a time
CATALOG_POSTS = ("/api/catalogs/load", "/api/catalogs/refetch", "/api/catalogs/switch", "/api/catalogs/delete")
# the Mac app (see the head's last section): the features it leaves out, answered 404 (app_blocked) and not drawn by the page
APP_MODE = os.environ.get("AVATAR_APP") == "1"
# the 릴리즈 tab's 엔진 빌드, shown and served only when asked for (./studio.sh --engine-build or AVATAR_ENGINE_BUILD=1 in
# .env.local); never in the app
ENGINE_BUILD = os.environ.get("AVATAR_ENGINE_BUILD") == "1" and not APP_MODE
ENGINE_BUILD_OFF = "엔진 빌드가 꺼져 있습니다. ./studio.sh --engine-build로 켜거나 .env.local에 AVATAR_ENGINE_BUILD=1을 둡니다"
APP_VERSION = os.environ.get("APP_VERSION", "")  # (the app's own, `<YYYYMMDD>-<git short hash>`; none from a checkout)
# what the page's title shows: the commit this server started at (read once: after a pull the old code runs till it is started again)
COMMIT = APP_VERSION.partition("-")[2] or repository_commit()
APP_LEFT_OUT = ("/api/outfit-drafts/adopt", "/api/rig-test/build", "/api/rig/reflect", "/api/acting", "/api/chat", "/api/models",
                "/api/engine-package")
# (of the 시안's only 반영, which writes git files; its checks are drawn by the app itself: app/page_script.js)
APP_LEFT_OUT_ACTIONS = ("package",)  # the job of the 패키지 tab (new_job's action)
APP_REFUSAL = {"error": "앱에 없는 기능입니다"}


# ---------------------------------------------------------------- catalogs: the versions loaded, one in use
# (pipeline/catalog_store.py). A master catalog is loaded by a job (action "catalog", the general queue: its master
# through create_inputs, never in the job); a switch writes CATALOGS/current and runs the server again (restart:
# every module reads its catalog's paths as it is imported; the server's pin taken off first, main pins the new one);
# a version not in use can be deleted. Switching and deleting wait for the jobs going (a job runs on the version in
# use, and a restart would cut it).
CATALOG_BODY_MAX = catalog_store.MAX_MASTER_BYTES + 1000  # a master catalog json and its {"master": ...}
RESTART_DELAY = 0.3  # s: the switch's answer sent before the server stops
catalog_lock = threading.Lock()  # a load asked for: checked against the one going and queued as one step
NO_VIEWER_DATA = b"window.AVATAR_CATALOG = null; window.AVATAR_FILES = {}; window.AVATAR_THUMBS = {};\n"
JOBS_GOING = "작업이 끝나면 바꿀 수 있습니다"


def restart(server=None, unpin=False):
    """Run this server again as it was started (the same python, the same arguments), so every module reads the
    catalog in use anew. With the server running: from a thread, after RESTART_DELAY (the answer that asked for it is
    sent), the server stopped and its port let go first; before there is one (main), at once. unpin (a switch): the
    server's own pin taken off first (catalog_store.unpin), so the run again pins the version current names now."""
    def again():
        if server is not None:
            time.sleep(RESTART_DELAY)
            server.shutdown()
            server.server_close()
        if unpin:
            catalog_store.unpin()
        print("Avatar Studio: 다시 시작합니다", flush=True)
        os.execv(sys.executable, [sys.executable, *sys.argv])
    if server is None:
        return again()
    # (not a daemon, said outright: the process waits for it as serve_forever returns. A thread takes it from the one
    # starting it, and the switch's request is answered on a daemon thread: the process ended before running again)
    threading.Thread(target=again, daemon=False).start()


def jobs_going():
    """A job queued or running in either queue (the general one or the make's), or None."""
    with lock:
        return next((j for j in jobs.values() if j["state"] in ("queued", "running")), None)


def catalog_name(body):
    """The version a switch or a delete names: one in the list (catalog_store.check_version); ValueError otherwise."""
    if not isinstance(body, dict) or not isinstance(body.get("name"), str):
        raise ValueError("name: 불러온 카탈로그의 이름(글)이어야 합니다")
    catalog_store.check_version(body["name"])
    return body["name"]


def catalogs_info():
    """GET /api/catalogs: the version in use (None: none) and the ones loaded, newest first."""
    return {"current": catalog_store.active_name(), "versions": catalog_store.versions()}


REALIGN_NOT_FITTING = "설정이 그림과 맞지 않습니다"  # (a redrawn accessory whose settings name what its drawing no longer has)
REALIGN_REDRAWN = "그림이 바뀌었습니다. 움직임을 확인해 주세요"


def catalog_diff_info():
    """/api/manifest's "catalog": {"name": the version in use (None: none), "from": the version it was loaded after (its
    meta.json's "diff"; None when it has none: the first version, a plain folder), "added": ["slot/id", ...],
    "changed": [...] (drawn differently), "realign": {"slot/id": why}}. The realign is the "changed" items and the
    diff's "pending" ones (redrawn in the version before this and never looked at there: drawn as in it here, so not
    "changed", yet the settings still fit the drawing of the version before that) that have settings in this version (an
    accessory or body item in accessory_parts.json, a hair in hair_motion.json) and are not in catalog_store.reviewed()
    (a save in this version marks the item): the why is REALIGN_NOT_FITTING when the item's settings are wrong for the
    drawing it has now (accessories.errors, run for these items alone), else REALIGN_REDRAWN (a hair's always: its
    settings name no element)."""
    folder = catalog_store.active()
    diff = {}
    if folder is not None and catalog_store.is_version(folder):
        try:
            got = json.loads((folder / "meta.json").read_text(encoding="utf-8")).get("diff")
        except (OSError, ValueError, AttributeError):
            got = None
        diff = got if isinstance(got, dict) else {}

    def keys(name):
        listed = diff.get(name)
        return [key for key in listed if isinstance(key, str)] if isinstance(listed, list) else []
    changed = keys("changed")
    return {"name": catalog_store.active_name(), "from": diff.get("from"), "added": keys("added"), "changed": changed,
            "realign": realign_reasons(changed + [key for key in keys("pending") if key not in changed])}


def realign_reasons(changed):
    """{"slot/id": why} of the changed or pending items to look at again (catalog_diff_info), in the order given."""
    if not changed:
        return {}
    done = catalog_store.reviewed()
    accessory_settings, hair_settings = accessories.load(), hair_motion.load()
    catalog, found = None, {}
    for key in changed:
        slot, _, item = key.partition("/")
        if key in done:
            continue
        if slot == hair_motion.HAIR_SLOT:
            if item in hair_settings:
                found[key] = REALIGN_REDRAWN
        elif item in accessory_settings:
            catalog = Catalog() if catalog is None else catalog
            try:
                wrong = accessories.errors({item: accessory_settings[item]}, catalog)
            except Exception:  # noqa: BLE001 - a drawing the checker cannot read is one the settings do not fit
                wrong = True
            found[key] = REALIGN_NOT_FITTING if wrong else REALIGN_REDRAWN
    return found


def load_catalog(body):
    """POST /api/catalogs/load {"master"} -> ({"same": name}, 200) when that master is loaded already; else checked
    (catalog_store.check_master: ValueError, Korean) and a job queued -> ({"job": id}, 202). 409 while a load is going
    (a second would make the same version again)."""
    if not isinstance(body, dict) or "master" not in body:
        raise ValueError('내용은 {"master": 카탈로그 json}이어야 합니다')
    master = body["master"]
    if isinstance(master, dict):
        same = catalog_store.find_same(master)
        if same:
            return {"same": same}, HTTPStatus.OK
    catalog_store.check_master(master)
    return queue_catalog(f"카탈로그 불러오기: {master['version']}", {"master": master})


def queue_catalog(label, inputs):
    """A catalog job queued -> ({"job": id}, 202), or a 409 while another is going."""
    with catalog_lock:  # (the check and the queuing as one: two at once never both go)
        with lock:
            going = any(j["action"] == "catalog" and j["state"] in ("queued", "running") for j in jobs.values())
        if going:
            return {"error": "이미 카탈로그를 불러오고 있습니다. 끝난 뒤에 다시 해 주세요."}, HTTPStatus.CONFLICT
        job = new_job([], None, False, label, "catalog", inputs=inputs)
    return {"job": job["id"]}, HTTPStatus.ACCEPTED


def run_catalog(job, progress):
    """A load job: the master loaded into a version folder of its own (catalog_store.load_master: nothing is left in
    the list when it fails) -> {"name", "diff"}. It is not switched to. "diff" is None for a load with no version in use
    to compare with, else the counts of meta.json's diff: {"from", "added", "removed", "changed", "carried", "sameBase"}."""
    inputs = create_inputs.pop(job["id"], None)
    if inputs is None:
        raise JobFailed("불러올 카탈로그를 찾지 못했습니다. 다시 불러와 주세요")
    if inputs.get("refetch"):  # (/api/catalogs/refetch: the items the load of the version in use left out)
        try:
            return catalog_store.refetch_problems(lambda done, total: progress(done, total, f"에셋 {done}/{total}"),
                                                  say=lambda text: progress(0, 0, text), settings_lock=item_motion_lock)
        except Exception as e:  # noqa: BLE001 - as a load's
            raise JobFailed(f"빠진 아이템을 다시 받지 못했습니다: {e}") from None
    try:
        # (the step after the assets has no count: the page shows a job's message when it has no total)
        name = catalog_store.load_master(inputs["master"], lambda done, total: progress(done, total, f"에셋 {done}/{total}"),
                                         say=lambda text: progress(0, 0, text))
    except Exception as e:  # noqa: BLE001 - a master the bundler cannot read fails in its own words: said in Korean
        raise JobFailed(f"카탈로그를 불러오지 못했습니다: {e}") from None
    return {"name": name, "diff": loaded_diff(name)}


def loaded_diff(name):
    """The counts of the diff in the meta.json of the version folder `name` (None without one); the lists stay in the
    file. "carried" counts items: the base body's fragments (catalog_art.BASE_KEY) are in the list but not in the count."""
    try:
        diff = json.loads((catalog_store.catalogs_dir() / name / "meta.json").read_text(encoding="utf-8")).get("diff")
    except (OSError, ValueError, AttributeError):
        return None
    if not isinstance(diff, dict):
        return None
    counts = {key: len(diff.get(key) or []) for key in ("added", "removed", "changed")}
    counts["carried"] = sum(1 for key in diff.get("carried") or [] if key != catalog_art.BASE_KEY)
    return {"from": diff.get("from"), **counts, "sameBase": bool(diff.get("sameBase"))}


class JobFailed(Exception):
    """A job that could not be done for a reason the designer can act on (the message, Korean): failed without a
    traceback in its log."""


def load_app_settings():
    """In the app (AVATAR_DATA_DIR given) the settings saved in its data folder's .env.local, set in os.environ as the
    server starts: no ./studio.sh exports them there, and the settings screen's would be gone at every start. Only
    APP_ENV_NAMES, a variable the environment has already winning; nothing from a checkout (./studio.sh's). -> the names
    set (never their values: the key is one)."""
    if not app_paths.in_app_data():
        return []
    return local_settings.load_env_names(local_settings.ENV_FILE, APP_ENV_NAMES)


def clean_ai_settings(body):
    """{variable: value} of a POST /api/motion-ai/settings body to write. A field left out, or an empty apiKey, keeps
    what is set. ValueError (Korean, never with the key in it) for a value that cannot be one."""
    if not isinstance(body, dict):
        raise ValueError("설정은 JSON 객체여야 합니다")
    unknown = set(body) - set(SETTING_NAMES)
    if unknown:
        raise ValueError(f"모르는 설정: {', '.join(sorted(str(k)[:40] for k in unknown))}")
    out = {}
    if body.get("mode") is not None:
        if body["mode"] not in local_settings.MODES:
            raise ValueError(f"연결 방식은 {', '.join(local_settings.MODES)} 중 하나여야 합니다")
        out["MOTION_AI"] = body["mode"]
    key = body.get("apiKey")
    if key is not None:
        if not isinstance(key, str):
            raise ValueError("API 키는 글이어야 합니다")
        key = key.strip()
        if key and (len(key) > API_KEY_MAX or not key.isprintable() or any(c.isspace() for c in key)):
            raise ValueError("API 키에는 공백·줄바꿈·제어 문자를 넣을 수 없습니다")
        if key:
            out["ANTHROPIC_API_KEY"] = key
    if body.get("model") is not None:
        if not isinstance(body["model"], str) or not MODEL_ID.fullmatch(body["model"]):
            raise ValueError("모델 이름은 영문·숫자·.-_:@ 100자까지여야 합니다")
        out["MOTION_AI_MODEL"] = body["model"]
    if body.get("effort") is not None:
        if body["effort"] not in local_settings.EFFORTS:
            raise ValueError(f"effort는 {', '.join(local_settings.EFFORTS)} 중 하나여야 합니다")
        out["MOTION_AI_EFFORT"] = body["effort"]
    most = body.get("maxTokens")
    if most is not None:
        lo, hi = local_settings.MAX_TOKENS_RANGE
        if isinstance(most, bool) or not isinstance(most, int) or not lo <= most <= hi:
            raise ValueError(f"최대 토큰은 {lo:,}~{hi:,} 사이의 정수여야 합니다")
        out["MOTION_AI_MAX_TOKENS"] = str(most)
    return out


def save_ai_settings(body):
    """POST /api/motion-ai/settings: the values written to .env.local (local_settings.ENV_FILE) and set in os.environ,
    which the AI connection reads -> the settings as the screen shows them (local_settings.ai_settings: no key)."""
    values = clean_ai_settings(body)
    with settings_lock:
        for name, value in values.items():
            local_settings.write_env_value(local_settings.ENV_FILE, name, value)
            os.environ[name] = value
    return local_settings.ai_settings()


def clean_draft_selection(selection):
    """The selection of a body ({slot: item id or None}); ValueError (Korean) otherwise."""
    if not isinstance(selection, dict) or not all(isinstance(k, str) and (v is None or isinstance(v, str))
                                                  for k, v in selection.items()):
        raise ValueError("selection은 {슬롯: 아이템 id 또는 null}이어야 합니다")
    return selection


def create_label(request, what):
    return f"{what}: " + " ".join(request.split())[:LOGGED_REQUEST]


DRAFT_LIST_REQUEST = 120  # a version's request's characters in the 작업 내역 list (one line)
DRAFTS_DELETED_MAX = 200  # the ids one delete names at most (a work has at most ITEM_DRAFTS_KEPT)


def delete_item_drafts(body):
    """POST /api/item-drafts/delete {"ids": [...]} -> {"deleted": n}: the files of those versions gone, one not kept let be
    (작업 내역's red bin, the page asks first). Every id is checked before any goes: ValueError for ids that are not
    versions' (DRAFT_ID: no path)."""
    ids = body.get("ids") if isinstance(body, dict) else None
    if not isinstance(ids, list) or not 0 < len(ids) <= DRAFTS_DELETED_MAX \
            or not all(isinstance(i, str) and DRAFT_ID.fullmatch(i) for i in ids):
        raise ValueError("지울 시안이 올바르지 않습니다")
    deleted = 0
    with item_drafts_lock:
        for draft_id in dict.fromkeys(ids):
            try:
                (ITEM_DRAFTS_DIR / f"{draft_id}.json").unlink()
                deleted += 1
            except FileNotFoundError:
                pass
    return {"deleted": deleted}


def works_of(drafts):
    """[{"drafts": [...]}] of listed drafts ({"id", "created", "from", ...}) by work: a first draft and every draft gone
    on from it ("from", through the drafts given: one whose "from" is not among them starts a work of its own), each
    work's drafts in make order (by "created"), the works newest first (by their newest draft's)."""
    by_id = {d["id"]: d for d in drafts}

    def first(d):
        seen = {d["id"]}
        while d["from"] in by_id and d["from"] not in seen:
            d = by_id[d["from"]]
            seen.add(d["id"])
        return d["id"]

    works = {}
    for d in by_id.values():
        works.setdefault(first(d), []).append(d)
    listed = [sorted(w, key=lambda d: (d["created"], d["id"])) for w in works.values()]
    listed.sort(key=lambda w: (w[-1]["created"], w[-1]["id"]), reverse=True)
    return [{"drafts": w} for w in listed]


# would light the cheeks under any box around it)


# ---------------------------------------------------------------- 악세사리 · 바디템 tabs: an item's own secondary motion
ITEM_SLOTS = ("bditem", "bddeco", "headwear", "headitem", "faceitem")  # the slots whose items move on their own
ITEM_EDIT_SLOTS = ITEM_SLOTS + (hair_motion.HAIR_SLOT,)  # and the hair, which bends (hair_motion): the 헤어 tab
HAIR_PREVIEW_MOTION = "tease"  # the motion a hair is previewed in till the designer picks another (its head turns)
ITEM_RULE_KEYS = ("ids", "side", "layer", "hand", "piece", "cut", "move", "from", "of", "around")
ITEM_IDS_MAX = 60
ITEM_PREVIEW_WORK = app_paths.data_path("build", "item_motion_preview")  # its scenes: apart from what a generate reads
item_motion_lock = threading.Lock()  # one item rigged for a preview, or one save, at a time


def item_slot(catalog, item):
    """The slot (ITEM_EDIT_SLOTS) of an item of the catalog; ValueError (Korean) otherwise."""
    if not isinstance(item, str):
        raise ValueError("item은 아이템 id(글)여야 합니다")
    slot = next((s for s in ITEM_EDIT_SLOTS if catalog.item(s, item)), None)
    if slot is None:
        raise ValueError(f"움직임을 넣을 수 있는 아이템이 아닙니다: {item[:64]} (헤어·악세사리·바디템만)")
    return slot


def clean_item_rules(catalog, item, rules):
    """(the item's accessory settings checked, what was fitted: a line each, Korean). Each kind's rule is an object
    of ITEM_RULE_KEYS; an item's own kind (accessories.is_custom) has its move fitted to its limits
    (accessories.clean_move); then accessories.errors must find nothing. ValueError (Korean) otherwise."""
    if not isinstance(rules, dict):
        raise ValueError("rules는 {종류: 규칙} 객체여야 합니다")
    out, fixes = {}, []
    for kind, rule in rules.items():
        if not isinstance(kind, str) or not isinstance(rule, dict):
            raise ValueError("rules는 {종류: 규칙} 객체여야 합니다")
        unknown = [k for k in rule if k not in ITEM_RULE_KEYS]
        if unknown:
            raise ValueError(f"{kind}: 모르는 항목 {', '.join(map(str, unknown))[:120]}")
        ids = rule.get("ids")
        if ids is not None and (not isinstance(ids, list) or len(ids) > ITEM_IDS_MAX
                                or not all(isinstance(i, str) and 0 < len(i) <= 120 for i in ids)):
            raise ValueError(f"{kind}: ids는 요소 id 목록이어야 합니다 ({ITEM_IDS_MAX}개까지)")
        rule = copy.deepcopy(rule)
        if accessories.is_custom(kind):
            rule["move"] = accessories.clean_move(rule.get("move"), fixes, f"{item_kind_label(kind)}: ")
        out[kind] = rule
    clash = item_brief.clash(out)
    if clash:
        raise ValueError(clash)
    errors = accessories.errors({item: out}, catalog) if out else []
    if errors:
        raise ValueError("설정을 쓸 수 없습니다: " + "; ".join(errors)[:600])
    return out, fixes


def item_kind_label(kind):
    """The name the 악세사리 · 바디템 tabs give a kind: 움직임 <n> for an item's own, else its id."""
    m = accessories.CUSTOM.fullmatch(kind)
    return f"움직임 {m.group(2)}" if m else kind


def item_layers(catalog, slot, item):
    """[{"layer", "elements": [{"id", "box": [x0, y0, x1, y1], "across", "group", "members"?}]}] of an item: the ids of
    its drawing's id chains in canvas px (a group's too: "group", with the ids of the elements under it, "members";
    a rule may pick a group), "sides" those its shapes
    are on ("L", "R", "LR"), "across" when on both (a side picks one: a single shape over the middle has none to pick)."""
    from svgpathtools import parse_path as _parse
    from catalog_scene import FRAME, SCALE
    from svg_flatten import flatten
    layers = []
    for layer in catalog.item_layers(slot, item):
        boxes, groups, sides = {}, {}, {}  # (a group: the ids of the elements under it)
        for p in flatten(layer.svg.read_text(), SCALE, frame=FRAME)[0]:
            chain = p.get("ids") or []  # (the first is the item's own root: a group of all of it)
            if not chain or not p.get("d"):
                continue
            try:  # (svgpathtools gives numpy numbers for some paths: plain floats, so the answer is JSON)
                x0, x1, y0, y1 = (float(v) for v in _parse(p["d"]).bbox())
            except Exception:  # noqa: BLE001 - a path svgpathtools cannot measure: no box
                continue
            for g in chain[:-1] if len(chain) > 1 else []:
                groups.setdefault(g, set()).add(chain[-1])
            on = accessories.sides_of(p)
            for i in chain:
                sides.setdefault(i, set()).update(on)
                b = boxes.get(i)
                boxes[i] = [min(x0, b[0]), min(y0, b[1]), max(x1, b[2]), max(y1, b[3])] if b else [x0, y0, x1, y1]
        layers.append({"layer": layer.layer_key, "elements": [
            {"id": i, "box": [round(v, 1) for v in b], "sides": "".join(sorted(sides[i])), "across": len(sides[i]) == 2,
             "group": i in groups, **({"members": sorted(groups[i])} if i in groups else {})}
            for i, b in boxes.items()]})
    return layers


def item_motion_info(body):
    """POST /api/item-motion/item {"item"} -> {"item", "slot", "rules" (saved), "layers" (item_layers), "elements"
    (item_brief.elements_of: the drawn ones numbered), "plan" (the saved settings as a plan: item_plan.plan_of_rules,
    cleaned), "box" (item_box of its layers: its still picture's area while its preview is made),
    "moves", "strengths", "pivots", "period", "once", "kinds", "mid"}: what the 악세사리 · 바디템 tabs edit an item with; "kinds"
    the drawn kinds of the code (accessories.KINDS but the generated ones) with their pivots."""
    if not isinstance(body, dict):
        raise ValueError("요청은 JSON 객체여야 합니다")
    catalog = Catalog()
    item = body.get("item")
    slot = item_slot(catalog, item)
    if slot == hair_motion.HAIR_SLOT:
        return hair_motion_info(catalog, item)
    layers = item_layers(catalog, slot, item)
    rules = accessories.load().get(item, {})
    generated = {k for ks in accessories.GENERATED.values() for k in ks}
    elements = item_brief.elements_of(layers)
    plan, _ = item_plan.clean_plan(item_plan.plan_of_rules(rules, layers), elements, rules)
    return {"item": item, "slot": slot, "rules": rules, "layers": layers, "elements": elements, "plan": plan,
            "box": item_box(layers),  # (its still picture's area while its preview is made: the page's drawItemStill)
            "moves": {k: {f: v[f] for f in ("label", "max", "default", "unit", "pivot", "span")}
                      for k, v in accessories.MOVES.items()},
            "strengths": {k: {"label": item_brief.STRENGTH_LABELS[k], "times": v} for k, v in item_brief.STRENGTHS.items()},
            "pivots": list(accessories.MOVE_PIVOTS), "period": accessories.PERIOD, "once": accessories.ONCE_FRAMES,
            "kinds": [{"id": k, "pivot": accessories.PIVOTS[k]} for k in accessories.KINDS if k not in generated],
            "generated": sorted(accessories.GENERATED) + list(accessories.TRACK_KINDS), "mid": accessories.MID_X}


def item_rules_of_body(catalog, slot, item, body, saving=False):
    """(the settings of a preview's or a save's body, what was fitted): its "plan" turned into settings
    (item_plan.clean_plan, then brief_of_plan, item_brief.clean_brief and rules_of, over the item's saved settings),
    else its "rules" (clean_item_rules). A plan saved must have every ask's way picked and none that adds a part
    (item_plan.plan_block: ValueError with its sentence). -> (rules, fixes, the plan as these settings are: its parts
    kept, each its source the kind it was written as (an own move's u_<item>_<n>), cleaned over them; None for
    "rules"). A card saved goes on as that plan: a second save keeps what its parts hang on (hand, piece, cut). A
    hair's: hair_settings_of_body."""
    if slot == hair_motion.HAIR_SLOT:
        return hair_settings_of_body(catalog, item, body, saving)
    if "plan" in body:
        layers = item_layers(catalog, slot, item)
        elements = item_brief.elements_of(layers)
        saved = accessories.load().get(item, {})
        plan, fixes = item_plan.clean_plan(body["plan"], elements, saved)
        stop = item_plan.plan_block(plan) if saving else ""
        if stop:
            raise ValueError(stop)
        brief, more = item_brief.clean_brief(item_plan.brief_of_plan(plan), elements, saved)
        written = []
        rules, again = item_brief.rules_of(item, brief, layers, saved, written)
        rules, last = clean_item_rules(catalog, item, rules)
        kept = [i for i in plan["items"] if not i["removed"]]
        if len(kept) == len(written):   # (each part kept is a part of the brief, in order: clean_plan dropped the rest)
            kept = [{**i, "source": {**i["source"], "kind": kind}} if kind else i for i, kind in zip(kept, written)]
        as_saved, _ = item_plan.clean_plan({**plan, "items": kept}, elements, rules)
        return rules, fixes + more + again + last, as_saved
    return (*clean_item_rules(catalog, item, body.get("rules")), None)


def clean_item_plan_request(body):
    """What an item plan job needs from a POST /api/item-motion/plan body ({"item", "request", "plan"?: the card open,
    to refine, with "planRequest"?: the request it was asked with}); ValueError (Korean) otherwise."""
    if not isinstance(body, dict):
        raise ValueError("요청은 JSON 객체여야 합니다")
    catalog = Catalog()
    item = body.get("item")
    slot = item_slot(catalog, item)
    request = body.get("request")
    if not isinstance(request, str) or not request.strip():
        raise ValueError("요청을 써 주세요")
    if len(request) > CREATE_REQUEST_MAX:
        raise ValueError(f"요청은 {CREATE_REQUEST_MAX}자까지 쓸 수 있습니다")
    card, card_request = body.get("plan"), body.get("planRequest")
    if card is not None and slot == hair_motion.HAIR_SLOT:
        card, _ = hair_plan.clean_plan(card, hair_places(catalog, item), hair_motion.settings_for(item))
    elif card is not None:
        layers = item_layers(catalog, slot, item)
        card, _ = item_plan.clean_plan(card, item_brief.elements_of(layers), accessories.load().get(item, {}))
    if card is not None:
        if card_request is not None and (not isinstance(card_request, str) or len(card_request) > CREATE_REQUEST_MAX):
            raise ValueError("planRequest는 그 연출안을 받은 요청 글이어야 합니다")
    elif card_request is not None:
        raise ValueError("planRequest는 다듬을 연출안(plan)과 함께 보냅니다")
    return {"item": item, "slot": slot, "request": request.strip(), "card": card,
            "cardRequest": card_request.strip() if isinstance(card_request, str) else None,
            "from": clean_version_from(body)}


def clean_part_check(body):
    """POST /api/rig-test/parts/check {"facts", "images": {"piece", "poses"}}: what the 조각 card measured of a piece and
    its two pictures, checked (part_check.clean_facts, clean_images). ValueError (Korean) otherwise."""
    import part_check
    if not isinstance(body, dict):
        raise ValueError("본문: {facts, images}")
    return {"facts": part_check.clean_facts(body.get("facts")), "images": part_check.clean_images(body.get("images"))}


def clean_words_request(body):
    """POST /api/outfit-drafts/draw: a hair or a hat drawn by words (words_make.py), a job of the AI's queue.
    {"request", "name", "slot": one of BY_WORDS, "whole": a hair with its back below the head or a hood, "images"?: [{"mediaType", "data"}]}: a new 시안 of LOOKS versions;
    {"request", "key", "v", "images"?}: that version changed, the 시안's next. ValueError (Korean) otherwise."""
    if not isinstance(body, dict):
        raise ValueError("요청은 JSON 객체여야 합니다")
    request, images = body.get("request"), body.get("images") or []
    if not isinstance(request, str) or not request.strip():
        raise ValueError("무엇을 만들지 써 주세요")
    if len(request) > CREATE_REQUEST_MAX:
        raise ValueError(f"요청은 {CREATE_REQUEST_MAX}자까지 쓸 수 있습니다")
    if not isinstance(images, list) or len(images) > WORDS_IMAGES_MAX:
        raise ValueError(f"참고 그림은 {WORDS_IMAGES_MAX}장까지 붙일 수 있습니다")
    try:
        images = [{"mediaType": i["mediaType"], "data": i["data"]} for i in images if ai_client.image_block(i)]
    except ai_client.MotionAIError as e:
        raise ValueError(str(e).replace("레퍼런스 이미지", "참고 그림")) from None
    asked = {"request": request.strip(), "images": images}
    if body.get("key") is None:
        slot = body.get("slot", "hair")
        if slot not in outfit_drafts.BY_WORDS:
            raise ValueError("말로 만들기를 할 수 없는 종류입니다")
        return {**asked, "name": outfit_drafts.clean_name(body.get("name")), "slot": slot, "base": None if slot in (*outfit_drafts.OUTFITS, *outfit_drafts.FEET, "setup") else words_base(slot, body.get("whole") is True)}
    if str(body["key"])[:-3] not in outfit_drafts.BY_WORDS:
        raise ValueError("말로 고치기를 할 수 없는 종류입니다")
    if isinstance(body.get("v"), bool) or not isinstance(body.get("v"), int):
        raise ValueError("고칠 버전이 없습니다")
    outfit_drafts.recipe(body["key"], body["v"])  # (there, and not 확정)
    return {**asked, "key": body["key"], "v": body["v"]}


def clean_mend_request(body):
    """POST /api/outfit-drafts/mend {"key", "v"}: what the checks found in that version mended by Claude (run_words_mend), a job of the AI's queue."""
    body = body if isinstance(body, dict) else {}
    key, v = body.get("key"), body.get("v")
    if not isinstance(key, str) or key[:-3] not in outfit_drafts.BY_WORDS:
        raise ValueError("점검하고 고치기를 할 수 없는 종류입니다")
    if isinstance(v, bool) or not isinstance(v, int):
        raise ValueError("고칠 버전이 없습니다")
    outfit_drafts.recipe(key, v)  # (there, and not 확정)
    one = outfit_drafts.read(key, v)
    if one["state"] != "ready":
        raise ValueError("점검이 끝난 뒤에 고칠 수 있습니다")
    if not one["mend"]:
        raise ValueError("고칠 볼 곳이 없습니다")
    return {"key": key, "v": v, "mend": True, "request": one["name"]}


HELD_IN_ONE = ("item011", "Item035")  # the catalog's things in the left hand alone with no movement of their own


def words_base(slot, whole):
    """The catalog's item a new one is moved as: the first of the same layers with no movement set for it alone and
    no part besides of a colour the app changes (the nose in a pair of glasses: a new one would be said to have lost it). whole: a hair with its back, a hat that is a hood, a thing held in both arms (one moved whole: auto_rig.held_whole)."""
    catalog = Catalog()
    keys = ["front_hair", "core_hair", *(["back_hair"] if whole else [])] if slot == "hair" else ["hood" if whole else "hat"] if slot == "headwear" else [{"bditem": "back_bditem", "bddeco": "front_bddeco"}.get(slot, slot)]
    own = {*hair_motion.load(), *accessories.load()}
    items = catalog.slots[slot]["items"]
    if slot == "bddeco":  # (how one is held: what is in one hand is not to be begun from gloves or a box)
        items = [i for i in items if (i["id"] in auto_rig.held_whole() if whole else i["id"] in HELD_IN_ONE)]
    for i in items:
        layers = catalog.item_layers(slot, i["id"])
        if i["id"] not in own and sorted(x.layer_key for x in layers) == sorted(keys) and not item_effect._ids(layers) & set(catalog.bindings) - set(keys) - ({"front_hair"} if slot == "beard" else set()):
            try:
                outfit_drafts.base_layers(slot, i["id"])
                return i["id"]
            except ValueError:
                continue
    raise ValueError("이 카탈로그에는 베이스로 쓸 아이템이 없습니다")


def run_words_mend(job, progress):
    """What the checks found in a 시안 mended by Claude and checked again, draft_mend.ROUNDS times at most, each from the best so far.
    One no better is taken away -> {"key", "v": the best (the one begun with: none was better), "was", "count", "had", "changed", "tried", "usage", "mode"}."""
    import draft_mend
    inputs = create_inputs.pop(job["id"], None)
    if inputs is None:
        raise JobFailed("요청 내용을 찾지 못했습니다. 다시 해 주세요")
    key, best = inputs["key"], inputs["v"]
    one = outfit_drafts.read(key, best)
    had, usage, tried, mode, why = one["count"], {}, 0, "", ""
    first = {x["key"]: x["svg"] for x in one["layers"]}
    while tried < draft_mend.ROUNDS and one["mend"]:
        tried += 1
        say = lambda n, of, text, at=tried: progress(n, of, f"{at}번째 고치기: {text}")  # noqa: E731
        say(0, 3, "찾은 곳을 그리는 중")
        request, note, pictures = draft_mend.told(key, best, draft_mend.left(one))
        note += f"\nA try before this was thrown away: {why}." if why else ""
        create_inputs[job["id"]] = {"key": key, "v": best, "request": request, "note": note, "images": pictures}
        try:
            got = run_words_make(job, say, check=False)
        except JobFailed:
            if tried == 1:
                raise
            break  # (what the first round mended is kept)
        finally:
            usage = words_make_sum(usage, job.get("usage"))
            job["usage"] = usage
        v, mode = got["versions"][0], got["mode"]
        outfit_drafts.begin(key, v, best)
        try:
            outfit_drafts.make(key, v, say)
            new = outfit_drafts.read(key, v)
            why = draft_mend.why_not(draft_mend.left(one), draft_mend.left(new), draft_mend.changed(first, {x["key"]: x["svg"] for x in new["layers"]}))
        except RuntimeError:
            why = "it could not be worn"
        if not why:
            best, one = v, new
        else:
            outfit_drafts.drop(key, v)
    return {"key": key, "v": best, "was": inputs["v"], "had": had, "count": one["count"], "tried": tried,
            "changed": round(draft_mend.changed(first, {x["key"]: x["svg"] for x in one["layers"]}), 2), "usage": usage, "mode": mode}


def words_make_sum(a, b):
    import words_make
    return words_make._sum(a, b) if a and b else a or b


def run_words_make(job, progress, check=True):
    """A hair or a hat drawn or changed by Claude (words_make.make), kept as a 시안's versions, each then made and checked as one
    uploaded is (check: else by the caller) -> {"key", "versions", "usage", "mode"}. JobFailed (Korean) when there is no drawing (the usage on the job all the same)."""
    import words_make
    inputs = create_inputs.pop(job["id"], None)
    if inputs is None:
        raise JobFailed("요청 내용을 찾지 못했습니다. 다시 해 주세요")
    try:
        was = layers = None
        if "key" in inputs:
            was, layers = outfit_drafts.recipe(inputs["key"], inputs["v"])
            was = {k: x for k, x in was.items() if k not in ("fixes", "request", "from")} if was else words_make.recipe_of(layers)
        slot = inputs.get("slot") or inputs["key"][:-3]
        keys = list(layers or (outfit_drafts.SETUP if slot == "setup" else [slot] if slot in (*outfit_drafts.OUTFITS, *outfit_drafts.FEET) else outfit_drafts.base_layers(slot, inputs["base"])))
        base = outfit_drafts.read(inputs["key"], inputs["v"])["base"] if "key" in inputs else inputs.get("base")
        note = "" if "front_bddeco" not in keys else "It is held in both arms." if base in auto_rig.held_whole() else "It is held in the one hand at the left of the picture."
        if was and "bottom" in keys and words_make.is_skirt(was):
            note = "It is a skirt and stays one."
        note = "\n".join(filter(None, (note, inputs.get("note"))))
        got = words_make.make(inputs["request"], keys, inputs["images"], was, layers, progress, note)
        job["usage"] = got["usage"]
        for h in got["hairs"]:
            h["recipe"] = {**h["recipe"], "fixes": h["fixes"], "request": inputs["request"], **({"from": inputs["v"]} if "key" in inputs else {})}
        skirt = None
        if "key" not in inputs and "bottom" in keys:  # (a skirt is cut as one of the catalog's: its outline alone does not tell it from shorts)
            sort = words_make.is_skirt(got["hairs"][0]["recipe"])
            got["hairs"] = [h for h in got["hairs"] if words_make.is_skirt(h["recipe"]) == sort]
            skirt = outfit_drafts.like_skirt(got["hairs"][0]["layers"]["bottom"]) if sort else None
        key, versions = outfit_drafts.add_drawn(got["hairs"], inputs.get("key"), inputs.get("name"), skirt if slot == "bottom" else inputs.get("base"), slot, skirt if slot == "setup" else None)
    except ai_client.Stopped:
        raise
    except ai_client.MotionAIError as e:
        job["usage"] = getattr(e, "usage", None)
        raise JobFailed(f"그리지 못했습니다: {e}") from None
    except ValueError as e:
        raise JobFailed(str(e)) from None
    for v in versions if check else ():
        new_job([], None, False, f"시안: {outfit_drafts.read(key, v)['name']} v{v}", "outfitdraft", inputs={"key": key, "v": v})
    return {"key": key, "versions": versions, "usage": got["usage"], "mode": got["mode"]}


def run_part_check(job, progress):
    """A piece checked by Claude (part_check.ask), the answer made the report card (part_check.clean_report) ->
    {"report", "dropped": fixes left out, "usage", "mode"}. JobFailed (Korean) when it could not ask or the answer is
    no report (the usage on the job all the same)."""
    import part_check
    inputs = create_inputs.pop(job["id"], None)
    if inputs is None:
        raise JobFailed("요청 내용을 찾지 못했습니다. 다시 해 주세요")
    progress(0, 2, "Claude가 조각을 보는 중")
    try:
        got = part_check.ask(inputs["facts"], inputs["images"])
    except ai_client.MotionAIError as e:
        raise JobFailed(f"Claude에게 검사를 받지 못했습니다: {e}") from None
    job["usage"] = got["usage"]
    progress(1, 2, "받은 검사를 정리하는 중")
    try:
        report, dropped = part_check.clean_report(got["report"])
    except ValueError:
        raise JobFailed("AI가 준 검사 결과를 쓸 수 없습니다. 다시 해 주세요") from None
    progress(2, 2, "검사 완료")
    return {"report": report, "dropped": dropped, "usage": got["usage"], "mode": got["mode"]}


def run_motion_v2(job, progress):
    """A 파츠 v2 motion made by words (motion_v2.ask), the answer held to what the rig can show (motion_v2.clean_motion)
    -> {"motion", "fixes": what was changed, "usage", "mode"}. JobFailed (Korean) when it could not ask or the answer is
    no motion (the usage on the job all the same)."""
    inputs = create_inputs.pop(job["id"], None)
    if inputs is None:
        raise JobFailed("요청 내용을 찾지 못했습니다. 다시 해 주세요")
    progress(0, 2, "Claude가 모션을 만드는 중")
    try:
        got = motion_v2.ask(inputs["request"], inputs["previous"], inputs["base"], inputs["plan"], inputs["refs"], inputs["fit"], inputs["worn"], inputs.get("drawn"))
    except ai_client.Stopped:
        raise
    except ai_client.MotionAIError as e:
        raise JobFailed(f"Claude에게 모션을 받지 못했습니다: {e}") from None
    job["usage"] = got["usage"]
    progress(1, 2, "받은 모션을 맞추는 중")
    try:
        as_was = {k: inputs["previous"][k] for k in ("label", "frames", "face")} if inputs["fit"] else {}  # (in the motion's own time, with its face)
        motion, fixes = motion_v2.clean_motion({**got["motion"], **as_was, "base": inputs["base"]}, inputs["previous"] if inputs["base"] else None, inputs["fit"])
    except ValueError as e:
        raise JobFailed(f"AI가 준 모션을 쓸 수 없습니다({e}). 다시 해 주세요") from None
    progress(2, 2, "시안 완료")
    return {"motion": motion, "fixes": fixes, "usage": got["usage"], "mode": got["mode"], **({"mended": got["mended"]} if "mended" in got else {})}


def run_motion_v2_plan(job, progress):
    """The 연출안 of a 파츠 v2 motion (motion_v2.ask_plan) -> {"plan", "usage", "mode"}. JobFailed (Korean) as run_motion_v2."""
    inputs = create_inputs.pop(job["id"], None)
    if inputs is None:
        raise JobFailed("요청 내용을 찾지 못했습니다. 다시 해 주세요")
    progress(0, 1, "Claude가 연출안을 쓰는 중")
    try:
        got = motion_v2.ask_plan(**{k: v for k, v in inputs.items() if k != "drawn"})
    except ai_client.Stopped:
        raise
    except ai_client.MotionAIError as e:
        raise JobFailed(f"Claude에게 연출안을 받지 못했습니다: {e}") from None
    except ValueError as e:
        raise JobFailed(f"AI가 준 연출안을 쓸 수 없습니다({e}). 다시 해 주세요") from None
    job["usage"] = got["usage"]
    progress(1, 1, "연출안 완료")
    return got


def run_motion_v2_mend(job, progress):
    """점검하기's asks: the ways to mend what was found (motion_v2.ask_tips), or those picked made (ask_fix). JobFailed (Korean) as run_motion_v2."""
    inputs = create_inputs.pop(job["id"], None)
    if inputs is None:
        raise JobFailed("요청 내용을 찾지 못했습니다. 다시 해 주세요")
    tips = job["action"] == "motionv2tips"
    progress(0, 1, "Claude가 추천을 쓰는 중" if tips else "Claude가 고치는 중")
    try:
        got = (motion_v2.ask_tips if tips else motion_v2.ask_fix)(**inputs)
    except ai_client.Stopped:
        raise
    except ai_client.MotionAIError as e:
        raise JobFailed(f"Claude에게 답을 받지 못했습니다: {e}") from None
    except ValueError as e:
        raise JobFailed(f"AI의 답을 쓸 수 없습니다({e}). 다시 해 주세요") from None
    job["usage"] = got["usage"]
    progress(1, 1, "완료")
    return got


def save_motion_v2(body):
    """POST /api/motion-v2/save -> motion_v2.save."""
    return motion_v2.save(body)


def link_motion_v2(body):
    """POST /api/motion-v2/link {"url"} -> what is there, for the maker to attach (ref_link.fetch)."""
    import ref_link
    return ref_link.fetch(body.get("url") if isinstance(body, dict) else None)


def trash_motion_v2(body):
    """POST /api/motion-v2/trash -> motion_v2.trash; into the release only once its 출시 점검 is passed."""
    page = rig_page()
    if isinstance(body, dict) and body.get("do") == "release":
        release_gate.allow(body.get("name"), body.get("ok"), page)
    got = motion_v2.trash(body)
    return {**got, "motions": release_gate.with_state(got["motions"], page)}


def rig_page():
    """The 리깅 테스트's page as the checks open it."""
    return own_rig_page() if app_paths.in_app_data() else RIG_TEST_PAGE


def clean_outfits_request(body):
    """POST /api/motion-v2/outfits' body: a motion being made (motion_outfits.clean_request), or {"name"}: 출시 점검 of one kept, in every outfit."""
    if not isinstance(body, dict) or "name" not in body:
        return motion_outfits.clean_request(body)
    motion = release_gate.motion_of(body["name"])
    return {"motion": motion, "whole": True, "worn": "", "release": motion["name"]}


def run_motion_outfits(job, progress):
    asked, page = create_inputs.pop(job["id"]), rig_page()
    marked = asked.get("release") and release_gate.mark(asked["motion"], page)  # (as it was when asked: one changed meanwhile is to be checked again)
    rows = motion_outfits.check(asked, page, progress, job_stops.setdefault(job["id"], threading.Event()))
    if not marked:
        return rows
    release_gate.keep(asked["release"], marked, rows)
    return release_gate.told(asked["motion"], page)


STOPPABLE = ("motionv2", "motionv2plan", "motionoutfits", "motionv2tips", "motionv2fix", "wordsmake")  # the maker's jobs it can stop (중지)
job_stops = {}                            # job id -> threading.Event: set, it stops (ai_client.stopper, motion_outfits.check)


def cancel_motion_v2(body):
    """POST /api/motion-v2/cancel {"job"} -> {"state"}: a v2 make or plan stopped. One still queued never runs; one
    running is stopped (claude -p killed, the API's stream closed) and waited for a moment, so the AI's queue takes the
    next at once. One already ended is left as it is. ValueError (400) for no such job or one of another kind."""
    job_id = body.get("job") if isinstance(body, dict) else None
    job = jobs.get(job_id) if isinstance(job_id, str) else None
    if not job or job["action"] not in STOPPABLE:
        raise ValueError("멈출 작업이 없습니다")
    with lock:
        if job["state"] == "queued":
            job.update(state="stopped", finished=time.time(), message="멈춤")
            create_inputs.pop(job_id, None)
        stop = job_stops.setdefault(job_id, threading.Event())
    stop.set()
    deadline = time.time() + 5
    while job["state"] == "running" and time.time() < deadline:
        time.sleep(0.05)
    return {"state": job["state"]}


def run_item_plan(job, progress):
    """An item plan job: the item drawn with its elements numbered (item_brief.item_picture), the AI asked once
    (ai_client.ask_item_plan, with the card to refine and its request), the answer cleaned (item_plan.clean_plan) and,
    to refine with the same request, what the designer did not comment on put back (item_plan.keep_uncommented) ->
    {"item", "plan", "fixes", "usage", "mode", "request", "draftId"} (the plan kept as a version: keep_item_draft, from
    the version the body named). JobFailed (Korean) when the AI could not be asked or its answer is no plan (the usage
    on the job all the same)."""
    inputs = create_inputs.pop(job["id"], None)
    if inputs is None:
        raise JobFailed("요청 내용을 찾지 못했습니다. 다시 해 주세요")
    catalog = Catalog()
    item, slot, card = inputs["item"], inputs["slot"], inputs["card"]
    progress(0, 2, "Claude에게 아이템 연출안을 묻는 중")
    layers = item_layers(catalog, slot, item)
    elements = item_brief.elements_of(layers)
    hair = slot == hair_motion.HAIR_SLOT
    rules = hair_motion.settings_for(item) if hair else accessories.load().get(item, {})
    places = hair_places(catalog, item, layers) if hair else None
    picture = item_brief.item_picture(catalog, slot, item, elements)
    try:
        if hair:
            got = ai_client.ask_hair_plan(inputs["request"], item, places, rules, picture, card, inputs["cardRequest"])
        else:
            got = ai_client.ask_item_plan(inputs["request"], item, layers, rules, picture, card, inputs["cardRequest"])
    except ai_client.MotionAIError as e:
        raise JobFailed(f"Claude에게 연출안을 받지 못했습니다: {e}") from None
    job["usage"] = got["usage"]
    progress(1, 2, "받은 연출안을 검사하는 중")
    try:
        plan, fixes = hair_plan.clean_plan(got["plan"], places, rules) if hair else \
            item_plan.clean_plan(got["plan"], elements, rules)
    except ValueError:
        raise JobFailed("AI가 준 연출안을 쓸 수 없습니다. 다시 물어 주세요") from None
    if card is not None:
        same = (inputs["cardRequest"] or inputs["request"]).strip() == inputs["request"].strip()
        plan = item_plan.keep_uncommented(plan, card, same)
    draft_id = keep_item_draft(item, slot, plan, request=inputs["request"], kind="plan", from_id=inputs.get("from"))
    progress(2, 2, "연출안 완료")
    return {"item": item, "plan": plan, "fixes": fixes, "usage": got["usage"], "mode": got["mode"],
            "request": inputs["request"], "draftId": draft_id}


# 편집 탭's names of the item slots (catalog tabs), as the history tab says an item's work
ITEM_SLOT_LABELS = {"bditem": "백아이템", "bddeco": "아이템", "headwear": "헤드웨어", "headitem": "헤드템", "faceitem": "페이스템",
                    "hair": "헤어"}
ITEM_DRAFT_KINDS = ("plan", "save")
item_drafts_lock = threading.Lock()  # (a version written and the oldest pruned: one at a time)


def keep_item_draft(item, slot, plan, *, request, kind, from_id):
    """An item's version written to ITEM_DRAFTS_DIR: {"id", "item", "slot", "created", "request", "plan" (cleaned),
    "from", "kind": "plan" (asked or refined) | "save", "catalogVersion": the catalog version in use (the versions
    are shared by all of them: 이력 says one made in another)} -> its id, or None when it could not be written (what it
    keeps goes on all the same). "from" is from_id when that is a version kept of the same item, else None (a work never
    mixes items). Only the ITEM_DRAFTS_KEPT newest are kept."""
    was = None
    if isinstance(from_id, str) and DRAFT_ID.fullmatch(from_id):
        try:
            was = json.loads((ITEM_DRAFTS_DIR / f"{from_id}.json").read_text())
        except (OSError, ValueError):
            was = None
    draft_id = uuid.uuid4().hex[:12]
    record = {"id": draft_id, "item": item, "slot": slot, "created": time.time(), "request": request, "plan": plan,
              "from": from_id if isinstance(was, dict) and was.get("item") == item else None, "kind": kind,
              "catalogVersion": catalog_store.active_name()}
    try:
        with item_drafts_lock:
            ITEM_DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
            path = ITEM_DRAFTS_DIR / f"{draft_id}.json"
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(record, ensure_ascii=False))
            tmp.replace(path)
            kept = sorted(ITEM_DRAFTS_DIR.glob("*.json"), key=lambda q: q.stat().st_mtime, reverse=True)
            for old in kept[ITEM_DRAFTS_KEPT:]:
                old.unlink(missing_ok=True)
    except OSError:
        traceback.print_exc()
        return None
    return draft_id


def listed_item_draft(path):
    """{"id", "created", "request", "item", "slot", "slotLabel", "from", "kind", "catalogVersion"} of a kept version
    for the history list, or None for a file that is not one ("catalogVersion" None for one kept without it or with
    what is not a name). Its words are as kept: the page escapes them."""
    try:
        draft = json.loads(path.read_text())
        created = draft.get("created")
        if not isinstance(created, (int, float)) or isinstance(created, bool):
            created = path.stat().st_mtime
    except (OSError, ValueError, AttributeError):
        return None
    item, slot, request = draft.get("item"), draft.get("slot"), draft.get("request")
    if not isinstance(item, str) or slot not in ITEM_SLOT_LABELS or not isinstance(draft.get("plan"), dict) \
            or draft.get("kind") not in ITEM_DRAFT_KINDS:
        return None
    return {"id": path.stem, "created": created, "item": item, "slot": slot, "slotLabel": ITEM_SLOT_LABELS[slot],
            "request": " ".join(request.split())[:DRAFT_LIST_REQUEST] if isinstance(request, str) else "",
            "from": draft["from"] if isinstance(draft.get("from"), str) else None, "kind": draft["kind"],
            "catalogVersion": draft["catalogVersion"] if isinstance(draft.get("catalogVersion"), str) else None}


def list_item_drafts():
    """GET /api/item-drafts -> {"works": [{"drafts": [...]}], "kept": ITEM_DRAFTS_KEPT}: the kept versions
    (listed_item_draft) by work, as list_drafts lists the maker's drafts (works_of)."""
    try:
        paths = [q for q in ITEM_DRAFTS_DIR.glob("*.json") if DRAFT_ID.fullmatch(q.stem)]
    except OSError:
        paths = []
    return {"works": works_of([d for d in map(listed_item_draft, paths) if d is not None]), "kept": ITEM_DRAFTS_KEPT}


def read_item_draft(draft_id):
    """GET /api/item-drafts/<id>: a kept version as it was written. ValueError (Korean) for an id that is not one (400)
    and a version not kept or not read (404)."""
    if not isinstance(draft_id, str) or not DRAFT_ID.fullmatch(draft_id):
        raise ValueError("버전 id가 올바르지 않습니다")
    try:
        draft = json.loads((ITEM_DRAFTS_DIR / f"{draft_id}.json").read_text())
    except FileNotFoundError:
        raise ValueError(f"버전을 찾지 못했습니다 (최근 {ITEM_DRAFTS_KEPT}개만 남습니다)") from None
    except (OSError, ValueError):
        raise ValueError("버전 파일을 읽지 못했습니다") from None
    if not isinstance(draft, dict) or not isinstance(draft.get("plan"), dict):
        raise ValueError("버전 파일을 읽지 못했습니다")
    return draft


def clean_version_from(body):
    """A body's "from" (the version the card came from): None, or a string (a version not kept is noted as none)."""
    got = body.get("from")
    if got is not None and not isinstance(got, str):
        raise ValueError("from은 버전 id(글)여야 합니다")
    return got


ITEM_BOX_MARGIN, ITEM_BOX_MARGIN_MIN = 0.25, 40   # the item alone's area: around its elements, a quarter of its longer side (40 px at least)


ITEM_BOX_STEP = 2  # every other frame drawn to find how far the item goes (its moves are slow: none slips between)


def drawn_box(lottie, step=ITEM_BOX_STEP):
    """[x0, y0, x1, y1] (canvas px) around all the Lottie draws over its frames (every `step`th, by rlottie: what the
    GIF export draws), None when it draws nothing or cannot be drawn: how far an item alone goes while it moves (a
    whirl, a swing reach past its elements' boxes at rest)."""
    try:
        from rlottie_python import LottieAnimation
        animation = LottieAnimation.from_data(json.dumps(lottie, separators=(",", ":")))
        if not animation.animation_p:
            return None
        ip, op = int(lottie.get("ip", 0)), int(lottie["op"])
        box = None
        for n in range(0, max(op - ip, 1), step):
            got = animation.render_pillow_frame(frame_num=n).split()[3].getbbox()
            if got:
                box = list(got) if box is None else [min(box[0], got[0]), min(box[1], got[1]),
                                                     max(box[2], got[2]), max(box[3], got[3])]
        return box
    except Exception:  # noqa: BLE001 - only the area is lost (the elements' boxes are used): the trace in the log
        traceback.print_exc()
        return None


def item_box(layers, drawn=None):
    """The area the item editor shows the item alone in: the box around its drawn elements (item_layers; a group's own
    box is not drawn) and around what it draws while it moves (`drawn`: drawn_box), each side out by ITEM_BOX_MARGIN
    of its longer side (ITEM_BOX_MARGIN_MIN px at least), kept in the canvas -> [x0, y0, x1, y1] in whole px."""
    from catalog_scene import CANVAS
    boxes = [e["box"] for layer in layers for e in layer["elements"] if not e.get("group")] + ([drawn] if drawn else [])
    if not boxes:
        return [0, 0, *CANVAS]
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
    pad = max(ITEM_BOX_MARGIN * max(x1 - x0, y1 - y0), ITEM_BOX_MARGIN_MIN)
    return [max(0, math.floor(x0 - pad)), max(0, math.floor(y0 - pad)),
            min(CANVAS[0], math.ceil(x1 + pad)), min(CANVAS[1], math.ceil(y1 + pad))]


def _shifted(prop, d):
    """A position property moved by d (x, y): a fixed value, keyframes (their "s" and "e"), or one axis' own (d a number)."""
    def move(v):
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return v + d
        if isinstance(v, list) and v and not isinstance(d, (list, tuple)):
            return [v[0] + d, *v[1:]]
        if isinstance(v, list) and len(v) >= 2:
            return [v[0] + d[0], v[1] + d[1], *v[2:]]
        return v
    if prop.get("a") == 1:
        return {**prop, "k": [{**k, **{key: move(k[key]) for key in ("s", "e") if key in k}} if isinstance(k, dict) else k
                              for k in prop.get("k", [])]}
    return {**prop, "k": move(prop.get("k"))}


def crop_lottie(lottie, box):
    """A new Lottie of `lottie` cut to box [x0, y0, x1, y1] (canvas px): its size the box's, and the layers with no
    parent (the bones the rest hang on) moved by (-x0, -y0), their position fixed, keyframed or split in x and y. No
    precomp (lottie_compat would refuse it at the export)."""
    out = copy.deepcopy(lottie)
    x0, y0, x1, y1 = box
    out["w"], out["h"] = x1 - x0, y1 - y0
    for layer in out.get("layers", []):
        if "parent" in layer or not isinstance(layer.get("ks"), dict) or not isinstance(layer["ks"].get("p"), dict):
            continue
        p = layer["ks"]["p"]
        if p.get("s") is True:
            layer["ks"]["p"] = {**p, "x": _shifted(p["x"], -x0), "y": _shifted(p["y"], -y0)}
        else:
            layer["ks"]["p"] = _shifted(p, (-x0, -y0))
    return out


def item_motion_preview(body):
    """POST /api/item-motion/preview {"item", "plan" or "rules", "selection", "alone"?} -> {"lottie", "frames",
    "missing", "made", "fixes", "rules", "box"}: the selection's face, skin and hair (ITEM_AVATAR_SLOTS) and the
    required slots it fills, with the item alone, the item moving by those settings (saved or not:
    catalog_rig.item_preview), the rest at rest; the avatar's other items made first when they are not (as the maker's
    preview), "box" the whole canvas. With "alone": true the item by itself, nothing made, cut to its area (item_box,
    crop_lottie), "box" that area."""
    if not isinstance(body, dict):
        raise ValueError("요청은 JSON 객체여야 합니다")
    alone = body.get("alone", False)
    if not isinstance(alone, bool):
        raise ValueError("alone은 true 또는 false여야 합니다")
    catalog = Catalog()
    item = body.get("item")
    slot = item_slot(catalog, item)
    if slot == hair_motion.HAIR_SLOT:
        return hair_motion_preview(catalog, item, body, alone)
    rules, fixes, _ = item_rules_of_body(catalog, slot, item, body)
    selection = clean_draft_selection(body.get("selection"))
    avatar = {k: v for k, v in selection.items() if k not in ITEM_SLOTS}
    made = []
    if not alone:
        with stage("ensure"):
            made = ensure_items(catalog, [avatar], "아이템 움직임 준비")
    with item_motion_lock, stage("compose"):
        if acting_state["head_box"] is None:
            acting_state["head_box"] = catalog_rig.reference_head_box(catalog)
        lottie, missing = catalog_rig.item_preview(catalog, {**avatar, slot: item}, slot, item, rules,
                                                   acting_state["head_box"], ITEM_PREVIEW_WORK, alone=alone)
    from catalog_scene import CANVAS
    box = [0, 0, *CANVAS]
    if alone:
        box = item_box(item_layers(catalog, slot, item), drawn_box(lottie) if lottie else None)
        if lottie:
            lottie = crop_lottie(lottie, box)
    return {"lottie": lottie, "frames": catalog_rig.ITEM_PREVIEW_FRAMES, "missing": missing,
            "made": ["/".join(s) for s in made], "fixes": fixes, "rules": rules, "box": box}


def write_accessory_parts(config):
    """The version folder's accessory_parts.json (accessories.ACCESSORY_PARTS) written as it is kept: an item a line,
    in the order given."""
    lines = [f" {json.dumps(item)}: {json.dumps(rules, ensure_ascii=False)}" for item, rules in config.items()]
    path = accessories.ACCESSORY_PARTS
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text("{\n" + ",\n".join(lines) + "\n}\n")
    tmp.replace(path)


def mark_item_reviewed(key):
    """catalog_store.mark_reviewed for a save whose settings are written already (the caller holds item_motion_lock): a
    mark that cannot be written (a full disk) is said in the log and the save goes on to its generate job, never a 500
    over settings that are kept. The item then shows 「다시 맞춰야 함」 once more, till its next save."""
    try:
        catalog_store.mark_reviewed(key)
    except OSError:
        traceback.print_exc()


def item_motion_save(body):
    """POST /api/item-motion/save {"item", "plan" or "rules", "request"?, "from"?} -> {"item", "rules", "fixes", "job",
    "draftId", "plan" (the card as saved: item_rules_of_body's; None for "rules")}: the item's settings (item_rules_of_body) written
    to the version folder's accessory_parts.json as cleaned (clean_item_rules; {} takes the item out of it), and the item rigged
    again for every motion (a generate job, forced: its bones are not what its fragments were made with; the
    manifest's accessories and their tracks are written again by it). A plan saved is kept as a version of kind "save"
    (keep_item_draft: the request it was asked with, the version it came from; "draftId" None when it was not written,
    and for "rules")."""
    if not isinstance(body, dict):
        raise ValueError("요청은 JSON 객체여야 합니다")
    catalog = Catalog()
    item = body.get("item")
    slot = item_slot(catalog, item)
    request, from_id = body.get("request", ""), clean_version_from(body)
    if not isinstance(request, str) or len(request) > CREATE_REQUEST_MAX:
        raise ValueError(f"request는 그 연출안을 받은 요청 글이어야 합니다 ({CREATE_REQUEST_MAX}자까지)")
    if slot == hair_motion.HAIR_SLOT:
        return hair_motion_save(catalog, item, body, request, from_id)
    rules, fixes, plan = item_rules_of_body(catalog, slot, item, body, saving=True)
    with item_motion_lock:
        config = accessories.load(accessories.ACCESSORY_PARTS)
        if rules:
            config[item] = rules
        else:
            config.pop(item, None)
        with rig_test_lock:  # (both at once: the rig before, drawn with the settings after, would be kept as theirs)
            write_accessory_parts(config)
            rig_test_state["rigs"].pop((slot, item), None)  # (파츠 v2's: rigged with the settings before; a hair's are read a call)
        mark_item_reviewed(f"{slot}/{item}")  # (settings saved, or taken out: looked at in this version)
    job = new_job([(slot, item)], None, True, f"아이템 움직임 저장: {item}")
    draft_id = keep_item_draft(item, slot, plan, request=request.strip(), kind="save", from_id=from_id) \
        if plan is not None else None
    return {"item": item, "rules": rules, "fixes": fixes, "job": summary(job), "draftId": draft_id, "plan": plan}


# ---------------------------------------------------------------- 헤어 tab: a hair's bending (hair_motion, hair_plan)
def hair_places(catalog, item, layers=None):
    """{"front" / "back": [element numbers]} of the hair's parts that bend (hair_motion.parts_of): the elements of
    their layers, numbered as item_brief.elements_of numbers the hair's (the preview's boxes, the AI's picture)."""
    elements = item_brief.elements_of(layers if layers is not None else item_layers(catalog, hair_motion.HAIR_SLOT, item))
    out = {}
    for part, keys in hair_motion.parts_of(hair_motion.catalog_points(catalog, item)).items():
        numbers = [e["n"] for e in elements if e["layer"] in keys]
        if numbers:
            out[part] = numbers
    return out


def hair_motion_info(catalog, item):
    """POST /api/item-motion/item for a hair -> {"item", "slot": "hair", "settings" (hair_motion.settings_for),
    "saved" (whether the file has it), "places" (hair_places: none for a hair too short to bend), "layers",
    "elements", "plan" (its settings as a plan: hair_plan.plan_of_settings, cleaned), "box" (item_box of its layers: its
    still picture's area while its preview is made), "motions" ([{"name", "label"}]
    the studio's: what it may be previewed in), "motion" (HAIR_PREVIEW_MOTION), "mid"}."""
    layers = item_layers(catalog, hair_motion.HAIR_SLOT, item)
    places = hair_places(catalog, item, layers)
    settings = hair_motion.settings_for(item)
    plan, _ = hair_plan.clean_plan(hair_plan.plan_of_settings(settings, places), places, settings)
    labels = catalog_rig.motion_labels()
    motions = [{"name": name, "label": str(labels[name][1]) if labels.get(name) else name}
               for name in catalog_rig.all_motions()]
    return {"item": item, "slot": hair_motion.HAIR_SLOT, "settings": settings, "saved": item in hair_motion.load(),
            "places": places, "layers": layers, "elements": item_brief.elements_of(layers), "plan": plan,
            "box": item_box(layers),
            "motions": motions, "motion": HAIR_PREVIEW_MOTION, "mid": accessories.MID_X}


def hair_settings_of_body(catalog, item, body, saving=False):
    """(the hair's settings of a preview's or a save's body, what was fitted, the plan as these settings are or None):
    its "plan" turned into settings (hair_plan.clean_plan over the hair's saved settings, then settings_of_plan; a
    plan saved must have every ask's way picked: item_plan.plan_block), else its "settings" (hair_motion.clean_settings).
    ValueError (Korean) otherwise."""
    if "plan" in body:
        places = hair_places(catalog, item)
        plan, fixes = hair_plan.clean_plan(body["plan"], places, hair_motion.settings_for(item))
        stop = item_plan.plan_block(plan) if saving else ""
        if stop:
            raise ValueError(stop)
        settings = hair_plan.settings_of_plan(plan, places)
        # (what was taken out goes, but a follow turned off: it stays on the card, taken out, to turn on again)
        kept = [i for i in plan["items"] if not i["removed"] or i["kind"] == "follow"]
        as_saved, _ = hair_plan.clean_plan({**plan, "items": kept}, places, settings)
        return settings, fixes, as_saved
    return hair_motion.clean_settings(body.get("settings")), [], None


def hair_motion_preview(catalog, item, body, alone):
    """POST /api/item-motion/preview for a hair {"item", "plan" or "settings", "motion"? (a motion of the studio's,
    HAIR_PREVIEW_MOTION when none), "selection", "alone"?} -> {"lottie", "frames", "missing", "made", "fixes",
    "settings", "box"}: the selection's face, skin and hair slots with this hair, moving by the motion, the hair bending
    by those settings (catalog_rig.hair_preview: live, as acting composes); the avatar's items made first when they
    are not. With "alone" the hair by itself, cut to its area (item_box, crop_lottie)."""
    settings, fixes, _ = hair_settings_of_body(catalog, item, body)
    name = body.get("motion", HAIR_PREVIEW_MOTION)
    motions = catalog_rig.all_motions()
    if not isinstance(name, str) or name not in motions:
        raise ValueError("프리뷰 모션을 찾지 못했습니다: 스튜디오의 모션 이름이어야 합니다")
    motion = motions[name]
    selection = clean_draft_selection(body.get("selection"))
    chosen = {**{k: v for k, v in selection.items() if k not in ITEM_EDIT_SLOTS}, hair_motion.HAIR_SLOT: item}
    with stage("ensure"):
        made = ensure_items(catalog, [chosen], "헤어 움직임 준비")
    with acting_lock, stage("compose"):
        if acting_state["head_box"] is None:
            acting_state["head_box"] = catalog_rig.reference_head_box(catalog)
        lottie, missing = catalog_rig.hair_preview(catalog, chosen, item, settings, motion, acting_state["head_box"],
                                                   acting_state["rigs"], alone=alone)
    from catalog_scene import CANVAS
    box = [0, 0, *CANVAS]
    if alone:
        box = item_box(item_layers(catalog, hair_motion.HAIR_SLOT, item), drawn_box(lottie) if lottie else None)
        if lottie:
            lottie = crop_lottie(lottie, box)
    return {"lottie": lottie, "frames": motion.frames, "missing": missing, "made": ["/".join(s) for s in made],
            "fixes": fixes, "settings": settings, "box": box}


def hair_motion_save(catalog, item, body, request, from_id):
    """POST /api/item-motion/save for a hair -> {"item", "settings", "fixes", "job", "draftId", "plan"}: its settings
    (hair_settings_of_body) written to the version folder's hair_motion.json (hair_motion.save_settings: the defaults take it out),
    the hair rigged again for every motion (a generate job, forced), a plan saved kept as a version of kind "save"."""
    settings, fixes, plan = hair_settings_of_body(catalog, item, body, saving=True)
    with item_motion_lock:
        hair_motion.save_settings(item, settings)
        mark_item_reviewed(f"{hair_motion.HAIR_SLOT}/{item}")
    job = new_job([(hair_motion.HAIR_SLOT, item)], None, True, f"헤어 움직임 저장: {item}")
    draft_id = keep_item_draft(item, hair_motion.HAIR_SLOT, plan, request=request.strip(), kind="save",
                               from_id=from_id) if plan is not None else None
    return {"item": item, "settings": settings, "fixes": fixes, "job": summary(job), "draftId": draft_id, "plan": plan}


def write_lines(body):
    """POST /api/acting/write: a new monologue on an acting sample's theme by the on-device models
    (dialogue_writer: WRITER_URL writes, ACTING_URL tags) -> {"lines", "tagged"}; ValueError for an unknown
    sample, dialogue_writer.WriterUnavailable without the writer."""
    import dialogue_writer
    sample_id = body.get("sample") if isinstance(body, dict) else None
    samples = json.loads((ROOT / "catalog" / "acting_samples.json").read_text())["samples"]
    sample = next((s for s in samples if s["id"] == sample_id), None)
    if not sample:
        raise ValueError(f"unknown sample: {sample_id!r}")
    got = dialogue_writer.write(sample)
    return {"lines": [{"speaker": l["speaker"], "text": l["text"]} for l in got["lines"]], "tagged": got["tagged"]}


CHAT_RATES = (5.0, 20.0)  # syllables a second a chat may be said at


def unmade_items(catalog, selections, manifest):
    """The items of the selections the live acting cannot draw yet: no static fragment, or a face not rigged to
    talk (catalog_rig.live_compose leaves them out)."""
    shared = catalog_rig.shared_rigs(catalog)
    out = []
    for selection in selections:
        for slot, item in catalog.selected_items(selection):
            src = catalog_rig.rig_source(shared, slot, item)
            entry = manifest["items"].get("/".join(src), {})
            unmade = not catalog_rig.static_path(*src).exists() or "error" in entry or not entry.get("static")
            if slot == catalog_rig.FACE_SLOT and not any(entry.get("motions", {}).get(m, {}).get("own")
                                                         for m in catalog_rig.LIVE_REFERENCE):
                unmade = True
            if unmade and src not in out:
                out.append(src)
    return out


def ensure_items(catalog, selections, label):
    """Make what the avatars need for the live acting (every item's static look, and the talk: it rigs the face
    live), as a job in the queue so it never runs alongside another; back when done. Not on a store of an older
    format: making anything clears it, which only the 모션 tab's generate should do. -> the items it made."""
    manifest = catalog_rig.load_manifest()
    if "previousFormat" in manifest:
        return []
    todo = unmade_items(catalog, selections, manifest)
    if not todo:
        return []
    job = new_job(todo, ["talk"], False, label)
    deadline = time.time() + FACE_WAIT
    while job["state"] in ("queued", "running") and time.time() < deadline:
        time.sleep(0.2)
    return todo


def prepare_chat(body):
    """POST /api/chat/prepare: both avatars made for the chat (ensure_items) and rigged for the live acting (a word
    acted once: the rigs stay in the server), so the first message plays at once. -> {"made", "missing"}."""
    import acting
    if not isinstance(body, dict):
        raise ValueError("a JSON object")
    avatars = {who: clean_selection(body.get(who), who) for who in ("me", "other")}
    catalog = Catalog()
    made = ensure_items(catalog, list(avatars.values()), "채팅 아바타 준비")
    missing = []
    with acting_lock:
        if acting_state["head_box"] is None:
            acting_state["head_box"] = catalog_rig.reference_head_box(catalog)
        motions = acting.chat_motions({"lines": [{"who": "me", "text": "음"}]})
        for who, (motion, _) in motions.items():
            _, got = catalog_rig.live_compose(catalog, avatars[who], motion, acting_state["head_box"],
                                              acting_state["rigs"], acting=True)
            missing += [m for m in got if m not in missing]
    return {"made": ["/".join(i) for i in made], "missing": missing}


def clean_selection(selection, name):
    if not isinstance(selection, dict) or not all(isinstance(k, str) and (v is None or isinstance(v, str))
                                                  for k, v in selection.items()):
        raise ValueError(f"{name} must be {{slot: item id or null}}")
    return selection


def clean_chat(body):
    """({"me": selection, "other": selection}, [(who, text or None, direction or None)], rate) of a POST /api/chat
    body; ValueError if not one. A message is a text, a direction ({"who", "direct"}: acted without words), or a
    wait ({"wait": s}: no message for that long; told as (None, None, {"wait": s}))."""
    import acting
    if not isinstance(body, dict):
        raise ValueError("a JSON object")
    avatars = {who: clean_selection(body.get(who), who) for who in ("me", "other")}
    messages = body.get("messages")
    if not isinstance(messages, list) or not 0 < len(messages) <= MAX_LINES:
        raise ValueError(f"messages: 1 to {MAX_LINES}")
    clean, shape = [], 'each message: {"who": "me" | "other", "text": "..."} or {"who", "direct": {...}}'
    for m in messages:
        if isinstance(m, dict) and "wait" in m:  # no message for a while: both avatars wait (acting.clean_wait)
            if set(m) != {"wait"}:
                raise ValueError('a wait is {"wait": seconds} alone')
            clean.append((None, None, {"wait": acting.clean_wait(m["wait"])}))
            continue
        if not isinstance(m, dict) or m.get("who") not in ("me", "other"):
            raise ValueError(shape)
        if "direct" in m:  # (acting.clean_direction says what a direction may be)
            if "text" in m:
                raise ValueError("a message is a text or a direction, not both")
            acting.clean_direction(m["direct"])
            clean.append((m["who"], None, m["direct"]))
            continue
        if not isinstance(m.get("text"), str):
            raise ValueError(shape)
        clean.append((m["who"], m["text"][:MAX_TEXT], None))
    rate = body.get("rate")
    rate = max(CHAT_RATES[0], min(CHAT_RATES[1], float(rate))) if isinstance(rate, (int, float)) \
        and not isinstance(rate, bool) else None
    return avatars, clean, rate


LOOK_LABELS = {"front": "정면", "up": "위", "down": "아래", "left": "왼쪽", "right": "오른쪽", "up_left": "왼쪽위",
               "up_right": "오른쪽위", "down_left": "왼쪽아래", "down_right": "오른쪽아래", "other": "상대"}


HEAD_LABELS = {"nod": "끄덕임", "shake": "도리도리", "bow": "꾸벅", "tilt": "갸웃", "tilt_left": "갸웃(왼쪽)",
               "tilt_right": "갸웃(오른쪽)"}
PRESET_GROUPS = {"idle": "대기", "event": "이벤트", "motion": "모션"}


def chat_options():
    """GET /api/chat/options: what a direction of the 채팅 tab is put together from (acting.clean_direction), each
    with its name in Korean: {"feelings", "looks", "heads", "gestures", "marks"}; where each named look is
    ("places": name -> [x, y], acting.DIRECT_LOOKS); and the presets to start from
    (catalog/direction_presets.json: "presets", their groups' names in "groups")."""
    import acting
    labels = mark_names()
    return {"feelings": {k: v for k, v in acting.LABELS.items() if k != "neutral"}, "looks": LOOK_LABELS,
            "heads": {h: HEAD_LABELS[h] for h in acting.DIRECT_HEADS},
            "gestures": {g: name for g, name in gesture_names().items() if g in acting.DIRECT_GESTURES},  # (with the motions whole)
            "marks": {m: labels.get(m, m) for m in acting.MARK_CLIPS},
            "places": {name: list(xy) for name, xy in acting.DIRECT_LOOKS.items()},  # (where on the page's pad)
            "presets": acting.DIRECT_PRESETS, "groups": PRESET_GROUPS}


def interrupt_at(body):
    """The time (s) a POST /api/chat body interrupts the chat at, or None; ValueError if it is no time."""
    import math
    at = body.get("interruptAt") if isinstance(body, dict) else None
    if at is None:
        return None
    if isinstance(at, bool) or not isinstance(at, (int, float)) or not math.isfinite(at) or at < 0:
        raise ValueError("interruptAt: seconds into the chat")
    return float(at)


def interrupt_blend(body):
    """The time (s) a POST /api/chat body blends an interrupted chat into waiting over, or None (the rules' own);
    ValueError if it is no time (chat_interrupt.interrupted says what it may be)."""
    blend = body.get("interruptBlend") if isinstance(body, dict) else None
    if blend is not None and (isinstance(blend, bool) or not isinstance(blend, (int, float))):
        raise ValueError("interruptBlend: seconds")
    return blend


def chat(body):
    """Both avatars of a chat acting it (acting.chat_motions): {"me": {"lottie", "missing"}, "other": {...},
    "duration", "lines": [{"who", "text", "blocked", "label", "t0", "t1", "chars"}]}. Each message is classified
    first (chat_classify: the acting model at ACTING_URL, else the actor's rules); a message the filter holds
    back is shown, not acted.

    With "interruptAt" (s): the acting interrupted there, both avatars going over to waiting over "interruptBlend" s
    (else the rules' INTERRUPT_BLEND). Only the moments around the cut are made (chat_interrupt.interrupted with
    LEAD: a second of the acting, the blend, the waiting), and the chat is not classified or acted again when it is
    the one acted last: the studio shows a held frame while it waits. {"interrupted": {"at", "blend", "from": s on
    the chat's clock the animations begin at}} too, and the duration is where they end on that clock."""
    import acting
    import chat_classify
    import chat_interrupt
    avatars, messages, rate = clean_chat(body)
    at, blend = interrupt_at(body), interrupt_blend(body)
    gains = acting.clean_gains(body.get("gains"))  # (larger looks and head moves, to compare: none by default)
    key = json.dumps([messages, rate, body.get("atOnce") is True, gains], ensure_ascii=False)
    known = acting_state.get("chat")  # (the chat acted last: its labels and both avatars' motions)
    known = known if known and known["key"] == key else None
    # (each with the messages before it: the v2 model reads a plain "응." after a confession as it is meant. A
    # direction is no message: never classified, and no message's context)
    before = lambda n: [(w, t) for w, t, _ in messages[:n] if t is not None]  # noqa: E731
    labels = known["labels"] if known else [
        None if text is None else chat_classify.classify_message(text, context=[(w == who, t) for w, t in before(n)])
        for n, (who, text, _) in enumerate(messages)]
    lines = [dict(direct) if who is None else {"who": who, "direct": direct} if text is None else
             chat_classify.to_line(who, text, label) for (who, text, direct), label in zip(messages, labels)]
    acted = [n for n, line in enumerate(lines) if not line.get("blocked")]
    script = {"lines": [lines[n] for n in acted], "rate": rate,
              "at_once": body.get("atOnce") is True,  # (each message's text shown whole: a long one acted in short)
              **({"gains": gains} if gains else {})}
    catalog = Catalog()
    ensure_items(catalog, list(avatars.values()), "채팅 아바타 준비")
    out, timed, idled = {}, {}, {}
    with acting_lock:
        if acting_state["head_box"] is None:
            acting_state["head_box"] = catalog_rig.reference_head_box(catalog)
        start = 0  # the chat's frame the animations begin at
        if not acted:
            motions = {}
        else:
            whole = known["motions"] if known else acting.chat_motions(script)
            if any(text is not None for _, text, _ in messages):  # (not a chat of no words: the waiting the page
                # shows once a chat has played through must not take the place of that chat, which may be interrupted)
                acting_state["chat"] = {"key": key, "labels": labels, "motions": whole}
            motions = whole
            if at is not None:  # (ValueError: a time outside the chat, a blend that is no length)
                motions = chat_interrupt.interrupted(script, at, blend=blend,
                                                     lead=chat_interrupt.LEAD, acted=whole)
                start = chat_interrupt.clip_start(at, chat_interrupt.LEAD)
        for who, (motion, perf) in motions.items():
            lottie, missing = catalog_rig.live_compose(catalog, avatars[who], motion, acting_state["head_box"],
                                                       acting_state["rigs"], acting=True)
            out[who] = {"lottie": lottie, "missing": missing}
            out["duration"] = perf.duration if at is None else (start + motion.frames) / motion.fps
            for line in perf.lines:  # each line as its speaker acted it (the times are the same on both sides)
                if line["speaker"] == "bot":
                    timed[acted[line["line"]]] = line
                if line.get("wait"):  # (what this avatar did by itself while it waited)
                    idled.setdefault(acted[line["line"]], {})[who] = line["idle"]
    said = []
    for n, ((who, text, direct), label) in enumerate(zip(messages, labels)):
        line = timed.get(n, {}) if acted else {}
        if who is None:  # a wait: its times, and what each avatar did by itself ({who: [[s, idle preset]]})
            said.append({"who": None, "wait": direct["wait"], "text": "", "blocked": False, "label": None, "ruled": [],
                         "idle": idled.get(n, {}), **{k: line[k] for k in ("t0", "t1") if k in line}})
            continue
        if text is None:  # a direction: told with its times (no words to say: no "chars")
            said.append({"who": who, "direct": direct, "text": "", "blocked": False, "label": None, "ruled": [],
                         **{k: line[k] for k in ("t0", "t1") if k in line}})
            continue
        said.append({"who": who, "text": line.get("text", text.strip()), "blocked": bool(lines[n].get("blocked")),
                     "label": label, "ruled": acting.rule_gestures(text),  # (what the word rules would gesture)
                     **{k: line[k] for k in ("t0", "t1", "chars", "acted") if k in line}})
    cut = {"interrupted": {"at": at, "blend": acting.INTERRUPT_BLEND if blend is None else blend,
                           "from": start / acting.FPS}} if at is not None and acted else {}
    return {**out, **cut, **({"gains": gains} if gains else {}), "lines": said, "emotions": acting.LABELS,
            "cues": acting.CUE_TAGS,
            "gestures": gesture_names(), "marks": mark_names(), "acts": acting.ACT_LABELS, "minP": sure_from()}


# ---------------------------------------------------------------- the outfits' values (의상 조정, 조각 수정)
# The outfits' values (each top's fit, each bottom's hip width and leg ranges, the pieces replaced) are git files, written
# where they are by the studio from a checkout. The app's are in its bundle: it keeps what it saves in one file of its
# data folder, {file's stem: {item: value, null for back to the default}}, over the bundle's item by item, so an outfit
# never touched there follows the app's next version; 작업 내보내기 takes that file out
outfit_values_lock = threading.Lock()


def outfits_file():
    return app_paths.data_path("outfit_values.json")


def outfits_saved():
    """Whether this studio may save them: not in the app when it has no data folder (it would write in its bundle)."""
    return not APP_MODE or app_paths.in_app_data()


def json_object(path):
    """The JSON object in a file; {} when there is no file or it is not one."""
    try:
        got = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return got if isinstance(got, dict) else {}


def outfit_values(path):
    """{item: value} of a git file of the outfits' values, with the app's own over it."""
    own = json_object(outfits_file()).get(path.stem) if app_paths.in_app_data() else None
    return {k: v for k, v in {**json_object(path), **(own if isinstance(own, dict) else {})}.items() if v is not None}


def write_outfit(path, saved, item):
    """`saved`, all of a file's values, with `item`'s just changed: written whole in git's file, or that item's alone in the
    app's own (none there once it is as the bundle's)."""
    if not app_paths.in_app_data():
        return write_json(path, dict(sorted(saved.items())))
    with outfit_values_lock:
        file, base = outfits_file(), json_object(path)
        own = json_object(file)
        mine = own.pop(path.stem, None)
        mine = mine if isinstance(mine, dict) else {}
        if saved.get(item) == base.get(item):
            mine.pop(item, None)
        else:
            mine[item] = saved.get(item)
        if mine:
            own[path.stem] = dict(sorted(mine.items()))
        if own:
            file.parent.mkdir(parents=True, exist_ok=True)
            write_json(file, own)
        else:
            file.unlink(missing_ok=True)


HIP_WIDTHS = ROOT / "tools" / "pose_rig_lab" / "hip_widths.json"  # (written by write_outfit, as the three below)
HIP_MODES = ("now", "match", "half", "orig")  # (none written: the page's default, half)
HIP_ITEM = re.compile(r"bottom/[A-Za-z0-9_]{1,40}")
hip_widths_lock = threading.Lock()


def hip_widths():
    """GET /api/rig-test/hips: {bottom: mode} as saved ({} when there is no file or it is not one)."""
    return {k: v for k, v in outfit_values(HIP_WIDTHS).items() if HIP_ITEM.fullmatch(k) and v in HIP_MODES}


def save_hip_width(body):
    """PUT /api/rig-test/hips {"item", "mode"}: a bottom's 엉덩이 폭 ("" takes it out: the default) -> all of them."""
    item, mode = (body.get("item"), body.get("mode")) if isinstance(body, dict) else (None, None)
    if not isinstance(item, str) or not HIP_ITEM.fullmatch(item):
        raise ValueError('item: "bottom/<아이템>"')
    if mode not in ("", *HIP_MODES):
        raise ValueError('mode: "", "now", "match", "half", "orig" 중 하나')
    with hip_widths_lock:
        saved = hip_widths()
        if mode:
            saved[item] = mode
        else:
            saved.pop(item, None)
        write_outfit(HIP_WIDTHS, saved, item)
    return saved


# the 리깅 테스트's 의상 조정 of each top: its length (normal: a long one to most tops' hem; tuck: into the bottom's waist) and
# its hem's width (bottom: as wide as the bottom), as the page saves them (the top's own, as the hips are the bottom's)
TOP_FITS = ROOT / "tools" / "pose_rig_lab" / "top_fits.json"
TOP_FIT_MODES = {"length": ("normal", "tuck"), "width": ("drawn", "bottom"), "skirt": ("out",)}  # ("" or none: length as drawn, width fitted by itself; not written)
TOP_ITEM = re.compile(r"top/[A-Za-z0-9_]{1,40}")
top_fits_lock = threading.Lock()


def top_fits():
    """GET /api/rig-test/top-fits: {top: {"length", "width", "skirt"}} as saved ({} when there is no file or it is not one)."""
    out = {}
    for item, fit in outfit_values(TOP_FITS).items():
        one = {k: fit[k] for k, modes in TOP_FIT_MODES.items() if isinstance(fit, dict) and fit.get(k) in modes}
        if TOP_ITEM.fullmatch(item) and one:
            out[item] = one
    return out


def clean_top_fit(fit):
    """A top's fit, checked, without what is as drawn. ValueError with the reason."""
    if not isinstance(fit, dict) or any(k not in TOP_FIT_MODES or v not in ("", *TOP_FIT_MODES[k]) for k, v in fit.items()):
        raise ValueError('fit: {"length": "" | "normal" | "tuck", "width": "" | "drawn" | "bottom", "skirt": "" | "out"}')
    return {k: fit[k] for k in TOP_FIT_MODES if fit.get(k)}


def save_top_fit(body):
    """PUT /api/rig-test/top-fits {"item", "fit"}: a top's own fit (none: back to as drawn) -> all of them."""
    item, fit = (body.get("item"), body.get("fit")) if isinstance(body, dict) else (None, None)
    if not isinstance(item, str) or not TOP_ITEM.fullmatch(item):
        raise ValueError('item: "top/<아이템>"')
    one = clean_top_fit({} if fit is None else fit)
    with top_fits_lock:
        saved = top_fits()
        if one:
            saved[item] = one
        else:
            saved.pop(item, None)
        write_outfit(TOP_FITS, saved, item)
    return saved


# the 리깅 테스트's 관절 허용 범위: each v2 joint's range, degrees turned from the rest pose (기본 대기), as the page saves it (② 공통 규칙). Read by
# the page only, for now: the v2 port to the pipeline and the engine will read this file (docs/parts-v2.md)
JOINT_RULES_V2 = ROOT / "tools" / "pose_rig_lab" / "joint_rules_v2.json"  # (every outfit's: the app only reads it)
RULE_BONES_V2 = ("torso", "head", "upperL", "foreL", "upperR", "foreR", "thighL", "calfL", "thighR", "calfR")
joint_rules_v2_lock = threading.Lock()


def clean_joint_rules_v2(rules):
    """{bone: [lo, hi]} of the v2 joints, degrees from the rest pose, checked (-180 ≤ lo ≤ hi ≤ 180, rounded to 0.5);
    None or {} for none. ValueError with the reason."""
    if rules is None or rules == {}:
        return None
    if not isinstance(rules, dict):
        raise ValueError("rules: {뼈: [최소, 최대]}")
    out = {}
    for bone, r in rules.items():
        if bone not in RULE_BONES_V2:
            raise ValueError(f"모르는 관절: {str(bone)[:40]}")
        if not (isinstance(r, list) and len(r) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in r)):
            raise ValueError(f"{bone}: [최소, 최대] 숫자 둘")
        lo, hi = (round(float(v) * 2) / 2 for v in r)
        if not -180 <= lo <= hi <= 180:
            raise ValueError(f"{bone}: -180 ≤ 최소 ≤ 최대 ≤ 180")
        out[bone] = [lo, hi]
    return {b: out[b] for b in RULE_BONES_V2 if b in out}


def joint_rules_v2():
    """GET /api/rig-test/rules: {bone: [lo, hi]} as saved, or None (no file, or not one)."""
    try:
        return clean_joint_rules_v2(json.loads(JOINT_RULES_V2.read_text()))
    except (OSError, ValueError):
        return None


def save_joint_rules_v2(body):
    """PUT /api/rig-test/rules {"rules"}: written (none: the file taken away) -> the rules now."""
    if not isinstance(body, dict) or "rules" not in body:
        raise ValueError("rules: {뼈: [최소, 최대]} 또는 null")
    rules = clean_joint_rules_v2(body["rules"])
    with joint_rules_v2_lock:
        if rules is None:
            JOINT_RULES_V2.unlink(missing_ok=True)
        else:
            tmp = JOINT_RULES_V2.with_suffix(".tmp")
            tmp.write_text(json.dumps(rules, ensure_ascii=False, indent=1) + "\n")
            tmp.replace(JOINT_RULES_V2)
    return rules


# the 리깅 테스트's 다리 허용 범위 of each skirt (의상 조정): its legs' ranges, degrees from the rest pose, as the page saves them;
# a skirt without its own takes the page's default (SKIRT_RULES)
ITEM_RULES_V2 = ROOT / "tools" / "pose_rig_lab" / "item_rules.json"
ITEM_RULE_BONES_V2 = ("thighL", "calfL", "thighR", "calfR")
item_rules_v2_lock = threading.Lock()


def item_rules_v2():
    """GET /api/rig-test/item-rules: {"bottom/<id>": {bone: [lo, hi]}} as saved ({} when there is no file or it is not one)."""
    out = {}
    for item, rules in outfit_values(ITEM_RULES_V2).items():
        try:
            one = clean_joint_rules_v2(rules)
        except ValueError:
            continue
        if HIP_ITEM.fullmatch(item) and one and set(one) <= set(ITEM_RULE_BONES_V2):
            out[item] = one
    return out


def clean_item_rules_v2(rules):
    """A bottom's leg ranges, checked (None for none). ValueError with the reason."""
    one = clean_joint_rules_v2(rules)
    if one and not set(one) <= set(ITEM_RULE_BONES_V2):
        raise ValueError("다리 관절만: " + ", ".join(ITEM_RULE_BONES_V2))
    return one


def save_item_rules_v2(body):
    """PUT /api/rig-test/item-rules {"item", "rules"}: a bottom's own leg ranges (null or {}: back to the default) -> all."""
    item, rules = (body.get("item"), body.get("rules")) if isinstance(body, dict) else (None, None)
    if not isinstance(item, str) or not HIP_ITEM.fullmatch(item):
        raise ValueError('item: "bottom/<아이템>"')
    one = clean_item_rules_v2(rules)
    with item_rules_v2_lock:
        saved = item_rules_v2()
        if one:
            saved[item] = one
        else:
            saved.pop(item, None)
        write_outfit(ITEM_RULES_V2, saved, item)
    return saved


# 반영하기 (the 리깅 tab) and 엔진 빌드's note: what is to be made again after a save. The engine's references note each source's hash (sources.json:
# every module and data file they were made from); the 리깅 테스트's page holds each saved file's text as it was built
ENGINE_SOURCES = ROOT / "engine" / "fixtures" / "out" / "sources.json"
RIG_TEST_PAGE = ROOT / "catalog" / "rig_test" / "index.html"
RIG_TEST_BUILD = ROOT / "tools" / "pose_rig_lab" / "build.py"
rig_test_build_lock = threading.Lock()


def reflect_info():
    """GET /api/rig/reflect: the engine's references' sources changed since they were made, and the 리깅 테스트's saved
    files its page has not got (each as build.py puts it in: the file's text, or its stand-in when there is none)."""
    import hashlib
    engine = {"checked": ENGINE_SOURCES.exists(), "changed": []}
    if engine["checked"]:
        try:
            files = json.loads(ENGINE_SOURCES.read_text()).get("files", {})
        except (OSError, ValueError):
            files, engine["checked"] = {}, False
        for name, noted in files.items():
            path = ROOT / name
            try:
                now = hashlib.sha1(path.read_bytes()).hexdigest()
            except OSError:
                now = None
            if now != noted:
                engine["changed"].append(name)
    try:
        page = RIG_TEST_PAGE.read_text()
    except OSError:
        page = ""
    stale = []
    for path, var, none in ((HIP_WIDTHS, "HIP_WIDTHS", None), (PART_OVERRIDES, "PART_OVERRIDES", "{}"),
                            (JOINT_RULES_V2, "JOINT_RULES_V2", "null"), (ITEM_RULES_V2, "ITEM_RULES", None),
                            (TOP_FITS, "TOP_FITS", None)):
        text = path.read_text() if path.exists() else none
        if text is not None and f"const {var} = {text}" not in page:
            stale.append(str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else path.name)
    return {"engine": engine, "rigTest": {"stale": stale}}


def build_rig_test():
    """POST /api/rig-test/build: the 리깅 테스트's page made again with the files saved (a few seconds) -> reflect's rigTest."""
    with rig_test_build_lock:
        done = subprocess.run([sys.executable, str(RIG_TEST_BUILD), "--page-only"], cwd=ROOT, capture_output=True,
                              text=True, timeout=600)
    if done.returncode:
        raise RuntimeError("페이지를 만들지 못했습니다: " + (done.stderr.strip().splitlines() or ["?"])[-1][:300])
    return reflect_info()["rigTest"]


PART_OVERRIDES = ROOT / "tools" / "pose_rig_lab" / "part_overrides.json"
PART_ITEM = re.compile(r"(?:top|bottom|setup|base)/[A-Za-z0-9_]{1,40}(?:#(?:half|orig))?")  # (#: a bottom's pieces in that hip width)
PART_D = re.compile(r"[MmLlHhVvCcSsQqTtAaZz0-9eE.,+\- \n]{1,400000}")
PART_COLOR = re.compile(r"#[0-9A-Fa-f]{3,8}")
PART_SLOT = re.compile(r"[a-z]{1,20}")
PART_HASH = re.compile(r"[0-9a-f]{8}")
PART_BODY = 4_000_000  # (a piece replaced by an SVG of many faces: more than MAX_BODY)
PART_HISTORY = app_paths.data_path("build", "part_history.json")  # each item's pieces before each of its last saves (this Mac's; git has the rest)
PART_HISTORY_KEEP = 20
part_overrides_lock = threading.Lock()


def part_overrides():
    """GET /api/rig-test/parts: {item: {index: {"from", "paths"}}} as saved ({} when there is no file or it is not one)."""
    out = {}
    for item, pieces in outfit_values(PART_OVERRIDES).items():
        if not (isinstance(item, str) and PART_ITEM.fullmatch(item) and isinstance(pieces, dict)):
            continue
        for i, o in pieces.items():
            try:
                out.setdefault(item, {})[str(int(i))] = clean_part_override(o)
            except (ValueError, TypeError):
                continue
    return out


def clean_part_override(o):
    """A replaced piece as the page sends it, checked: {"from": its hash as converted, "paths": [{"d", "fill"?,
    "fill-opacity"?, "data-color"?}]} (at most 50 paths; [] takes the piece out). ValueError with the reason."""
    if not isinstance(o, dict) or not isinstance(o.get("from"), str) or not PART_HASH.fullmatch(o["from"]):
        raise ValueError("override: {from: 변환한 조각의 해시(16진 8자리), paths: [...]}")
    paths = o.get("paths")
    if not isinstance(paths, list) or len(paths) > 50:
        raise ValueError("paths: 면 50개까지의 목록")
    out = []
    for q in paths:
        if not isinstance(q, dict) or set(q) - {"d", "fill", "fill-opacity", "data-color"}:
            raise ValueError("path: d, fill, fill-opacity, data-color만")
        if not isinstance(q.get("d"), str) or not PART_D.fullmatch(q["d"]):
            raise ValueError("d: SVG 경로 글자만")
        if "fill" in q and not (isinstance(q["fill"], str) and PART_COLOR.fullmatch(q["fill"])):
            raise ValueError("fill: #RRGGBB")
        if "data-color" in q and not (isinstance(q["data-color"], str) and PART_SLOT.fullmatch(q["data-color"])):
            raise ValueError("data-color: 슬롯 이름")
        if "fill-opacity" in q:
            try:
                ok = 0 <= float(q["fill-opacity"]) <= 1
            except (TypeError, ValueError):
                ok = False
            if not ok:
                raise ValueError("fill-opacity: 0~1")
            q = {**q, "fill-opacity": str(q["fill-opacity"])}
        out.append(dict(q))
    return {"from": o["from"], "paths": out}


def save_draft_parts(body):
    """POST /api/outfit-drafts/parts {"key", "v", "item", "pieces": {index: override}}: a 시안's changed pieces, checked as the
    catalog's outfits' are and kept with it (outfit_drafts.set_parts) -> all of them."""
    body = body if isinstance(body, dict) else {}
    pieces = body.get("pieces")
    if not isinstance(pieces, dict) or not all(re.fullmatch(r"\d{1,3}", i) for i in pieces):
        raise ValueError("pieces: {조각 번호: override}")
    return outfit_drafts.set_parts(body.get("key"), body.get("v"), body.get("item"),
                                   {str(int(i)): clean_part_override(o) for i, o in pieces.items()})


def part_history(item=None):
    """GET /api/rig-test/part-history?item=<item>: [{"at", "pieces"}], newest first: its replaced pieces before each save."""
    try:
        past = json.loads(PART_HISTORY.read_text())
    except (OSError, ValueError):
        past = {}
    past = past if isinstance(past, dict) else {}
    return past if item is None else past.get(item, [])


def write_json(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    tmp.replace(path)


def part_index(i):
    if isinstance(i, bool) or not isinstance(i, int) or not 0 <= i < 500:
        raise ValueError("index: 조각 번호(0~499)")
    return str(i)


def clean_part_pieces(pieces):
    """An item's replaced pieces, {index: override}, checked. ValueError with the reason."""
    if not isinstance(pieces, dict):
        raise ValueError("pieces: {조각 번호: override}")
    return {part_index(int(i)): clean_part_override(o) for i, o in pieces.items()}


def save_part_override(body):
    """PUT /api/rig-test/parts {"item", "index", "override"}: a piece of a converted v2 outfit replaced (override null
    takes it back to as converted), or {"item", "pieces": {index: override}}: all its replaced pieces at once ({}: the
    outfit as converted) -> all of them. What they were before is kept (part_history)."""
    item = body.get("item") if isinstance(body, dict) else None
    if not isinstance(item, str) or not PART_ITEM.fullmatch(item):
        raise ValueError('item: "top/<아이템>" 같은 v2 옷')
    if "pieces" in body:
        change = clean_part_pieces(body["pieces"])
    else:
        index, override = part_index(body.get("index")), body.get("override")
        override = None if override is None else clean_part_override(override)
    with part_overrides_lock:
        saved = part_overrides()
        before = saved.get(item, {})
        after = change if "pieces" in body else {k: o for k, o in {**before, index: override}.items() if o}
        if after == before:
            return saved
        past = part_history()
        past[item] = [{"at": int(time.time()), "pieces": before}, *past.get(item, [])][:PART_HISTORY_KEEP]
        PART_HISTORY.parent.mkdir(parents=True, exist_ok=True)
        write_json(PART_HISTORY, past)
        saved[item] = dict(sorted(after.items(), key=lambda kv: int(kv[0])))
        if not after:
            del saved[item]
        write_outfit(PART_OVERRIDES, saved, item)
    return saved


def clean_hip_width(mode):
    if mode not in HIP_MODES:
        raise ValueError("엉덩이 폭이 아닙니다")
    return mode


# the kinds of the outfits' values as a work zip has them (by their files' stems): its name, the items it is of, all of it
# read, one item's checked, one item's saved (None: back to the default)
OUTFIT_KINDS = {
    "top_fits": ("상의 맞춤", TOP_ITEM, top_fits, clean_top_fit, lambda item, v: save_top_fit({"item": item, "fit": v})),
    "hip_widths": ("엉덩이 폭", HIP_ITEM, hip_widths, clean_hip_width, lambda item, v: save_hip_width({"item": item, "mode": v or ""})),
    "item_rules": ("다리 허용 범위", HIP_ITEM, item_rules_v2, clean_item_rules_v2, lambda item, v: save_item_rules_v2({"item": item, "rules": v})),
    "part_overrides": ("조각 수정", PART_ITEM, part_overrides, clean_part_pieces, lambda item, v: save_part_override({"item": item, "pieces": v or {}})),
}


def outfit_entries(got):
    """A work zip's outfits' values ({kind: {item: value}}) against this studio's: work_import_plan's entries."""
    entries = []
    there = {key.split("/")[1] for key in json.loads(outfit_drafts.V2_LIST.read_text())}
    for kind, items in got.items():
        if kind not in OUTFIT_KINDS or not isinstance(items, dict):
            entries.append(work_entry("outfit", f"outfit/{kind[:40]}", kind[:40], "skip", "이 스튜디오가 모르는 항목입니다"))
            continue
        label, of, read, clean, _ = OUTFIT_KINDS[kind]
        here = read()
        for item, value in items.items():
            key = f"outfit/{kind}/{item[:80]}"
            if not of.fullmatch(item) or not (item.startswith("base/") or item.split("/")[1].split("#")[0] in there):
                entries.append(work_entry("outfit", key, item[:80], "skip", "파츠 v2에 없는 옷입니다"))
                continue
            name = f"{item.split('/')[1]} · {label}" + (" (기본값으로)" if value is None else "")
            try:
                value = None if value is None else clean(value)
            except (ValueError, TypeError) as e:
                entries.append(work_entry("outfit", key, name, "skip", f"값을 읽을 수 없습니다: {str(e)[:120]}"))
                continue
            mine = here.get(item)
            entries.append(work_entry("outfit", key, name, "same" if (value or None) == mine else "new" if mine is None else "differs"))
    return entries


V2_FEET = ROOT / "tools" / "pose_rig_lab"  # shoes_v2/ and socks_v2/: the shoes and socks from the front
V2_ADDED = ROOT / "tools" / "pose_rig_lab" / "v2_added.json"  # the items made parts v2 besides build.py's own list
V2_MADE = ROOT / "tools" / "pose_rig_lab" / "made" / "parts_v2.json"  # the outfits converted, one a line (build.py --convert)
adopt_lock = threading.Lock()


def piece_hash(d):
    """A piece's path data as the page's pieceHash names it (FNV-1a over its characters)."""
    h = 0x811c9dc5
    for c in d:
        h = ((h ^ ord(c)) * 0x01000193) & 0xffffffff
    return f"{h:08x}"


def inherit_base(base, item):
    """The 의상 조정 of a 시안's base (top/top009) saved for the item it became, and a skirt put into item_types.json as one (a type
    of its own: its outline is not its base's), which build.py --convert reads."""
    for kind in ("top_fits", "hip_widths", "item_rules"):
        _, of, read, _, save = OUTFIT_KINDS[kind]
        value = read().get(base) if of.fullmatch(item) else None
        if value and item not in read():
            save(item, value)
    slot, name = item.split("/")
    text = outfit_drafts.ITEM_TYPES.read_text()
    types = json.loads(text).get(slot, [])
    if any(t.get("skirt") and base.split("/")[1] in t["items"] for t in types) and not any(name in t["items"] for t in types):
        line = json.dumps({"name": f"치마 · {name}", "skirt": True, "items": [name]}, ensure_ascii=False)
        head, rest = text.split(f' "{slot}": [\n', 1)
        outfit_drafts.ITEM_TYPES.write_text(f'{head} "{slot}": [\n  {line},\n{rest}')


def adopt_draft(body):
    """POST /api/outfit-drafts/adopt {"key"}: a 시안 확정 whose drawing the catalog now has put in as that item: an item with
    no parts v2 yet gets the draft's pieces (the ones checked; no other outfit is converted again) and is kept in V2_ADDED;
    the designer's changes to its pieces go to PART_OVERRIDES; the page made again -> {"item"}. Nothing is written when the
    item's own pieces differ or it has changes of its own."""
    key = body.get("key") if isinstance(body, dict) else None
    with adopt_lock:
        item, items, parts = outfit_drafts.adoptable(key)
        if item.startswith(("shoes/", "socks/")):  # (one drawing: the page reads it from its folder)
            slot, name = item.split("/")
            to = V2_FEET / f"{slot}_v2" / f"{name}.svg"
            if to.exists() and to.read_text() != items[0]["svg"]:
                raise ValueError(f"{item}에 이미 v2 그림이 있어 덮어쓰지 않았습니다. 개발자에게 알려 주세요")
            to.write_text(items[0]["svg"])
            build_rig_test()
            outfit_drafts.adopted(key, item)
            return {"item": item}
        try:
            made = json.loads(V2_MADE.read_text())
        except (OSError, ValueError):
            raise ValueError("v2 조각을 만든 결과(tools/pose_rig_lab/made/parts_v2.json)를 읽지 못했습니다. 개발자에게 알려 주세요") from None
        there, saved = {i["id"]: i for i in made}, part_overrides()
        new = item not in there
        for k, pieces in parts.items():
            if saved.get(k, pieces) != pieces:
                raise ValueError(f"{item}에 이미 저장한 조각 수정이 있어 덮어쓰지 않았습니다. 개발자에게 알려 주세요")
            now = [] if new else there.get(k, {}).get("pieces", [])
            if not new and any(int(i) >= len(now) or piece_hash(now[int(i)]["d"]) != p["from"] for i, p in pieces.items()):
                raise ValueError(f"{item}의 v2 조각이 시안과 달라 고친 조각을 옮기지 못했습니다. 개발자에게 알려 주세요")
        added = json.loads(V2_ADDED.read_text()) if V2_ADDED.exists() else []
        if new and item not in added:
            write_json(V2_ADDED, sorted([*added, item]))
        if new and outfit_drafts.base_of(key):  # (what its base has by its number, under the new one's: it is drawn as the 시안 was)
            inherit_base(f"{item.split('/')[0]}/{outfit_drafts.base_of(key)}", item)
        if new:
            tmp = V2_MADE.with_suffix(".tmp")
            tmp.write_text("[\n" + ", \n".join(json.dumps(i, ensure_ascii=False) for i in made + items) + "\n]\n")  # (as parts_v2.py writes it)
            tmp.replace(V2_MADE)
        for k, pieces in parts.items():
            save_part_override({"item": k, "pieces": pieces})
        build_rig_test()
        outfit_drafts.adopted(key, item)
    return {"item": item}


ADJUST_TEXT = {"length": {"normal": "길이: 보통 상의 길이로 줄임", "tuck": "길이: 하의 허리까지"},
               "width": {"drawn": "밑단 폭: 그린 그대로", "bottom": "밑단 폭: 하의 폭에 맞춤"}, "skirt": {"out": "치마와 입을 때: 밖으로"}}
HIP_TEXT = {"now": "지금", "match": "상의 밑단과 맞춤", "orig": "원본 폭"}  # (half: the default, no adjustment)


def adjusted():
    """GET /api/rig-test/adjusted: {item: {"fit": [what 의상 조정 set for it, in words], "pieces": how many replaced}}, the
    outfits as they are by default left out (편집's list and the 리깅 테스트's pickers say so)."""
    out = {}

    def at(item):
        return out.setdefault(item, {"fit": [], "pieces": 0})
    for item, fit in top_fits().items():
        at(item)["fit"] += [ADJUST_TEXT[k][v] for k, v in fit.items()]
    for item, mode in hip_widths().items():
        if mode in HIP_TEXT:
            at(item)["fit"].append("엉덩이 폭: " + HIP_TEXT[mode])
    for item in item_rules_v2():
        at(item)["fit"].append("다리 허용 범위")
    for item, pieces in part_overrides().items():
        at(item.split("#")[0])["pieces"] += len(pieces)
    return out


def pipeline_mtime():
    """Max mtime of pipeline/*.py: changes whenever a rig or motion edit is saved."""
    return max((p.stat().st_mtime for p in PIPELINE_DIR.glob("*.py")), default=0.0)


def hair_settings_mtime():
    """The time the version folder's hair_motion.json was written (0 when there is none): the 헤어 tab's saves."""
    try:
        return hair_motion.HAIR_MOTION.stat().st_mtime_ns
    except OSError:
        return 0


def accessory_parts_mtime():
    """The time the version folder's accessory_parts.json was written (0 when there is none): the 악세사리 · 바디템 tabs' saves and
    「삭제」 (the manifest's "accessories": the lists' badges, 생성 or 수정)."""
    try:
        return accessories.ACCESSORY_PARTS.stat().st_mtime_ns
    except OSError:
        return 0


def get_store_info(run=subprocess.run, mtime_fn=pipeline_mtime):
    """catalog_rig.store_info(), from a fresh subprocess (pipeline/catalog_rig.py --store-info),
    so edits to the rig or the motions apply without restarting the server. Cached until a
    pipeline file's mtime changes, a hair's settings are saved (its fragments are made from them: catalog_rig.wanted_hash) or an
    item's (accessory_parts.json: the manifest's "accessories"), so a repeated /api/manifest does not re-run the
    pipeline."""
    mtime = (mtime_fn(), hair_settings_mtime(), accessory_parts_mtime())
    with store_info_lock:
        if _store_info_cache["data"] is not None and _store_info_cache["mtime"] == mtime:
            return _store_info_cache["data"]
    proc = run([sys.executable, str(ROOT / "pipeline" / "catalog_rig.py"), "--store-info"],
               cwd=str(ROOT), capture_output=True, text=True)
    if proc.returncode != 0:
        err = (proc.stderr or "").strip()
        raise RuntimeError(err.splitlines()[-1] if err else f"exit {proc.returncode}")
    data = json.loads(proc.stdout)
    with store_info_lock:
        _store_info_cache["mtime"] = mtime
        _store_info_cache["data"] = data
    return data


def new_job(items, motions, force, label, action="generate", check=None, inputs=None):
    """A job queued. inputs: what a create job needs that the job never shows (create_inputs: the request whole, the
    images, the draft to go on from)."""
    job = {"id": uuid.uuid4().hex[:12], "label": label, "action": action, "state": "queued", "created": time.time(),
           "items": [list(i) for i in items], "motions": motions, "force": force,
           "done": 0, "total": 0, "message": "대기 중", "log": [], "failures": []}
    if check is not None:  # a check (pipeline/checks.py): its request, and its "result" when done
        job["check"] = check
    if inputs is not None:
        create_inputs[job["id"]] = inputs
    with lock:
        jobs[job["id"]] = job
        job_order.append(job["id"])
        while len(job_order) > 50:
            jobs.pop(job_order.pop(0), None)
    (create_work if action in CREATE_ACTIONS else outfits_work if action == "motionoutfits" else work).put(job["id"])
    return job


def create_going():
    """The job that asks the AI (CREATE_ACTIONS) queued or running, or None (one at a time: the POSTs answer 409
    meanwhile)."""
    with lock:
        return next((j for j in jobs.values() if j["action"] in CREATE_ACTIONS and j["state"] in ("queued", "running")),
                    None)


def create_worker():
    """The worker of the create jobs (create_work), beside the one of every other job."""
    worker(create_work)


def outfits_worker():
    """The worker of 의상 대응 (outfits_work)."""
    worker(outfits_work)


def worker(source=None):
    source = work if source is None else source
    while True:
        job_id = source.get()
        job = jobs.get(job_id)
        if not job:
            create_inputs.pop(job_id, None)  # (dropped from the list before it ran)
            continue
        with lock:  # (cancel_motion_v2 looks at the state under it too)
            stopped = job["state"] == "stopped"  # (stopped while it waited)
            if not stopped:
                job.update(state="running", started=time.time(), message="시작")
        if stopped:
            job_stops.pop(job_id, None)
            continue
        action = {"itemplan": "아이템 연출안", "partcheck": "조각 검사", "motionv2": "v2 모션 만들기", "motionv2plan": "v2 모션 연출안", "catalog": "카탈로그 불러오기",
                  **dict(RELEASE_KINDS.values()), "outfitdraft": "시안 점검", "wordsmake": "말로 그리기", "motionoutfits": "의상 대응", "motionv2tips": "점검 추천", "motionv2fix": "추천으로 고치기"}.get(job["action"], "생성")
        print(f"[job {job_id}] {action} 시작: {job['label']} ({len(job['items'])}개 아이템)", flush=True)

        def progress(done, total, message):
            job.update(done=done, total=total, message=message)
            job["log"] = (job["log"] + [message])[-LOG_LINES:]
            print(f"[job {job_id}] {done}/{total} {message}", flush=True)

        try:
            if job["action"] == "partcheck":
                job["result"] = run_part_check(job, progress)
                job.update(state="done", finished=time.time(), message="검사 완료")
                print(f"[job {job_id}] 조각 검사 완료 ({time.time() - job['started']:.1f}s)", flush=True)
                continue
            if job["action"] == "outfitdraft":
                outfit_drafts.make(**create_inputs.pop(job_id), progress=progress)
                job.update(state="done", finished=time.time(), message="점검 완료")
                print(f"[job {job_id}] 시안 점검 완료 ({time.time() - job['started']:.1f}s)", flush=True)
                continue
            if job["action"] == "motionv2":
                with ai_client.stopper(job_stops.setdefault(job_id, threading.Event())):
                    job["result"] = run_motion_v2(job, progress)
                job.update(state="done", finished=time.time(), message="시안 완료")
                print(f"[job {job_id}] v2 모션 만들기 완료 ({time.time() - job['started']:.1f}s)", flush=True)
                continue
            if job["action"] == "wordsmake":
                with ai_client.stopper(job_stops.setdefault(job_id, threading.Event())):
                    job["result"] = (run_words_mend if "mend" in create_inputs.get(job_id, {}) else run_words_make)(job, progress)
                job.update(state="done", finished=time.time(), message="그리기 완료")
                print(f"[job {job_id}] 말로 그리기 완료 ({time.time() - job['started']:.1f}s)", flush=True)
                continue
            if job["action"] == "motionv2plan":
                with ai_client.stopper(job_stops.setdefault(job_id, threading.Event())):
                    job["result"] = run_motion_v2_plan(job, progress)
                job.update(state="done", finished=time.time(), message="연출안 완료")
                print(f"[job {job_id}] v2 모션 연출안 완료 ({time.time() - job['started']:.1f}s)", flush=True)
                continue
            if job["action"] in ("motionv2tips", "motionv2fix"):
                with ai_client.stopper(job_stops.setdefault(job_id, threading.Event())):
                    job["result"] = run_motion_v2_mend(job, progress)
                job.update(state="done", finished=time.time(), message="완료")
                print(f"[job {job_id}] {action} 완료 ({time.time() - job['started']:.1f}s)", flush=True)
                continue
            if job["action"] == "motionoutfits":
                job["result"] = run_motion_outfits(job, progress)
                job.update(state="done", finished=time.time(), message="점검 완료")
                print(f"[job {job_id}] 의상 대응 완료 ({time.time() - job['started']:.1f}s)", flush=True)
                continue
            if job["action"] == "itemplan":
                job["result"] = run_item_plan(job, progress)
                job.update(state="done", finished=time.time(), message="연출안 완료")
                print(f"[job {job_id}] 아이템 연출안 완료 ({time.time() - job['started']:.1f}s)", flush=True)
                continue
            if job["action"] == "catalog":
                job["result"] = run_catalog(job, progress)
                job.update(state="done", finished=time.time(), message="카탈로그 불러오기 완료")
                print(f"[job {job_id}] 카탈로그 불러오기 완료: {job['result']['name']} "
                      f"({time.time() - job['started']:.1f}s)", flush=True)
                continue
            if job["action"] == "checkall":
                job["result"] = run_check_all(job, progress)
                job.update(state="done", finished=time.time(), message="전체 점검 완료")
                print(f"[job {job_id}] 전체 점검 완료 ({time.time() - job['started']:.1f}s)", flush=True)
                continue
            if job["action"] == "package":
                job["result"] = run_package(job, progress)
                job.update(state="done", finished=time.time(), fraction=1, message="패키지 완료")
                print(f"[job {job_id}] 패키지 완료 ({time.time() - job['started']:.1f}s)", flush=True)
                continue
            if job["action"] == "itemlottie":
                job["result"] = run_item_lottie(job, progress)
                job.update(state="done", finished=time.time(), message="완료")
                print(f"[job {job_id}] 아이템별 Lottie 내보내기 완료 ({time.time() - job['started']:.1f}s)", flush=True)
                continue
            if job["action"] == "itemdata":
                job["result"] = run_item_data(job)
                job.update(state="done", finished=time.time(), message="완료")
                print(f"[job {job_id}] 아이템별 데이터 내보내기 완료 ({time.time() - job['started']:.1f}s)", flush=True)
                continue
            failures = run_generate(job, progress)
            job["failures"] = failures
            job.update(state="done", finished=time.time(),
                       message="완료" if not failures else f"완료 (실패 {len(failures)}개)")
            print(f"[job {job_id}] 완료: 실패 {len(failures)}개 "
                  f"({time.time() - job['started']:.1f}s)", flush=True)
        except ai_client.Stopped:  # (중지: cancel_motion_v2)
            job.update(state="stopped", finished=time.time(), message="멈춤")
            print(f"[job {job_id}] 멈춤", flush=True)
        except JobFailed as e:  # (a reason the page shows as it is: no traceback)
            job.update(state="failed", finished=time.time(), message=f"실패: {e}")
            job["log"].append(str(e))
            print(f"[job {job_id}] 실패: {e}", flush=True)
        except Exception as e:  # noqa: BLE001 - report to the page
            job.update(state="failed", finished=time.time(), message=f"실패: {e}")
            job["log"].append(traceback.format_exc(limit=5))
            print(f"[job {job_id}] 실패: {e}", flush=True)
            traceback.print_exc()
        finally:  # how long it waited behind other jobs, how long it ran, and (a generation) its steps
            job_stops.pop(job_id, None)
            ran = job.get("finished", time.time()) - job["started"]
            timing(f"job:{job['action']}", ran * 1000, label=job["label"], state=job["state"],
                   waited=round(job["started"] - job["created"], 2), items=len(job["items"]),
                   motions=len(job["motions"]) if job["motions"] else "all", **job.get("timing", {}))


def own_rig_page():
    """The 리깅 테스트's page with the app's own outfit values (outfit_values.json) in place of the bundle's, written in the
    data folder: the checks open the page as a file, where it cannot ask the server for them."""
    text = RIG_TEST_PAGE.read_text()
    for var, values in (("HIP_WIDTHS", hip_widths()), ("TOP_FITS", top_fits()), ("ITEM_RULES", item_rules_v2()), ("PART_OVERRIDES", part_overrides())):
        at = text.index(f"const {var} = ") + len(f"const {var} = ")
        _, end = json.JSONDecoder().raw_decode(text, at)
        text = text[:at] + json.dumps(values, ensure_ascii=False).replace("<", "\\u003c") + text[end:]
    page = app_paths.data_path("build", "check_page.html")
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(text)
    return page


def run_check_all(job, progress):
    """tools/check_all.py in a fresh process: the run it made (its summary is in check_all.RUNS)."""
    request = job["check"]
    cmd = [sys.executable, str(ROOT / "tools" / "check_all.py"), "--progress-json", "--groups", *request["groups"]]
    if request.get("quick"):
        cmd.append("--quick")
    if request.get("types"):
        cmd.append("--types")
    if request.get("changed"):
        cmd.append("--changed")
    if request.get("before"):
        cmd += ["--before", request["before"]]
    if request.get("items"):
        cmd += ["--items", *request["items"]]
    env = {**os.environ, "AVATAR_RIG_PAGE": str(own_rig_page())} if app_paths.in_app_data() else None
    proc = subprocess.Popen(cmd, cwd=str(ROOT), env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    result = None
    for line in proc.stdout:
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        if "result" in msg:
            result = msg["result"]
        else:
            job["run"] = msg.get("run")
            # the whole run's share done: the groups done, and how far into the one going (the bar moves item by item)
            job["fraction"] = (msg["done"] + msg.get("part", 0)) / msg["total"] if msg["total"] else 0
            progress(msg["done"], msg["total"], msg["message"])
    err = proc.stderr.read()
    if proc.wait() != 0 or result is None:
        raise RuntimeError(err.strip().splitlines()[-1] if err.strip() else f"exit {proc.returncode}")
    return result


def clean_package(body):
    """(package request, label) of a POST /api/engine-package body; ValueError when it is not one."""
    body = body if isinstance(body, dict) else {}
    platforms, model = body.get("platforms"), bool(body.get("model"))
    model_file = bool(body.get("modelFile", model))  # (the model: with its file, unless the request says not)
    engine_package.steps(platforms, model, model_file)  # (raises: no platform, one unknown, the model without iOS)
    platforms = [p for p in engine_package.PLATFORMS if p in platforms]
    names = [engine_package.PLATFORMS[p] for p in platforms] + \
        (["연기 모델(파일 포함)" if model_file else "연기 모델"] if model else [])
    return {"platforms": platforms, "model": model, "modelFile": model_file}, "엔진 패키지: " + ", ".join(names)


def run_package(job, progress, popen=subprocess.Popen):
    """tools/engine_package.py in a fresh process: what it made (engine_package.info). Each line a build prints is
    a line of the job's log, with the step going ("step") and the whole package's share done ("fraction")."""
    request = job["check"]
    cmd = [sys.executable, str(ROOT / "tools" / "engine_package.py"), "--progress-json", "--platforms", *request["platforms"]]
    if request.get("model"):
        cmd += ["--model"] if request.get("modelFile") else ["--model", "--no-model-file"]
    proc = popen(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    result = None
    for line in proc.stdout:
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        if "result" in msg:
            result = msg["result"]
        else:
            job["step"] = msg.get("step") or ""
            job["fraction"] = (msg["done"] + msg.get("part", 0)) / msg["total"] if msg["total"] else 0
            progress(msg["done"], msg["total"], msg["message"])
    err = proc.stderr.read()
    if proc.wait() != 0 or result is None:
        raise RuntimeError(err.strip().splitlines()[-1] if err.strip() else f"exit {proc.returncode}")
    return result


def check_runs():
    """[{"id", "started", "finished", "quick", "groups", "running", "kept"}] of the runs and the kept ones
    (check_all.KEPT; "kept": {"name", "at"}, else None), newest first: one still going has the groups done so far
    ("running": a check-all job of this server is making it; else it was stopped)."""
    going = {j.get("run") for j in jobs.values() if j.get("action") == "checkall" and j["state"] in ("queued", "running")}
    paths = {}
    for folder in (check_all.KEPT, check_all.RUNS):  # (a run in both: read where it is being made)
        paths.update({p.parent.name: p for p in folder.glob("*/summary.json")})
    out = []
    for run_id in sorted(paths, reverse=True):
        try:
            data = json.loads(paths[run_id].read_text())
        except (OSError, ValueError):
            continue
        if data.get("items"):
            continue  # (one outfit's, by its 조각 수정's save: shown there)
        if isinstance(data.get("issues"), list):  # (counted as the run is shown: the same problems once)
            data["issues"] = check_all.mark(check_all.fold(data["issues"]), run_id)
            check_all.tally(data)
        row = {k: data.get(k) for k in ("id", "started", "finished", "quick", "types", "changed", "groups")}
        row["running"] = not data.get("finished") and data.get("id") in going
        row["kept"] = check_all.kept_info(run_id)
        if data.get("finished") or row["running"] or data.get("groups"):
            out.append(row)
    return out


def check_run(run_id):
    """A run's summary (a kept one's too), the same problems folded into one (check_all.fold: a run of before they
    were), each issue marked against the checklist as it is now (check_all.mark: ignored, hidden before, fixed
    before; None: no such run), with "kept"."""
    if not SET_ID.fullmatch(run_id or ""):
        return None
    folder = check_all.run_dir(run_id)
    if not folder:
        return None
    data = json.loads((folder / "summary.json").read_text())
    data["issues"] = check_all.mark(check_all.fold(data["issues"]), run_id)
    check_all.tally(data)
    data["kept"] = check_all.kept_info(run_id)
    return data


def keep_run(run_id, body, keep=True):
    """PUT /api/check-runs/<id>/keep {"name"?}: the run copied to check_all.KEPT under that name (kept already:
    named again); DELETE: its copy removed. -> {"kept": {"name", "at"} | None}"""
    if not SET_ID.fullmatch(run_id or ""):
        raise ValueError("no such run")
    if not keep:
        check_all.unkeep(run_id)
        return {"kept": None}
    if any(r["id"] == run_id and r["running"] for r in check_runs()):
        raise ValueError("점검이 끝난 뒤에 보관할 수 있습니다")
    name = body.get("name") if isinstance(body, dict) else ""
    return {"kept": check_all.keep(run_id, name if isinstance(name, str) else "")}


check_ignores_lock = threading.Lock()


def set_ignored(body):
    """PUT /api/check-ignores {"id", "ignored", "note"?, "run"?}: an issue dismissed as no problem (or shown again)
    -> the ignores, with what it was (its case and message, from its run) and the run it was hidden in; the
    checklist (docs/check-checklist.md) written again."""
    if not isinstance(body, dict) or not isinstance(body.get("id"), str) or not 0 < len(body["id"]) <= 400:
        raise ValueError('{"id": issue id, "ignored": bool}')
    run_id = body.get("run") if isinstance(body.get("run"), str) and SET_ID.fullmatch(body["run"]) else None
    run = check_run(run_id) if run_id else None
    issue = next((i for i in (run or {}).get("issues", []) if i["id"] == body["id"]), None)
    with check_ignores_lock:
        ignores = check_all.load_ignores()
        if body.get("ignored", True):
            entry = {"note": str(body.get("note") or "")[:200], "at": int(time.time())}
            if issue:
                entry.update(run=run_id, case=check_all.case_of(issue), message=str(issue.get("message", ""))[:300])
                if issue.get("also"):  # (one folded: hidden on every target it was found on)
                    entry["cases"] = [check_all.case_of(m) for m in check_all.members(issue)]
            ignores[body["id"]] = entry
        else:
            ignores.pop(body["id"], None)
        check_all.save_ignores(ignores)
        check_all.write_checklist()
    return {"ignored": sorted(ignores)}


def approve_check(body):
    """PUT /api/check-base {"run", "id"?}: check_all.approve."""
    if not isinstance(body, dict) or not isinstance(body.get("run"), str) or not SET_ID.fullmatch(body["run"]) or \
            not isinstance(body.get("id"), (str, type(None))) or body.get("id") == "":
        raise ValueError('{"run": run id, "id"?: issue id}')
    with check_ignores_lock:
        return {"saved": check_all.approve(body["run"], body.get("id"))}


def run_generate(job, progress):
    """Rig the job's items in a fresh Python process (pipeline/catalog_rig.py), so a
    job always runs the pipeline code on disk: edits to the rig or the motions apply
    without restarting the server. Progress comes back as JSON lines."""
    cmd = [sys.executable, str(ROOT / "pipeline" / "catalog_rig.py"), "--progress-json",
           "--items", *[f"{slot}/{item}" for slot, item in job["items"]]]
    if job["motions"]:
        cmd += ["--motions", *job["motions"]]
    if job["force"]:
        cmd.append("--force")
    failures = []
    started, last = time.time(), None
    # startup: till the process says what it will rig (Python, the pipeline, the manifest); rigged: the items
    # themselves (their own times are in the job's log); the rest of the run is after the last item
    steps = job["timing"] = {"startup": None, "rigged": 0.0, "rig_items": 0}
    proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    for line in proc.stdout:
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        now = time.time()
        if last is None:
            steps["startup"] = round(now - started, 2)
        else:
            steps["rigged"] = round(steps["rigged"] + now - last, 2)
            steps["rig_items"] += 1
        last = now
        progress(msg["done"], msg["total"], msg["message"])
        item, sep, error = msg["message"].partition(" failed: ")
        if sep:
            failures.append({"item": item, "error": error})
    err = proc.stderr.read()
    if proc.wait() not in (0, 1):  # 1: some items failed (listed above)
        raise RuntimeError(err.strip().splitlines()[-1] if err.strip() else f"exit {proc.returncode}")
    return failures


# ---------------------------------------------------------------- 아이템별 Lottie of parts v2 (the 출시 tab)
release_lock = threading.Lock()  # one asked for: checked against the one going and queued as one step


def clean_release(body):
    """The motion names of a POST /api/item-lottie body {"motions": [name, ...]}: one or more, each once, in the form of a
    motion's name (MOTION_NAME). ValueError, Korean, for anything else."""
    names = body.get("motions") if isinstance(body, dict) else None
    if not isinstance(names, list) or not names:
        raise ValueError('motions: 릴리즈할 모션 이름의 목록이어야 합니다. 예: {"motions": ["smile"]}')
    if not all(isinstance(name, str) and MOTION_NAME.fullmatch(name) for name in names):
        raise ValueError("motions: 모션 이름(영문 · 숫자 · _ · -, 64자까지)이어야 합니다")
    if len(set(names)) != len(names):
        raise ValueError("motions: 같은 모션이 두 번 있습니다")
    return names


DATA_PROGRESS = re.compile(r"^\s+(\d+)/(\d+) (\S+)")
ITEM_LOTTIE_DIR, ITEM_DATA_DIR = "item-lottie", "item-data"
RELEASE_KINDS = {"lottie": ("itemlottie", "아이템별 Lottie 내보내기"), "data": ("itemdata", "아이템별 데이터 내보내기")}  # kind -> (the job's action, its name)


@contextlib.contextmanager
def item_lottie_process(*args):
    """tools/pose_rig_lab/item_lottie.py going, with the designer's motions put into the release. RuntimeError with its last line when it fails."""
    env = {**os.environ, "AVATAR_RIG_PAGE": str(own_rig_page())} if app_paths.in_app_data() else None
    with tempfile.TemporaryDirectory() as folder, open(Path(folder) / "errors", "w+") as errors:
        made = Path(folder) / "made.json"
        made.write_text(json.dumps(motion_v2.released(), ensure_ascii=False))
        proc = subprocess.Popen([sys.executable, str(ROOT / "tools" / "pose_rig_lab" / "item_lottie.py"), "--made", str(made), *args],
                                cwd=str(ROOT), env=env, stdout=subprocess.PIPE, stderr=errors, text=True)
        yield proc
        if proc.wait():
            errors.seek(0)
            said = errors.read().strip().splitlines()
            raise RuntimeError(said[-1] if said else f"exit {proc.returncode}")


def item_lottie_motions():
    with item_lottie_process("--list") as proc:
        said = proc.stdout.read()
    return json.loads(said)


def start_item_lottie(body):
    """POST /api/item-lottie -> (the job's summary, 202). 409 while one is queued or running."""
    names = clean_release(body)
    kind = body.get("kind", "lottie")
    if not isinstance(kind, str) or kind not in RELEASE_KINDS:
        raise ValueError("kind: lottie나 data여야 합니다")
    if kind == "lottie" and (ahead := [r["label"] for r in motion_v2.released() if r["name"] in names and motion_effects.ahead(r.get("effects"))]):
        raise ValueError(f"빛나거나 손 · 눈 · 입에 붙거나 그라데이션이 있거나 일렁이거나 계속 나오거나 「몸 뒤」 · 「얼굴 위」에 놓은 효과가 든 모션은 Lottie로 저장할 수 없습니다: {', '.join(ahead)}. 이 모션을 빼거나 「엔진 데이터 (JSON)」로 내보내세요")
    release_gate.refuse([r for r in motion_v2.released() if r["name"] in names], rig_page())
    action, label = RELEASE_KINDS[kind]
    with release_lock:
        with lock:
            going = any(j["action"] in ("itemlottie", "itemdata") and j["state"] in ("queued", "running") for j in jobs.values())
        if going:
            return {"error": "이미 내보내고 있습니다. 끝난 뒤에 다시 해 주세요."}, HTTPStatus.CONFLICT
        job = new_job([], names, False, f"{label}: {len(names)}개 모션", action)
    return summary(job), HTTPStatus.ACCEPTED


def run_item_lottie(job, progress):
    """-> {"path", "folder", "items", "motions"}. One that stops leaves its folder without a release.json: not a whole one."""
    folder, made = export_folder(), {}
    out = OUTPUT_DIR / folder / ITEM_LOTTIE_DIR
    only = os.environ.get("AVATAR_RELEASE_ITEMS")  # (the tests' only: "slot/item,slot/item")
    with item_lottie_process("--motions", *job["motions"], "--out", str(out), *(["--items", *only.split(",")] if only else [])) as proc:
        for line in proc.stdout:
            if found := DATA_PROGRESS.match(line):
                progress(int(found[1]), int(found[2]), line.strip().partition(" ")[2] + f" {found[1]}/{found[2]}")
            elif line.startswith("{"):
                made = json.loads(line)
    return {"path": f"{OUTPUT_DIR.name}/{folder}/{ITEM_LOTTIE_DIR}", "folder": f"{OUTPUT_DIR.name}/{folder}", **made}


def run_item_data(job):
    """-> {"path", "folder", "items", "motions"}: kit.json (the skeleton and the motions asked for), items/ and index.json."""
    folder = export_folder()
    out = OUTPUT_DIR / folder / ITEM_DATA_DIR
    page = rig_page()
    with tempfile.TemporaryDirectory() as tmp:
        made = Path(tmp) / "made.json"
        made.write_text(json.dumps(motion_v2.released(), ensure_ascii=False))
        done = subprocess.run([*app_paths.page_script("v2_kit.js"), str(out), str(made), json.dumps(job["motions"])], cwd=str(ROOT),
                              env={**os.environ, "AVATAR_RIG_PAGE": str(page)}, capture_output=True, text=True)
    if done.returncode:
        said = done.stderr.strip().splitlines()
        raise RuntimeError(next((line for line in said if "Error:" in line), said[-1] if said else f"exit {done.returncode}"))
    return {"path": f"{OUTPUT_DIR.name}/{folder}/{ITEM_DATA_DIR}", "folder": f"{OUTPUT_DIR.name}/{folder}",
            "items": len(json.loads((out / "index.json").read_text())), "motions": len(job["motions"])}


def served_inside(base, rel):
    """The file a request's path (rel, still %-quoted) names under base, when it stays there: a .., an absolute path
    (%2F..., a leading //) or a link out of base names base/__invalid__ instead (not found)."""
    base = Path(base)
    try:
        target = (base / unquote(rel)).resolve()
        if target.is_relative_to(base.resolve()):
            return str(target)
    except (OSError, ValueError):  # (a %00: no file has it)
        pass
    return str(base / "__invalid__")


def app_blocked(method, path):
    """Whether the app (APP_MODE) leaves this request out: its path is one of a left-out feature's (APP_LEFT_OUT, the
    path alone or what is under it; the query is not read). The method does not matter: a feature is left out whole.
    Never outside the app."""
    if not APP_MODE:
        return False
    clean = path.split("?", 1)[0].split("#", 1)[0]
    return any(clean == left or clean.startswith(left + "/") for left in APP_LEFT_OUT)


def app_blocked_job(body):
    """Whether a POST /api/jobs asks the app for a kind of job it has not got (APP_LEFT_OUT_ACTIONS)."""
    return APP_MODE and isinstance(body, dict) and body.get("action") in APP_LEFT_OUT_ACTIONS


def app_mode_script():
    """GET /app-mode.js: how the page learns it is the app's (the version) or not (null)."""
    return (f"window.AVATAR_COMMIT = {json.dumps(COMMIT)};\n"
            f"window.AVATAR_APP = {json.dumps({'version': APP_VERSION}) if APP_MODE else 'null'};\n"
            f"window.AVATAR_ENGINE_BUILD = {'true' if ENGINE_BUILD else 'false'};\n").encode()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(CATALOG_DIR), **kwargs)

    def log_message(self, fmt, *args):  # quiet: only API errors are printed
        pass

    def translate_path(self, path):
        # /rigged/... comes from the store catalog_rig writes (AVATAR_RIGGED_DIR can move it)
        clean = path.split("?", 1)[0].split("#", 1)[0]
        if clean.startswith("/check-runs/"):  # the 점검 tab's pictures (tools/check_all.py)
            rel = clean[len("/check-runs/"):]
            found = served_inside(check_all.RUNS, rel)
            if not os.path.exists(found):  # (a kept run's, once build/ was cleared)
                return served_inside(check_all.KEPT, rel)
            return found
        if clean.startswith("/rigged/"):
            return served_inside(catalog_rig.RIGGED, clean[len("/rigged/"):])
        # the catalog's data and pictures come from the version in use (catalog_store), the page beside them from
        # catalog/; with none, not found (get answers /viewer-data.js with NO_VIEWER_DATA first)
        if clean == "/viewer-data.js" or clean.startswith("/assets/"):
            if catalog_store.active() is None:
                return str(CATALOG_DIR / "__invalid__")
            if clean == "/viewer-data.js":
                return str(catalog_store.viewer_data())
            return served_inside(catalog_store.assets(), clean[len("/assets/"):])
        return super().translate_path(path)

    def end_headers(self):
        # the page, its scripts and its data files change as the studio is worked on (a new sample dialogue, a
        # pull): never from the browser's cache, or a page would run old scripts with new ones (the pictures and
        # vendor/ may be)
        clean = self.path.split("?", 1)[0]
        if (clean.startswith(("/rigged/", "/api/")) or clean.endswith((".html", ".json")) or clean == "/"
                or (clean.endswith(".js") and not clean.startswith("/vendor/"))):
            self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def send_json(self, data, status=HTTPStatus.OK):
        with stage("json"):
            body = json.dumps(data, ensure_ascii=False).encode()
        self._sent = len(body)
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        with stage("send"):
            self.wfile.write(body)

    def send_refusal(self, error):
        """A request refused for the reason a check raised (ValueError, Korean): 400, or 409 with "noCatalog" when it
        needs the catalog and none is loaded (catalog_store.NoCatalog: the page shows its load screen)."""
        if isinstance(error, catalog_store.NoCatalog):
            return self.send_json({"error": str(error), "noCatalog": True}, HTTPStatus.CONFLICT)
        return self.send_json({"error": str(error)}, HTTPStatus.BAD_REQUEST)

    def timed(self, serve):
        """An API request answered, and how long it took with its steps (timing). Not a job's progress asked over and
        over, nor the page's own reports."""
        path = self.path.split("?", 1)[0]
        if not path.startswith("/api/") or path.startswith("/api/jobs/") or path == "/api/timing":
            return serve()
        _stages.steps, self._sent, started = {}, 0, time.time()
        try:
            return serve()
        except catalog_store.NoCatalog as e:  # (an API that needs the catalog, asked with none loaded)
            return self.send_refusal(e)
        finally:
            steps, _stages.steps = _stages.steps, None
            timing(f"{self.command} {path}", (time.time() - started) * 1000, kb=self._sent // 1024, **steps)

    def app_refused(self):
        """True when this request is for a feature the app leaves out (app_blocked): answered 404 here, before the
        request is read any further."""
        if not app_blocked(self.command, self.path):
            return False
        try:  # (a body on its way is read first: an answer sent over it can be lost to the connection's reset)
            self.rfile.read(min(int(self.headers.get("Content-Length") or 0), MAX_BODY))
        except (ValueError, OSError):
            pass
        self.send_json(APP_REFUSAL, HTTPStatus.NOT_FOUND)
        return True

    def do_GET(self):
        return self.app_refused() or self.timed(self.get)

    def do_POST(self):
        return self.app_refused() or self.timed(self.post)

    def page_timing(self):
        """POST /api/timing {"what", "ms", ...}: a step the page timed (a request with its answer read, an animation
        put up), into the same log."""
        try:
            length = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(length)) if 0 < length <= MAX_BODY else None
            ms = body.pop("ms")
            if not isinstance(ms, (int, float)) or isinstance(ms, bool):
                raise ValueError("ms: a number")
            info = {str(k)[:24]: (v if isinstance(v, (int, float)) else str(v)[:120]) for k, v in list(body.items())[:12]
                    if k != "what"}
            timing("page:" + str(body.get("what") or "")[:80], float(ms), **info)
        except (ValueError, TypeError, AttributeError, KeyError) as e:
            return self.send_json({"error": str(e)}, HTTPStatus.BAD_REQUEST)
        return self.send_json({})

    def get(self):
        path = self.path.split("?", 1)[0]
        if path == "/rig_test/index.html" and "draft=" in self.path:  # (the page with a 시안 in it)
            asked = parse_qs(self.path.partition("?")[2])
            try:
                body = outfit_drafts.page(asked["draft"][0], int(asked["v"][0]) if "v" in asked else None).encode()
            except (KeyError, ValueError):
                return self.send_error(HTTPStatus.NOT_FOUND)
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)
        if path == "/app-mode.js":  # (the page reads it before the catalog's data; served with a catalog loaded or not)
            script = app_mode_script()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/javascript; charset=utf-8")
            self.send_header("Content-Length", str(len(script)))
            self.end_headers()  # (no-store: a .js)
            return self.wfile.write(script)
        if path == "/viewer-data.js" and catalog_store.active() is None:  # (no catalog: the page shows its load screen)
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/javascript; charset=utf-8")
            self.send_header("Content-Length", str(len(NO_VIEWER_DATA)))
            self.end_headers()  # (no-store: a .js)
            return self.wfile.write(NO_VIEWER_DATA)
        if path == "/api/catalogs":
            return self.send_json(catalogs_info())
        if path == "/api/manifest":
            catalog_store.require()  # (none: 409, before the store's subprocess fails on it)
            manifest = catalog_rig.load_manifest()
            manifest.update(get_store_info())  # the motions as they are now (a fresh subprocess):
            for key, entry in manifest["items"].items():  # stale fragments show, even after edits
                entry["ready"] = catalog_rig.ready_motions(manifest, key)
            manifest["sharedRigs"] = catalog_rig.shared_rigs(Catalog())  # a face's colorings share one rig
            manifest["catalog"] = catalog_diff_info()  # (what the version in use changed; read each time: a save marks)
            return self.send_json(manifest)
        if path == "/api/jobs":
            with lock:
                listed = [summary(jobs[i]) for i in reversed(job_order) if i in jobs]
            return self.send_json(listed)
        if path.startswith("/api/jobs/"):
            job = jobs.get(path.rsplit("/", 1)[-1])
            return self.send_json(job) if job else self.send_json({"error": "no such job"}, HTTPStatus.NOT_FOUND)
        if path == "/api/sets":
            return self.send_json({"sets": list_sets()})
        if path == "/api/export/recent":
            return self.send_json(recent_exports())
        if path == "/api/chat/options":
            return self.send_json(chat_options())
        if path == "/api/rig-test/hips":
            return self.send_json({"saved": hip_widths(), "canSave": outfits_saved()})
        if path == "/api/rig-test/top-fits":
            return self.send_json({"saved": top_fits(), "canSave": outfits_saved()})
        if path == "/api/rig-test/parts":
            return self.send_json({"saved": part_overrides(), "canSave": outfits_saved(), "canCheck": not APP_MODE})
        if path == "/api/rig-test/part-history":
            return self.send_json(part_history((parse_qs(urlsplit(self.path).query).get("item") or [""])[0]))
        if path == "/api/rig-test/adjusted":
            return self.send_json(adjusted())
        if path == "/api/rig-test/rules":
            return self.send_json({"saved": joint_rules_v2(), "canSave": not APP_MODE})
        if path == "/api/rig-test/item-rules":
            return self.send_json({"saved": item_rules_v2(), "canSave": outfits_saved()})
        if path == "/api/rig/reflect":
            return self.send_json(reflect_info())
        if path == "/api/models":
            return self.send_json(models_info())
        if path == "/api/page-commits":
            return self.send_json(APP_REFUSAL if APP_MODE else check_all.page_commits(), HTTPStatus.NOT_FOUND if APP_MODE else HTTPStatus.OK)
        if path == "/api/check-runs":
            return self.send_json(check_runs())
        if path == "/api/engine-package":
            if not ENGINE_BUILD:
                return self.send_json({"error": ENGINE_BUILD_OFF}, HTTPStatus.NOT_FOUND)
            return self.send_json(engine_package.info())
        if path in MOTION_POSTS or path.startswith(("/api/motion-v2", "/api/item-drafts", "/api/outfit-drafts")):
            refused = self.foreign_origin()
            if refused:
                return self.send_json({"error": refused}, HTTPStatus.FORBIDDEN)
        if path == "/api/motion-ai/settings":
            return self.send_json(local_settings.ai_settings())
        if path == "/api/outfit-drafts":
            return self.send_json(outfit_drafts.saved())
        if path == "/api/memos":
            return self.send_json(memos.listed())
        if path == "/api/memos/kept":
            return self.send_json(memos.kept())
        if path == "/api/outfit-drafts/items":
            return self.send_json(outfit_drafts.item_memos())
        if path == "/api/outfit-drafts/svgs":
            asked = parse_qs(self.path.partition("?")[2])
            try:
                name, data = outfit_drafts.svg_zip(asked.get("key", [""])[0], int(asked.get("v", ["0"])[0]))
            except ValueError as e:
                return self.send_json({"error": str(e)}, HTTPStatus.BAD_REQUEST)
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", f'attachment; filename="{name}"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return None
        if path == "/api/outfit-drafts/memos":
            try:
                name, data = outfit_drafts.memo_file(parse_qs(self.path.partition("?")[2]).get("key", [""])[0])
            except ValueError as e:
                return self.send_json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Disposition", f'attachment; filename="{name}"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            return self.wfile.write(data)
        if path.startswith("/api/outfit-drafts/"):
            asked = parse_qs(self.path.partition("?")[2])
            try:
                got = outfit_drafts.read(path.rsplit("/", 1)[1], int(asked["v"][0]) if "v" in asked else None)
            except ValueError as e:
                return self.send_json({"error": str(e)}, HTTPStatus.NOT_FOUND)
            return self.send_json({k: v for k, v in got.items() if k not in ("items", "parts")} | {"converted": bool(got["items"] or got.get("catalog") or got["slot"] in outfit_drafts.WORN_ON), "fixed": sum(map(len, got["parts"].values()))})
        if path == "/api/item-lottie":
            try:
                return self.send_json(item_lottie_motions())
            except RuntimeError as e:
                return self.send_json({"error": f"v2 모션 목록을 읽지 못했습니다: {e}"}, HTTPStatus.INTERNAL_SERVER_ERROR)
        if path == "/api/motion-v2":
            return self.send_json(release_gate.with_state(motion_v2.saved(), rig_page()))
        if path.startswith("/api/motion-v2/release/"):
            try:
                return self.send_json(release_gate.told(release_gate.motion_of(path.rpartition("/")[2]), rig_page()))
            except ValueError as e:
                return self.send_json({"error": str(e)}, HTTPStatus.NOT_FOUND)
        if path == "/api/motion-v2/works":
            return self.send_json(motion_v2.works())
        if path == "/api/motion-v2/trash":
            return self.send_json(motion_v2.trashed())
        if path == "/api/item-drafts":
            return self.send_json(list_item_drafts())
        if path.startswith("/api/item-drafts/"):
            draft_id = unquote(path[len("/api/item-drafts/"):])
            try:
                return self.send_json(read_item_draft(draft_id))
            except ValueError as e:
                return self.send_json({"error": str(e)}, HTTPStatus.NOT_FOUND if DRAFT_ID.fullmatch(draft_id)
                                      else HTTPStatus.BAD_REQUEST)
        if path.startswith("/api/check-runs/"):
            data = check_run(unquote(path.rsplit("/", 1)[-1]))
            return self.send_json(data) if data else self.send_json({"error": "no such run"}, HTTPStatus.NOT_FOUND)
        if path.startswith("/api/"):
            return self.send_json({"error": "unknown endpoint"}, HTTPStatus.NOT_FOUND)
        return super().do_GET()

    def foreign_origin(self):
        """The reason (Korean) to refuse a request of 모션 만들기 sent by a page of another site, or None. A browser
        says where a cross-site request comes from (Origin); the studio page's own requests come from this server's
        http://127.0.0.1:<port> or http://localhost:<port>, or carry no Origin (a same-origin GET)."""
        origin = self.headers.get("Origin")
        if origin is None:
            return None
        port = self.server.server_address[1]
        if origin in (f"http://127.0.0.1:{port}", f"http://localhost:{port}"):
            return None
        return "다른 사이트에서 보낸 요청은 받지 않습니다. 스튜디오 화면(http://127.0.0.1:포트)에서 해 주세요"

    def motion_post(self):
        """The POSTs of MOTION_POSTS. They spend the team's key, delete a
        designer's motion, write .env.local and open the Finder, so a page of another site open in the browser must not reach them: 403
        for an Origin not this server's own (foreign_origin) and 415 for a body that is not said to be JSON (a
        cross-site POST of JSON needs a preflight, which this server never answers; a text/plain one needs none). 400
        with the reason in Korean for a request that is not one (the checks raise ValueError: the reason only in the
        answer, never logged); 409 for a job of a kind while one is going; anything else 500 with its
        traceback printed."""
        refused = self.foreign_origin()
        if refused:
            return self.send_json({"error": refused}, HTTPStatus.FORBIDDEN)
        if self.headers.get_content_type() != "application/json":
            return self.send_json({"error": "내용은 JSON(Content-Type: application/json)이어야 합니다"},
                                  HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
        limit = {"/api/motion-v2/create": CREATE_BODY_MAX, "/api/motion-v2/plan": CREATE_BODY_MAX, "/api/motion-v2/works": CREATE_BODY_MAX, "/api/outfit-drafts/draw": CREATE_BODY_MAX,  # (what is attached)
                 "/api/rig-test/export": RIG_TEST_EXPORT_MAX, "/api/rig-test/export-data": RIG_TEST_EXPORT_MAX,
                 "/api/rig-test/export-gif": MAX_EXPORT,         # (a motion's PNGs: 100 KB each at most)
                 "/api/motion-create/export-gif": MAX_EXPORT,    # (the Lottie the Lottie export takes)
                 "/api/import/work/check": WORK_IMPORT_BODY_MAX, "/api/import/work": WORK_IMPORT_BODY_MAX,
                 "/api/outfit-drafts": PART_BODY, "/api/outfit-drafts/parts": PART_BODY,
                 "/api/catalogs/load": CATALOG_BODY_MAX}.get(self.path, MAX_BODY)  # (a master catalog: 10 MB)
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > limit:
            most = (f"{catalog_store.MAX_MASTER_BYTES // 1_000_000} MB" if self.path == "/api/catalogs/load"
                    else f"{limit >> 20} MB")
            return self.send_json({"error": f"내용이 없거나 너무 큽니다 (최대 {most})"}, HTTPStatus.BAD_REQUEST)
        try:
            body = json.loads(self.rfile.read(length))
            if self.path in CATALOG_POSTS:
                return self.catalog_post(body)
            if self.path == "/api/item-lottie":
                answer, status = start_item_lottie(body)
                return self.send_json(answer, status)
            if self.path in ("/api/outfit-drafts", "/api/outfit-drafts/again", "/api/outfit-drafts/parts"):  # (시안: made and checked as a job)
                more = {"parts": save_draft_parts(body)} if self.path.endswith("/parts") else {}
                key, v = (outfit_drafts.add if self.path == "/api/outfit-drafts" else outfit_drafts.again)(body)
                job = new_job([], None, False, f"시안: {outfit_drafts.read(key, v)['name']} v{v}", "outfitdraft",
                              inputs={"key": key, "v": v})
                return self.send_json({**summary(job), "key": key, "v": v, **more}, HTTPStatus.ACCEPTED)
            if self.path == "/api/outfit-drafts/adopt":  # (시안 → 반영: git files written, the page made again)
                try:
                    return self.send_json(adopt_draft(body))
                except (RuntimeError, subprocess.TimeoutExpired) as e:
                    return self.send_json({"error": str(e)}, HTTPStatus.INTERNAL_SERVER_ERROR)
            if self.path == "/api/rig-test/build":  # (반영: a git file written, the page as build.py makes it)
                try:
                    return self.send_json(build_rig_test())
                except (RuntimeError, subprocess.TimeoutExpired) as e:
                    return self.send_json({"error": str(e)}, HTTPStatus.INTERNAL_SERVER_ERROR)
            if self.path == "/api/models/acting":  # (「엔진 불러오기」: it starts a program on this Mac)
                import model_loader
                try:
                    return self.send_json(model_loader.load(body), HTTPStatus.ACCEPTED)
                except model_loader.Busy as e:
                    return self.send_json({"error": str(e)}, HTTPStatus.CONFLICT)
            if self.path == "/api/motion-v2/outfits":
                asked = clean_outfits_request(body)
                return self.send_json(summary(new_job([], None, False, f"{'출시 점검' if asked.get('release') else '의상 대응'}: {asked['motion']['label']}", "motionoutfits", inputs=asked)), HTTPStatus.ACCEPTED)
            if self.path in ("/api/item-motion/plan", "/api/rig-test/parts/check",
                             "/api/motion-v2/create", "/api/motion-v2/plan", "/api/motion-v2/tips", "/api/motion-v2/fix", "/api/outfit-drafts/draw", "/api/outfit-drafts/mend"):
                with create_lock:  # (the check and the queuing as one: two at once never both go)
                    going = create_going()
                    if going:
                        busy = {"motionv2plan": "이미 연출안을 받고 있습니다", "itemplan": "이미 아이템 연출안을 받고 있습니다", "motionv2tips": "이미 점검 추천을 받고 있습니다",
                                "partcheck": "이미 조각을 검사하고 있습니다", "wordsmake": "이미 시안을 그리고 있습니다"}.get(
                            going["action"], "이미 모션을 만들고 있습니다")
                        return self.send_json({"error": f"{busy}. 끝난 뒤에 다시 해 주세요."}, HTTPStatus.CONFLICT)
                    if self.path == "/api/rig-test/parts/check":
                        inputs = clean_part_check(body)
                        job = new_job([], None, False, f"조각 검사: {inputs['facts'].get('item', '')}", "partcheck",
                                      inputs=inputs)
                    elif self.path == "/api/outfit-drafts/draw":
                        inputs = clean_words_request(body)
                        job = new_job([], None, False, create_label(inputs["request"], "말로 그리기"), "wordsmake", inputs=inputs)
                    elif self.path == "/api/outfit-drafts/mend":
                        inputs = clean_mend_request(body)
                        job = new_job([], None, False, create_label(inputs["request"], "점검하고 고치기"), "wordsmake", inputs=inputs)
                    elif self.path in ("/api/motion-v2/tips", "/api/motion-v2/fix"):
                        tips = self.path.endswith("tips")
                        inputs = (motion_v2.clean_tips_request if tips else motion_v2.clean_fix_request)(body)
                        job = new_job([], None, False, create_label(inputs["previous"]["label"], "점검 추천" if tips else "추천으로 고치기"),
                                      "motionv2tips" if tips else "motionv2fix", inputs=inputs)
                    elif self.path in ("/api/motion-v2/create", "/api/motion-v2/plan"):
                        inputs, plan = motion_v2.clean_request(body), self.path.endswith("plan")
                        job = new_job([], None, False, create_label(inputs["request"], "v2 연출안" if plan else "v2 모션"),
                                      "motionv2plan" if plan else "motionv2", inputs=inputs)
                    else:
                        inputs = clean_item_plan_request(body)
                        job = new_job([], None, False, create_label(inputs["request"], "아이템 연출안"), "itemplan",
                                      inputs=inputs)
                return self.send_json(summary(job), HTTPStatus.ACCEPTED)
            act = {"/api/motion-ai/settings": save_ai_settings,
                   "/api/motion-create/export-gif": export_gif, "/api/export/reveal": reveal_export,
                   "/api/rig-test/export": export_rig_test, "/api/rig-test/export-gif": export_rig_test_gif, "/api/rig-test/export-data": export_rig_test_data,
                   "/api/rig-test/avatar": rig_test_avatar,
                   "/api/outfit-drafts/trash": outfit_drafts.trash, "/api/outfit-drafts/note": outfit_drafts.note,
                   "/api/outfit-drafts/confirm": outfit_drafts.confirm,
                   "/api/memos": memos.save, "/api/memos/keep": memos.keep,
                   "/api/motion-v2/save": save_motion_v2, "/api/motion-v2/trash": trash_motion_v2, "/api/motion-v2/works": motion_v2.keep_work,
                   "/api/motion-v2/link": link_motion_v2, "/api/motion-v2/cancel": cancel_motion_v2,
                   "/api/export/work": lambda body: export_work(only_memos=isinstance(body, dict) and body.get("only") == "memos"),
                   "/api/import/work/check": work_import_check, "/api/import/work": work_import_apply,
                   "/api/item-motion/item": item_motion_info, "/api/item-motion/preview": item_motion_preview,
                   "/api/item-motion/save": item_motion_save,
                   "/api/item-drafts/delete": delete_item_drafts}[self.path]
            return self.send_json(act(body))
        except ValueError as e:  # (json.JSONDecodeError is one; NoCatalog too: 409)
            return self.send_refusal(e)
        except Exception as e:  # noqa: BLE001 - the studio shows it
            traceback.print_exc()
            return self.send_json({"error": f"{type(e).__name__}: {e}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def catalog_post(self, body):
        """POST /api/catalogs/load, /refetch, /switch, /delete (through motion_post: this server's page only, JSON only). A switch
        or a delete waits for the jobs going (409); a name not in the list is a 400; a switch writes current, answers
        and runs the server again (restart)."""
        if self.path == "/api/catalogs/load":
            answer, status = load_catalog(body)
            return self.send_json(answer, status)
        if self.path == "/api/catalogs/refetch":
            answer, status = queue_catalog("빠진 아이템 다시 받기", {"refetch": True})
            return self.send_json(answer, status)
        if jobs_going():
            return self.send_json({"error": JOBS_GOING}, HTTPStatus.CONFLICT)
        name = catalog_name(body)
        if self.path == "/api/catalogs/delete":
            catalog_store.delete_version(name)
            return self.send_json({"versions": catalog_store.versions()})
        catalog_store.set_current(name)
        self.send_json({"restarting": True})
        restart(self.server, unpin=True)

    def post(self):
        if self.path == "/api/timing":
            return self.page_timing()
        if self.path in MOTION_POSTS:
            return self.motion_post()
        if self.path == "/api/export/lottie":  # (its own limit: a motion is often over 1 MB)
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > MAX_EXPORT:
                return self.send_json({"error": "body required (at most 64 MB)"}, HTTPStatus.BAD_REQUEST)
            try:
                return self.send_json(export_lottie(json.loads(self.rfile.read(length))))
            except (ValueError, TypeError) as e:
                return self.send_refusal(e)
        if self.path not in ("/api/jobs", "/api/acting", "/api/acting/write", "/api/chat", "/api/chat/prepare",
                             "/api/check-runs", "/api/engine-package"):
            return self.send_json({"error": "unknown endpoint"}, HTTPStatus.NOT_FOUND)
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_BODY:
            return self.send_json({"error": "body required (at most 1 MB)"}, HTTPStatus.BAD_REQUEST)
        if self.path == "/api/check-runs":
            try:
                body = json.loads(self.rfile.read(length))
                groups = body.get("groups") or check_all.USUAL
                if not isinstance(groups, list) or not groups or not all(g in check_all.GROUPS for g in groups):
                    raise ValueError(f"groups: some of {', '.join(check_all.GROUPS)}")
                items = body.get("items") or []
                if not isinstance(items, list) or (items and (set(groups) - set(check_all.USUAL) or not set(items) <= set(check_all.v2_outfits()))):
                    raise ValueError('items: v2 옷의 목록, groups는 "move", "outline", "combo", "same"만')
            except (ValueError, TypeError, AttributeError) as e:
                return self.send_refusal(e)
            quick, types = bool(body.get("quick")), bool(body.get("types")) and not items
            changed = bool(body.get("changed")) and not (quick or types or items)
            if (changed or "diff" in groups) and APP_MODE:  # (it asks Node what changed; there is no git)
                return self.send_json(APP_REFUSAL, HTTPStatus.NOT_FOUND)
            before = body.get("before")
            if before is not None and ("diff" not in groups or before not in [c["id"] for c in check_all.page_commits()]):
                return self.send_json({"error": "before: /api/page-commits에 있는 커밋만"}, HTTPStatus.BAD_REQUEST)
            label = ("빠른 점검: " if quick else "대표 점검: " if types else "바뀐 것만 점검: " if changed else "전체 점검: ") + ", ".join(check_all.GROUPS[g] for g in groups)
            if items:
                label = f"옷 점검: {', '.join(items)}"[:80]
            job = new_job([], None, False, label, "checkall", {"groups": groups, "quick": quick, "items": items, **({"types": True} if types else {}), **({"changed": True} if changed else {}), **({"before": before} if before else {})})
            return self.send_json(summary(job), HTTPStatus.ACCEPTED)
        if self.path == "/api/engine-package":
            if not ENGINE_BUILD:
                return self.send_json({"error": ENGINE_BUILD_OFF}, HTTPStatus.NOT_FOUND)
            try:
                request, label = clean_package(json.loads(self.rfile.read(length)))
            except (ValueError, TypeError) as e:
                return self.send_refusal(e)
            with lock:  # (one at a time: a second would build over the first's folders)
                going = next((j for j in jobs.values() if j["action"] == "package" and j["state"] in ("queued", "running")), None)
            job = going or new_job([], None, False, label, "package", request)
            return self.send_json(summary(job), HTTPStatus.ACCEPTED)
        if self.path in ("/api/acting", "/api/acting/write", "/api/chat", "/api/chat/prepare"):
            import dialogue_writer
            try:
                act = {"/api/acting": perform, "/api/acting/write": write_lines, "/api/chat": chat,
                       "/api/chat/prepare": prepare_chat}[self.path]
                return self.send_json(act(json.loads(self.rfile.read(length))))
            except (ValueError, TypeError) as e:  # json.JSONDecodeError is a ValueError
                return self.send_refusal(e)
            except dialogue_writer.WriterUnavailable as e:
                return self.send_json({"error": str(e)}, HTTPStatus.SERVICE_UNAVAILABLE)
            except Exception as e:  # noqa: BLE001 - the studio shows it
                traceback.print_exc()
                return self.send_json({"error": f"{type(e).__name__}: {e}"}, HTTPStatus.INTERNAL_SERVER_ERROR)
        try:
            body = json.loads(self.rfile.read(length))
            if app_blocked_job(body):  # (a job of a left-out feature: before its selection is read)
                return self.send_json(APP_REFUSAL, HTTPStatus.NOT_FOUND)
            items, motions = validate(body)
        except (ValueError, TypeError, json.JSONDecodeError) as e:
            return self.send_refusal(e)
        job = new_job(items, motions, bool(body.get("force")), str(body.get("label") or "")[:80])
        return self.send_json(summary(job), HTTPStatus.ACCEPTED)

    def do_PUT(self):
        if self.app_refused():
            return
        path = self.path.split("?", 1)[0]
        if path in ("/api/check-ignores", "/api/check-base"):
            length = int(self.headers.get("Content-Length") or 0)
            try:
                if length <= 0 or length > MAX_BODY:
                    raise ValueError("body required")
                return self.send_json((set_ignored if path == "/api/check-ignores" else approve_check)(json.loads(self.rfile.read(length))))
            except (ValueError, TypeError) as e:
                return self.send_refusal(e)
        puts = {"/api/rig-test/hips": save_hip_width, "/api/rig-test/parts": save_part_override,
                "/api/rig-test/top-fits": lambda body: {"saved": save_top_fit(body)},
                "/api/rig-test/item-rules": lambda body: {"saved": save_item_rules_v2(body)},
                "/api/rig-test/rules": lambda body: {"saved": save_joint_rules_v2(body)}}
        if path in puts:  # (what the 리깅 테스트's page saves)
            if APP_MODE if path == "/api/rig-test/rules" else not outfits_saved():
                return self.send_json(APP_REFUSAL, HTTPStatus.NOT_FOUND)
            refused = self.foreign_origin()
            if refused:
                return self.send_json({"error": refused}, HTTPStatus.FORBIDDEN)
            length = int(self.headers.get("Content-Length") or 0)
            try:
                if length <= 0 or length > (PART_BODY if path == "/api/rig-test/parts" else MAX_BODY):
                    raise ValueError("body required")
                return self.send_json(puts[path](json.loads(self.rfile.read(length))))
            except (ValueError, TypeError) as e:
                return self.send_refusal(e)
        if path.startswith("/api/check-runs/") and path.endswith("/keep"):
            length = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(length)) if 0 < length <= MAX_BODY else {}
                return self.send_json(keep_run(unquote(path.split("/")[-2]), body))
            except (ValueError, TypeError) as e:
                return self.send_refusal(e)
        if not path.startswith("/api/sets/"):
            return self.send_json({"error": "unknown endpoint"}, HTTPStatus.NOT_FOUND)
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_BODY:
            return self.send_json({"error": "body required (at most 1 MB)"}, HTTPStatus.BAD_REQUEST)
        try:
            body = json.loads(self.rfile.read(length))
        except json.JSONDecodeError as e:
            return self.send_json({"error": str(e), "errors": []}, HTTPStatus.BAD_REQUEST)
        try:
            return self.send_json(save_set(unquote(path[len("/api/sets/"):]), body))
        except ValueError as e:
            return self.send_refusal(e)

    def do_DELETE(self):
        if self.app_refused():
            return
        path = self.path.split("?", 1)[0]
        if path == "/api/check-kept":
            return self.send_json({"removed": check_all.unkeep_all()})
        if path.startswith("/api/check-runs/") and path.endswith("/keep"):
            try:
                return self.send_json(keep_run(unquote(path.split("/")[-2]), None, keep=False))
            except ValueError as e:
                return self.send_refusal(e)
        if not path.startswith("/api/sets/"):
            return self.send_json({"error": "unknown endpoint"}, HTTPStatus.NOT_FOUND)
        try:
            return self.send_json({"deleted": delete_set(unquote(path[len("/api/sets/"):]))})
        except ValueError as e:
            return self.send_refusal(e)


def validate(body):
    """(items, motions) from a job request; only known slots, items and motions pass."""
    if not isinstance(body, dict):
        raise ValueError("JSON object expected")
    catalog = Catalog()
    if isinstance(body.get("selection"), dict):
        selection = {str(k): (None if v is None else str(v)) for k, v in body["selection"].items()}
        items = catalog.selected_items(selection)
    elif isinstance(body.get("items"), list):
        items = []
        for entry in body["items"]:
            slot, item = (str(x) for x in entry)
            if slot != "base" and not catalog.item(slot, item):
                raise ValueError(f"unknown item {slot}/{item}")
            items.append((slot, item))
    else:
        raise ValueError('"selection" or "items" required')
    known = set(catalog_rig.all_motions())
    motions = body.get("motions")
    if motions is not None:
        if not isinstance(motions, list) or not set(map(str, motions)) <= known:
            raise ValueError(f"motions must be a subset of {sorted(known)}")
        motions = [str(m) for m in motions]
    return items, motions


def summary(job):
    out = {k: job[k] for k in ("id", "label", "action", "state", "done", "total", "message", "created")}
    if job.get("run"):
        out["run"] = job["run"]
    return out


def listeners(port):
    """PIDs of the processes listening on the port (lsof; none when it cannot tell)."""
    try:
        out = subprocess.run(["lsof", "-t", f"-iTCP:{port}", "-sTCP:LISTEN"], capture_output=True, text=True).stdout
    except FileNotFoundError:
        return []
    return [int(p) for p in out.split()]


def is_studio_server(pid):
    """Is the process an Avatar Studio server (this script, not e.g. its tests)?"""
    cmd = subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True).stdout.split()
    return pid != os.getpid() and any(Path(arg).name == Path(__file__).name for arg in cmd)


class StudioHTTPServer(ThreadingHTTPServer):
    """The viewer opens with dozens of requests at once (the thumbnails, an avatar's parts): they wait in the queue
    till the server takes them. Python's own queue holds 5, and the ones over it were reset (a part gone missing)."""
    request_queue_size = 128


def stop_earlier(port, wait=5.0):
    """An earlier studio server on the port stopped, and the port let go, before this one touches the catalogs: it may
    still be writing its work or loading a catalog (main clears what a load left and moves the old work next). Exits
    when another program holds the port, or the port is still held after `wait` s."""
    pids = listeners(port)
    if not pids:
        return
    if not all(map(is_studio_server, pids)):
        sys.exit(f"port {port} is in use by another program (see: lsof -iTCP:{port} -sTCP:LISTEN)")
    for pid in pids:
        os.kill(pid, signal.SIGTERM)
    print(f"stopped the studio server already on port {port} (pid {', '.join(map(str, pids))})", flush=True)
    deadline = time.time() + wait
    while listeners(port):
        if time.time() > deadline:
            sys.exit(f"port {port} is still in use after stopping the earlier studio server")
        time.sleep(0.1)


def bind(port, wait=5.0):
    """The server on the port. An earlier studio server there is stopped first: it would keep
    rigging with the pipeline as it was when it started. Exits when another program holds the port."""
    deadline = None
    while True:
        try:
            return StudioHTTPServer(("127.0.0.1", port), Handler)
        except OSError as e:
            if e.errno != errno.EADDRINUSE:
                raise
            if deadline is None:
                pids = listeners(port)
                if not pids or not all(map(is_studio_server, pids)):
                    sys.exit(f"port {port} is in use by another program (see: lsof -iTCP:{port} -sTCP:LISTEN)")
                for pid in pids:
                    os.kill(pid, signal.SIGTERM)
                print(f"stopped the studio server already on port {port} (pid {', '.join(map(str, pids))})",
                      flush=True)
                deadline = time.time() + wait
            elif time.time() > deadline:
                sys.exit(f"port {port} is still in use after stopping the earlier studio server")
            time.sleep(0.1)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()
    load_app_settings()  # (first: what the app saved, as ./studio.sh's .env.local is for a checkout)
    stop_earlier(args.port)  # (first: an earlier server may still be writing its work or loading a catalog)
    catalog_store.clear_incoming()  # (what a load cut off by a stop left)
    moved = catalog_store.migrate_legacy()  # (this Mac's work of before versions, once)
    if moved:
        print(f"카탈로그 {moved}와 그 작업(rigged, 점검 기록)을 {catalog_store.catalogs_dir() / moved}로 옮겼습니다",
              flush=True)
    # the version in use (or none) fixed for this server's life and its jobs': a switch from the terminal waits for a
    # restart instead of mixing the new catalog's files with the old one's work (catalog_store.pin)
    pinned = catalog_store.pin()
    if moved or pinned:
        return restart()  # (every module read its paths as it was imported: run again to read the pinned folder's)
    server = bind(args.port)
    given = outfit_drafts.take_given()
    if given:
        print(f"함께 받은 만든 아이템 {given}개를 시안에 넣었습니다", flush=True)
    # (a stop by signal is an exit: the acting model this studio loaded stops with it, model_loader's atexit)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    threading.Thread(target=worker, daemon=True).start()
    threading.Thread(target=create_worker, daemon=True).start()
    threading.Thread(target=outfits_worker, daemon=True).start()
    print(f"Avatar Studio: http://127.0.0.1:{args.port}/viewer.html  (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
