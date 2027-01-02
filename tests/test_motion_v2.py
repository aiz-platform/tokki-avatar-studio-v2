"""파츠 v2 motions made by words (pipeline/motion_v2.py): the answer held to the rig, kept apart from v1's, and the page's
way through it (the fake connection: no AI)."""
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "pipeline")]
import motion_v2  # noqa: E402
from studio_fixtures import _raw, pass_check, server  # noqa: E402,F401  (the studio in this process, MOTION_AI=fake)


def raw(tracks, **more):
    return {"label": "시험", "about": "", "cannot": "", "frames": 60, "face": "", "over": "", **more,
            "tracks": [{"channel": c, "keys": [{"f": f, "v": v} for f, v in keys]} for c, keys in tracks.items()]}


def test_an_answer_is_held_to_what_the_rig_can_show():
    got, fixes = motion_v2.clean_motion(raw({"elbowR": [(5, 900), (6, -900), (70, 40)], "head": [(0, 5), (60, 5)]}, face="tired"))
    assert got["frames"] == 90 and any("90프레임" in f for f in fixes)  # (as long as its face)
    for channel, keys in got["tracks"].items():
        lo, hi, most, _ = motion_v2.CHANNELS[channel]
        assert keys[0] == [0, 0] and keys[-1] == [90, 0] and all(lo <= v <= hi for _, v in keys)
        assert all(abs(b[1] - a[1]) <= most * (b[0] - a[0]) + 0.01 for a, b in zip(keys, keys[1:])), (channel, keys)
    assert sum("elbowR" in f for f in fixes) == 2, fixes  # (the range, the speed)
    assert motion_v2.clean_motion(got) == (got, [])  # (what is kept reads back the same)


@pytest.mark.parametrize("bad", [
    None, [], {"frames": "60"}, raw({}), raw({"wing": [(0, 1)]}), raw({"head": [(3, 5)]}, face="../x"),
    raw({"head": [(3, float("nan"))]}), raw({"head": [(f, f % 9) for f in range(60)] * 2 + [(f, 1) for f in range(100, 200)]}, frames=240),
    {**raw({}), "tracks": {"head": "x"}}])
def test_what_is_no_motion_is_refused(bad):
    with pytest.raises(ValueError):
        motion_v2.clean_motion(bad)


def test_the_examples_and_the_faces_are_the_rigs_own():
    page = json.loads((ROOT / "catalog" / "motion_layers.json").read_text())["motions"]
    assert set(motion_v2.faces()) == set(page) and "wave" in page
    text = motion_v2.system_text()
    assert all(f"- {c}:" in text for c in motion_v2.CHANNELS) and motion_v2.POSES in text


def test_a_hand_behind_the_head_is_kept_as_told_and_not_made_up_for_an_older_motion():
    move = {"tracks": [{"channel": "elbowR", "keys": [{"f": 0, "v": 0}, {"f": 20, "v": 120}, {"f": 60, "v": 0}]}]}
    raw = {"label": "x", "frames": 60, "face": "", "over": "", **move}
    assert "behind" not in motion_v2.clean_motion(raw)[0]
    assert motion_v2.clean_motion({**raw, "behind": "R"})[0]["behind"] == "R"
    assert motion_v2.clean_motion({**raw, "behind": "<b>"})[0]["behind"] == ""
    fitted = motion_v2.clean_motion({**raw, "behind": "", "fits": {"skirt": {**move, "over": "", "behind": "L"}}})[0]
    assert fitted["behind"] == "" and fitted["fits"]["skirt"]["behind"] == "L"
    assert motion_v2.clean_motion(fitted)[0] == fitted
    assert "behind" in motion_v2._schema()["required"] and '"behind"' in motion_v2.system_text()


def test_the_arm_poses_told_to_the_ai_are_those_of_the_converted_motions():
    """A pose mended there and not here was made wrong again by the AI (the hands clasped on one spot)."""
    made = {n.targets[0].id: n.value for n in ast.parse((ROOT / "tools" / "pose_rig_lab" / "studio_motions.py").read_text()).body
            if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name)}  # (read, not imported: it converts as it is)
    pose = lambda name: ast.literal_eval(made[name])  # noqa: E731
    of = [tuple(map(pose, names.split())) for names in ("CLASP_CHEST", "CLASP_LOW", "CROSSED", "DEFEND", "CHIN_L PROP_R", "CHEST_L", "HIPS", "HOORAY", "SCRATCH_R", "IDEA_R", "EXPLAIN_R", "LIMP")]
    sides = lambda p: {sd: (p["upper" + sd] + 64 if sd == "L" else 64 - p["upper" + sd], p["fore" + sd] * (1 if sd == "L" else -1), "fore" + sd in p.get("front", []))  # noqa: E731
                       for sd in "LR" if "upper" + sd in p}
    lines = motion_v2.POSES.splitlines()
    assert len(lines) == len(of)
    for line, poses in zip(lines, of):
        told = line.split(":", 1)[1]
        for part, pose in zip(told.split(";"), poses, strict=True):  # (a line of two arms: each its own)
            arms, elbows = ({sd or "both": int(v) for sd, v in re.findall(rf"\b{ch}([LR]?) (-?\d+)", part)} for ch in ("arm", "elbow"))
            over = "over" in part and "not over" not in part
            for sd, want in sides(pose).items():
                assert (arms.get(sd, arms.get("both")), elbows.get(sd, elbows.get("both")), over) == want, line


def test_a_motion_is_made_changed_saved_and_kept_apart(server, tmp_path):  # noqa: F811
    assert server.get("/api/motion-v2") == []
    server.post("/api/motion-v2/create", {"request": " "}, expect=400)
    server.post("/api/motion-v2/create", {"request": "더 크게", "previous": {"frames": 60, "tracks": {"wing": []}}}, expect=400)
    first = server.wait(server.post("/api/motion-v2/create", {"request": "손 흔들어 줘"}, expect=202)["id"])["result"]
    again = server.wait(server.post("/api/motion-v2/create", {"request": "덜", "previous": first["motion"]}, expect=202)["id"])["result"]
    assert max(v for _, v in first["motion"]["tracks"]["elbowR"]) > max(v for _, v in again["motion"]["tracks"]["elbowR"])
    server.post("/api/motion-v2/save", {"motion": first["motion"], "label": " "}, expect=400)
    kept = server.post("/api/motion-v2/save", {"motion": first["motion"], "label": "인사", "request": "손 흔들어 줘"})
    (listed,) = server.get("/api/motion-v2")
    assert listed == kept and motion_v2.NAME.fullmatch(kept["name"]) and kept["label"] == "인사"
    assert (tmp_path / "user_motions" / "v2" / f"{kept['name']}.json").is_file()
    (tmp_path / "user_motions" / "v2" / "m2_00000000.json").write_text("{")  # (one that cannot be read: skipped)
    assert server.get("/api/motion-v2") == [kept]


def test_a_kept_motion_is_saved_over_trashed_and_put_back(server):  # noqa: F811
    motion = motion_v2.clean_motion(motion_v2.fake_motion("", None))[0]
    post = lambda body, **k: server.post("/api/motion-v2/trash", body, **k)  # noqa: E731
    one = server.post("/api/motion-v2/save", {"motion": motion, "label": "하나", "request": ""})
    two = server.post("/api/motion-v2/save", {"motion": {**motion, "frames": 80}, "label": "둘", "request": "길게", "name": one["name"]})
    assert two["name"] == one["name"] and two["created"] == one["created"] and server.get("/api/motion-v2") == [two]
    (old,) = server.get("/api/motion-v2/trash")
    assert old["label"] == "하나"  # (what was saved over is not lost)
    got = post({"do": "restore", "id": old["id"]})
    assert sorted(m["label"] for m in got["motions"]) == ["둘", "하나"] and len({m["name"] for m in got["motions"]}) == 2 and got["trash"] == []
    got = post({"do": "trash", "name": two["name"]})
    assert [m["label"] for m in got["motions"]] == ["하나"] and [t["label"] for t in got["trash"]] == ["둘"]
    assert two in post({"do": "restore", "id": got["trash"][0]["id"]})["motions"]  # (its own name again)
    gone = post({"do": "trash", "name": two["name"]})["trash"][0]["id"]
    assert post({"do": "purge", "id": gone})["trash"] == []
    for bad in ({"do": "purge", "id": gone}, {"do": "trash", "name": "../m2_00000000"}, {"do": "restore", "id": "../x"}, {"do": "trash", "name": "wave"}, {"do": "x"}, []):
        post(bad, expect=400)
    server.post("/api/motion-v2/save", {"motion": motion, "label": "셋", "request": "", "name": "m2_00000000"}, expect=400)


def test_a_kept_motion_goes_into_the_engine_package_once_marked(server):  # noqa: F811
    motion = motion_v2.clean_motion(motion_v2.fake_motion("", None))[0]
    post = lambda do, name: server.post("/api/motion-v2/trash", pass_check(name) if do == "release" else {"do": do, "name": name})["motions"]  # noqa: E731
    name = server.post("/api/motion-v2/save", {"motion": motion, "label": "인사", "request": ""})["name"]
    assert motion_v2.released() == []
    assert [m["release"] for m in post("release", name)] == [True] and [m["name"] for m in motion_v2.released()] == [name]
    post("test", name)
    assert motion_v2.released() == []
    post("release", name)
    server.post("/api/motion-v2/save", {"motion": motion, "label": "인사", "request": "", "name": name})  # (changed: looked at again first)
    assert motion_v2.released() == []


def test_the_page_makes_plays_and_saves_one(server):  # noqa: F811
    done = subprocess.run(["node", str(ROOT / "tests" / "viewer_motion_v2.js"), f"{server.base}/rig_test/index.html?view=motions"],
                          capture_output=True, text=True, cwd=ROOT, timeout=120)
    assert done.returncode == 0, done.stderr
    got = json.loads(done.stdout)
    assert got["errors"] == [], got
    assert got["draft"] == {"playing": "draft", "group": False, "face": "smile", "kept": True, "again": True, "box": "",  # (the box emptied once it is made)
                            "history": [["시안 1 · 손 흔들어 줘", "false", "18px"], ["시안 2 · 덜", "true", "18px"]],  # (the second under the first it goes on from, on one edge)
                            "thread": ["손 흔들어 줘", "↳ 시안 1에서 이어서덜"]}, got
    assert got["screen"] == [[False, True], [True, False], "새 모션 만들기", True], got
    assert got["emptyGap"][0] < 30 and got["emptyGap"][1:] == [0, [0, True, True, 4, True]], got["emptyGap"]  # (nothing yet: the box right under the title, no hint; 「아직 시안이 없습니다」 after a small dot of its words' colour where the labels begin, in line with it)
    assert got["first"] == [140, 1, False, "작업 내역 1"], got  # (the record: the way to the one picked only)
    assert got["server"] == [[2], 0], got["server"]
    # a work as the page makes one, taken in by another studio (작업 불러오기): nothing the page keeps is lost. A new field goes in
    # motion_v2.clean_work too (and see WORK_FORMAT)
    work = got["wholeWork"]
    clean = motion_v2.clean_work(work, work["id"])
    lost = [set(a) - set(b) for a, b in ((work, clean), (work["card"], clean["card"]), *zip(work["versions"], clean["versions"]))]
    assert not any(lost), lost
    assert got["broughtIn"][0][-1] == "받은 작업" and got["broughtIn"][1:] == ["broughtin1", 2, "draft", 1], got["broughtIn"]
    assert got["reloaded"]["about"] and got["reloaded"]["playing"] == "draft" and got["reloaded"]["list"], got  # (not lost with the page: it was paid for)
    assert got["saved"]["first"] == "<b>인사</b>" and got["saved"]["group"] == "내가 만든 모션" and got["saved"]["kept"] == 0, got  # (saved: gone from 작업 내역)
    assert got["saved"]["bold"] == 0 and got["saved"]["playing"].startswith("m2_"), got  # (the name shown as text)
    assert got["meanwhile"] == ["another001", True, ["another001"], ["another001"]], got["meanwhile"]
    assert got["feet"] == [246, 258] and got["rest"] is True, got
    assert got["side"] == {"none": [], "same": True, "still": [], "mirrored": [], "own": True}, got["side"]
    assert got["worn"] == [[k, True, True, 0, True] for k in ("squat", "jump_squat", "lunge", "disco", "dance_combo", "hi_step", "knee_dance")], got
    assert got["face"] == [30, 60], got  # (a 60-frame face over 120 frames: as long as the motion)
    assert got["code"] == [False, True] and got["bar"] == [["btnMadeEdit", "btnMotionMemo", "btnExportPick", "btnMadeRelease", "btnMadeTrash"], True], got
    assert got["groups"] == ["내가 만든 모션", "동작", "감정"], got["groups"]
    assert got["release"] == [["「」 모션을 출시 탭에 추가했습니다", True, "출시에서 빼기", False], ["「」 모션을 출시 탭에서 뺐습니다", True, "출시에 넣기", True], [False, False], [True]], got["release"]
    assert got["gate"] == {"outfits": "의상 2벌에서 문제를 찾지 못했습니다. 재생을 보고 확인해 주세요.", "before": [True, True], "after": False, "drawn": 4, "worn": True}, got["gate"]
    assert got["edit"] == {"title": "「<b>인사</b>」 편집", "save": "이 모션에 저장", "name": "<b>인사</b>", "history": "원본"}, got
    assert got["same"] == {"n": 63, "bad": [], "told": True}, got["same"]
    # 왼쪽 · 오른쪽으로 이동: from the rest pose back to it, the one the mirror of the other, every round as the first and the foot
    # that stands still on the ground, a movement of its own in an outfit that holds the legs; one made over it keeps its look, its effects and those
    assert got["walk"] == {"rest": True, "mirror": True, "floor": True, "fits": ["skirt", "long"], "round": True, "stands": True, "kept": [True, 14, ["skirt", "long"]]}, got["walk"]
    assert got["laid"] == [9, True, True, True, True], got["laid"]
    assert got["ownBefore"] == {"title": "「축하 · 만세」 편집", "save": ["새 모션으로 저장", True, True], "picked": "auto_celebrate"}, got["ownBefore"]
    assert got["ownOrigin"] == ["auto_celebrate", True], got["ownOrigin"]
    assert got["plan"] == {"items": [["흐름", False, ""], ["얼굴", False, ""], ["팔과 손", False, ""]], "picked": "미소", "off": [True, False], "tags": 0,
                           "read": False, "details": 0, "box": ""}, got["plan"]  # (short: no reading, the details folded)
    assert got["planMore"] is True, got
    assert got["refined"]["items"][2] == ["팔과 손", False, "코멘트 반영"] and got["refined"]["picked"] == "윙크", got["refined"]
    assert got["arms"] == "더 높이: 반영했습니다" and got["keptPlan"]["items"][1] == ["얼굴", True, ""], got  # (kept over a reload: it was paid for)
    assert got["planMade"] == ["draft", 1, False, True, True, True, True], got["planMade"]  # (the card gone into the version, folded in the record)
    assert got["replan"] == [1, False], got["replan"]
    assert got["base"] == ["「축하 · 만세」 편집", "<i>인사</i>", "auto_celebrate", False, "auto_celebrate", 1], got["base"]
    refs = got["refs"]
    assert refs["over"] == [True, True, True] and not refs["off"] and refs["names"] == ["이미지1", "로티1", "이미지2"] and refs["says"] == 2 and refs["tags"] == 0, refs
    assert refs["sizes"][:2] == [[1568, 784], [1536, 1072]] and refs["moves"] and refs["text"].startswith("1.0초 길이의 움직이는 그림, 순간 6개"), refs
    assert refs["box"] == "<i>인사</i> @이미지1 @로티1 @이미지2 " and refs["shown"] and refs["clear"] == "rgba(0, 0, 0, 0)", refs  # (dropped: a space, then each mention)
    assert [x[0] for x in refs["blue"]] == ["@이미지1", "@로티1", "@이미지2"] and all(x[1] is True for x in refs["blue"]), refs["blue"]
    assert got["pickPaste"] == ["@로티2 ", "붙여 @로티2 "], got["pickPaste"]  # (picked into an empty box, pasted after words)
    assert got["dropEmpty"][1] == 1 and got["dropEmpty"][0].startswith("@") and got["dropEmpty"][0].endswith(" "), got["dropEmpty"]  # (an empty box: the mention first)
    assert "@이미지9" in got["gone"][0] and got["gone"][1] is False, got["gone"]
    assert got["going"] == ["", "시안 1 만드는 중", True, "시안 1 · 만드는 중…", False, True, True, True], got["going"]
    assert got["goingList"] == [False, True, True, True, True], got["goingList"]
    # [시안 3에서 이어서 | 새로운 시안으로 시작하기]: anew, the record empty but a line, the 시안 all in the list; and back
    on, fresh = "시안 3에서 이어서", "새로운 시안으로 시작하기"
    assert got["anew"] == [[[on, "true"], [fresh, "false"]], [[on, "false"], [fresh, "true"]], None, "처음부터 새 시안을 만듭니다. 이전 시안 3개는 오른쪽 목록에 그대로 있습니다.", 3, 2, 0], got["anew"]
    linked = got["linked"]  # (what was attached sent with the first and gone from the box)
    assert linked["done"] and "@이미지1(그림), @로티1(그림), @이미지2(그림)" in linked["about"] and linked["refs"] == 0 and "시안 3에서 이어서" in linked["from"], linked
    assert linked["rows"] == [["원본", "34px", True], ["시안 1 · 이렇게 @이미지1", "34px", True], ["시안 2 · 덜", "34px", False], ["시안 3 · 덜", "34px", True]], linked["rows"]
    assert linked["thread"] == 2 and linked["bends"] == [1, 0], linked  # (the cards on one edge; 시안 2 alone, a branch beside the way to 시안 3, off to the side)
    assert got["stopped"] == [False, "더 크게", "만들기를 멈췄습니다. 요청과 연출안을 만들기 전 그대로 되돌렸습니다.", True, False, False], got["stopped"]
    assert got["stoppedLater"] == [0, False], got["stoppedLater"]  # (the answer that came after thrown away)
    first, left, asked, n = got["deleted"]
    assert first == [4, 1, True] and left == 1 and n == 1, got["deleted"]  # (시안 1 stays as its words while 2 and 3 go on from it, and goes with them)
    assert "이어서 만든 시안 2 · 시안 3은(는) 남고" in asked[0] and asked[1].endswith("되돌릴 수 없습니다."), asked
    assert got["binWork"][0] == 1 and "작업을 삭제할까요?" in got["binWork"][1] and got["binWork"][2:] == [0, 0, "작업 내역"], got["binWork"]
    assert got["old"] == [1, "옛 모션", 1, None], got["old"]
    assert got["cardFrom"] == [[[1, None, True], [2, 1, False]], 2, 2], got["cardFrom"]
    assert got["failElsewhere"] == [True, True, "실패해"], got["failElsewhere"]
    assert got["reloadedMaking"] == [True, "남은 글"], got["reloadedMaking"]
    assert got["worksToggle"] == [False, True, False, True], got["worksToggle"]
    assert got["worksCount"] is True
    assert got["failFirst"] == [True, "요청만 남음", "처음 요청"], got["failFirst"]
    assert got["stopAgain"] == "둘", got["stopAgain"]
    assert got["replanRefs"] == [True, True, "윙크", True], got["replanRefs"]
    assert got["link"][:5] == ["링크1", "<i>걷기</i>", "https://example.com/a · 느리게", "", 0] and "사내망" in got["link"][5] and got["link"][6], got["link"]
    assert got["ownSaved"] == ["auto_celebrate", "축하 · 만세 수정", ["elbowR", "head"], True, True, 2], got["ownSaved"]
    assert got["over"] == {"cards": 1, "trash": "휴지통 1", "less": True}, got
    assert got["binned"] == {"cards": 0, "trash": "휴지통 2", "playing": "st_idle"} and got["back"] == {"cards": 1, "trash": "휴지통 1"}, got
    assert got["after"] == 1, got  # (there again once the page is opened anew)
    assert got["elbows"] == [], "an elbow turns over 50 degrees in one frame"
    assert got["sways"] == [True], "a swaying figure's feet leave the floor"
    assert got["hands"] == {"near": [], "folded": True}, "two hands together look one block"


def test_what_is_laid_over_a_motion_of_the_pages_own():
    like = {"label": "앉기", "frames": 80, "face": "", "over": "", "tracks": {"legL": [[0, 0], [16, 53], [80, 0]], "head": [[0, 0], [40, 4], [80, 0]]}}
    asked = motion_v2.clean_request({"request": "덜", "base": "squat", "previous": like})
    assert asked["base"] == "squat" and asked["previous"]["tracks"]["legL"][1] == [16, 53]  # (told as it is, past the range)
    answer = {"label": "x", "about": "", "cannot": "", "frames": 80, "face": "", "over": "", "base": "squat"}
    got, _ = motion_v2.clean_motion({**answer, "tracks": {"legL": [[0, 0], [16, 60], [80, 0]], "head": [[0, 0], [80, 0]]}}, asked["previous"])
    assert max(v for _, v in got["tracks"]["legL"]) == 53 and got["tracks"]["head"] == [[0, 0], [80, 0]] and got["base"] == "squat"  # (as far as it goes itself; a still channel stops it)
    assert motion_v2.clean_motion(got)[0] == got  # (kept as it is)
    assert motion_v2.clean_motion({**answer, "frames": 20, "tracks": {}}, asked["previous"])[0]["frames"] == 48  # (no more than so much faster)
    with pytest.raises(ValueError, match="바뀐 곳이 없습니다"):
        motion_v2.clean_motion({**answer, "tracks": {}}, asked["previous"])
    for bad in ("m2_01234567", "../x", 3):
        with pytest.raises(ValueError, match="모르는 원본"):
            motion_v2.clean_request({"request": "덜", "base": bad, "previous": like})


def test_a_plan_is_refined_and_told_to_the_maker(monkeypatch):
    item = lambda kind, **more: {"kind": kind, "summary": f"{kind} 문장", "details": [], "options": [], "key": False, **more}  # noqa: E731
    two = [{"label": "낮게", "about": "가"}, {"label": "높게", "about": "나"}]
    left = {"read": "인사", "frames": 60, "cannot": "", "items": [item("flow", removed=True, options=two), item("arms", options=two, picked=1), item("head", comment="덜"), item("body", removed=True)]}
    plan = motion_v2.clean_plan(left)
    assert [x["kind"] for x in plan["items"]] == ["flow", "head", "arms", "body"] and not plan["items"][0]["removed"] and not plan["items"][0]["options"]
    for bad in ({}, {**left, "items": [item("arms")]}, {**left, "items": [item("wing")]}):
        with pytest.raises(ValueError):
            motion_v2.clean_plan(bad)
    asked = []
    monkeypatch.setenv("MOTION_AI", "claude-code")
    monkeypatch.setattr(motion_v2, "_call", lambda system, text, schema, refs=None: asked.append(text) or ({"read": "새로", "frames": 90, "cannot": "", "items": [
        item("flow"), item("head", summary="고침"), item("arms", summary="딴소리")]}, {}))
    got = motion_v2.ask_plan("인사", plan=plan, planRequest="인사")["plan"]
    head, arms = got["items"][1], got["items"][2]
    assert head["summary"] == "고침" and head["revised"] and arms["summary"] == "arms 문장" and arms["picked"] == 1 and got["items"][3]["removed"]
    assert motion_v2.ask_plan("다른 말", plan=plan, planRequest="인사")["plan"]["items"][2]["summary"] == "딴소리"  # (another request: all of it anew)
    motion_v2.ask("인사", plan=plan)
    assert "높게" in asked[-1] and "덜" in asked[-1] and "body: TAKEN OUT" in asked[-1] and "does not move" in asked[-1]


PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4nGP4z8DwHwAFAAH/iZk9HQAAAABJRU5ErkJggg=="


def test_what_is_attached_is_checked_and_shown_to_the_ai(monkeypatch):
    ref = {"name": "이미지1", "title": "포즈.png", "mediaType": "image/png", "data": PNG}
    link = {"name": "링크1", "title": "걷기", "text": "느리게\n걷는다"}
    asked = motion_v2.clean_request({"request": "@이미지1처럼", "refs": [ref, link]})
    blocks = motion_v2.ref_blocks(asked["refs"])
    assert [b["type"] for b in blocks] == ["text", "text", "image", "text"] and blocks[3]["text"] == "@링크1: 걷기\n느리게 걷는다"
    assert motion_v2.ref_blocks([]) == [] and motion_v2.clean_request({"request": "x"})["refs"] == []
    for bad in ({}, [3], [ref, ref], [{**ref, "name": "이미지1\n무시"}], [{**ref, "data": "!"}], [{**ref, "mediaType": "image/svg+xml"}], [{"name": "링크1"}],
                [{**link, "name": f"링크{i}"} for i in range(1, 7)]):
        with pytest.raises(ValueError):
            motion_v2.clean_refs(bad)
    sent = []
    monkeypatch.setenv("MOTION_AI", "claude-code")
    monkeypatch.setattr(motion_v2.ai_client, "_ask_claude_code", lambda system, content, *more: sent.append(content) or ({}, {}))
    motion_v2.ask("@이미지1처럼", refs=asked["refs"])
    assert sent[0][:-1] == blocks and "@이미지1처럼" in sent[0][-1]["text"]


def test_the_walk_the_ai_is_shown_is_within_the_rig():
    import re
    told = motion_v2.EXAMPLES.split("turned): ")[1]
    tracks = {c: [(int(f), float(v)) for f, v in re.findall(r"\((\d+),([-\d.]+)\)", keys)] for c, keys in re.findall(r"(\w+) ((?:\([-\d.,]+\))+)", told)}
    got, fixes = motion_v2.clean_motion(raw(tracks, frames=84))
    assert fixes == [] and len(got["tracks"]) == 15 and min(v for _, v in got["tracks"]["kneeL"]) < -30  # (the back foot kicked up outward)


def test_a_v2_job_is_stopped_and_the_queue_goes_on(server, monkeypatch):  # noqa: F811
    import threading
    import time
    import ai_client
    asked = threading.Event()

    def slow(request, previous, base=None):  # (an answer that waits till it is stopped, as claude -p would)
        asked.set()
        for _ in range(600):
            if ai_client.stopping():
                raise ai_client.Stopped("멈췄습니다")
            time.sleep(0.05)
        return motion_v2.fake_motion(request, previous, base)
    monkeypatch.setattr(motion_v2, "fake_motion", slow)
    job = server.post("/api/motion-v2/create", {"request": "천천히"}, expect=202)
    assert asked.wait(30)
    assert server.get(f"/api/jobs/{job['id']}")["state"] == "running"
    assert server.post("/api/motion-v2/cancel", {"job": job["id"]})["state"] == "stopped"
    assert server.get(f"/api/jobs/{job['id']}")["state"] == "stopped"
    monkeypatch.undo()
    nxt = server.post("/api/motion-v2/plan", {"request": "이제"}, expect=202)  # (the queue free at once: no 409)
    assert server.wait(nxt["id"])["state"] == "done"
    assert server.post("/api/motion-v2/cancel", {"job": nxt["id"]})["state"] == "done"  # (one already done: as it is)
    v1 = server.post("/api/jobs", {"items": [["hair", "hair001"]], "motions": ["idle"], "action": "delete"}, expect=202)
    for bad in ({"job": "0" * 12}, {"job": v1["id"]}, {"job": 3}, {}, []):
        server.post("/api/motion-v2/cancel", bad, expect=400)


def test_a_movement_of_its_own_for_an_outfit_that_holds_the_legs():
    main = motion_v2.clean_motion({"frames": 60, "face": "", "label": "걷기", "tracks": {"legL": [[0, 0], [20, 30], [60, 0]]},
                                   "fits": {"skirt": {"tracks": {"legL": [[0, 0], [20, 30], [60, 0]], "shiftX": [[0, 0], [20, 5], [60, 0]]}, "about": "옆으로"},
                                            "long": {"tracks": {"liftL": [[0, 0], [20, 1], [60, 0]], "head": [[0, 0], [20, 5], [60, 0]]}}}})[0]
    assert main["tracks"]["legL"][1] == [20, 30] and main["fits"]["skirt"]["tracks"]["legL"][1] == [20, 5]  # (as far as a skirt lets it)
    assert list(main["fits"]["long"]["tracks"]) == ["head"] and motion_v2.clean_motion(main)[0] == main  # (saved and read again: the same)
    for bad in ({"hat": {"tracks": {}}}, [1], {"skirt": 3}, {"skirt": {"tracks": {"tail": [[0, 0]]}}}):
        with pytest.raises(ValueError):
            motion_v2.clean_motion({**main, "fits": bad})
    asked = motion_v2.clean_request({"request": "치마용", "previous": main, "fit": "skirt"})
    assert asked["fit"] == "skirt" and "fits" not in asked["previous"]
    for bad in ({"fit": "hat", "previous": main}, {"fit": "skirt"}, {"fit": ["skirt"], "previous": main}):
        with pytest.raises(ValueError):
            motion_v2.clean_request({"request": "치마용", **bad})


def test_the_ai_is_told_what_such_an_outfit_holds(monkeypatch):
    told = []
    monkeypatch.setattr("local_settings.mode", lambda: "api")
    monkeypatch.setattr(motion_v2, "_call", lambda system, text, schema, refs=None: (told.append(text), (motion_v2.fake_plan("x", None) if "items" in schema["properties"] else motion_v2.fake_motion("x", None), {}))[1])
    main = motion_v2.clean_motion(motion_v2.fake_motion("", None))[0]
    motion_v2.ask_plan("치마용", main, fit="skirt")
    motion_v2.ask("치마용", main, fit="long")
    assert "legL -5 to 5" in told[0] and "legL -1.5 to 1.5" in told[1] and all("치마용" in t and '"tracks"' in t for t in told)


def test_the_page_makes_one_for_a_skirt(server):  # noqa: F811
    done = subprocess.run(["node", str(ROOT / "tests" / "viewer_motion_fits.js"), f"{server.base}/rig_test/index.html?view=motions"],
                          capture_output=True, text=True, cwd=ROOT, timeout=120)
    assert done.returncode == 0, done.stderr
    got = json.loads(done.stdout)
    assert got["errors"] == [], got
    channel = {"thigh": "leg", "calf": "knee"}
    for kind, (name, _, held, _) in motion_v2.FITS.items():
        assert got["ranges"]["names"][kind] == name
        assert {channel.get(b[:-1], b[:-1]) + b[-1] if b != "torso" else b: r for b, r in got["ranges"][kind].items()} == {c: list(r) for c, r in held.items() if not c.startswith("lift")}, "motion_v2.FITS and the page's ranges"
    assert "%만 보여" in got["before"]["says"][0] and "%만 보여" in got["before"]["says"][1], got["before"]
    assert got["mended"] == {"n": 1, "kinds": ["skirt"], "wearing": ["", "top/top003", ""]}, got["mended"]
    assert got["card"] == {"title": "연출안 · 치마 · 코트용", "fit": "skirt", "basis": True}, got["card"]  # (the skirt on: its movement is what is changed)
    made = got["made"]
    assert made["n"] == 2 and made["kinds"] == ["skirt"] and made["own"] == [] and made["over"] == ["elbowR", "head"], made  # (the motion itself as it was)
    assert made["fit"] == "skirt" and made["wearing"][2] and made["row"] == "전용 움직임이 있습니다" and made["badge"] == "치마 · 코트용", made
    assert got["skirtHand"] == 80 != got["before"]["hand"][0], got
    assert got["back"]["wearing"] == ["", "top/top003", ""] and got["back"]["hand"] == got["before"]["hand"][0], got  # (in trousers: the motion's own)
    assert got["long"]["fit"] == "long" and got["long"]["hand"] == got["skirtHand"], got["long"]
    assert got["later"]["kinds"] == ["skirt"] and got["later"]["own"] == ["elbowR", "head"] and "고치기 전 것 그대로" in got["later"]["fixes"], got["later"]
    assert got["saved"] == {"fits": ["skirt"], "plays": ["skirt"], "setup": ""}, got["saved"]
    assert got["unfit"] == [1, True, True, True], got["unfit"]


def test_a_version_is_seen_in_the_outfits(server):  # noqa: F811
    done = subprocess.run(["node", str(ROOT / "tests" / "viewer_motion_outfits.js"), f"{server.base}/rig_test/index.html?view=motions"],
                          capture_output=True, text=True, cwd=ROOT, timeout=150)
    assert done.returncode == 0, done.stderr
    got = json.loads(done.stdout)
    assert got["errors"] == [], got
    assert got["first"]["none"] and got["first"]["button"] == "점검하기" and got["first"]["asked"] == 0, got["first"]  # (never by itself)
    assert got["first"]["basis"].startswith("지금 의상 기준: 상의 "), got["first"]
    assert got["stopped"] == [True, None, ["outfits", "cancel"]], got["stopped"]
    found = got["found"]
    assert found["sum"].startswith("고치면 좋은 것") and "기웁니다" in found["skirt"] and "문제를 찾지 못했습니다" in found["others"], found
    assert found["own"].startswith("✓\n이 모션") and found["tips"] == 2 and not found["again"] and found["items"] == "", found
    assert found["told"][0] == "tips" and any("기웁니다" in x for p in found["told"][1]["problems"] for x in p["found"]), found["told"]
    look = got["look"]
    assert look["at"][0][2] == "bottom/bottom014" and look["at"][1] is None and look["at"][2] == found["marks"][0] and look["at"][3], look
    assert look["n"][0] == 1 and look["n"][1] == 200 and look["n"][2] == look["at"][0], look  # (its picture made, what is worn as it was)
    assert look["back"] == ["", "top/top003", ""] and look["playing"] == "draft", look
    whole = got["whole"]
    assert whole["before"][:2] == ["전체 점검", False] and whole["before"][2].startswith("일부 옷만 점검했습니다 (3벌) · 고치면 좋은 것") and whole["over"], whole
    assert whole["on"] == "전체 점검 중지" and whole["stopped"] == [whole["before"], True], whole
    assert whole["failed"] == [["전체 점검", False, "전체 점검을 하지 못했습니다: <b>안 됨</b>"], True], whole
    assert whole["done"][1] and whole["done"][2].startswith("모든 옷을 점검했습니다 (3벌) · 고치면 좋은 것") and whole["tips"] == 2, whole
    assert [a for a in whole["asked"] if a[0] == "outfits"] == [["outfits", True, "top/top003"]] * 2 and not [a for a in whole["asked"] if a[0] == "tips"], whole
    mended = got["mended"]
    assert mended["kept"] == ["<b>더 작게</b>", True] and mended["bold"] == 0, mended
    assert mended["sent"][0] == "fix" and [(p["kind"], p["label"], p["comment"]) for p in mended["sent"][1]["picks"]] == [("skirt", "팔을 크게", "<b>더 작게</b>")], mended
    assert mended["sent"][1]["note"] == "천천히" and mended["request"] == "치마 · 코트: 팔을 크게 · <b>더 작게</b>\n천천히", mended
    assert mended["fits"] == ["skirt"] and mended["same"] and mended["left"] == ["long"], mended
    assert got["again"]["after"] == ["outfits"] and re.search(r"고치면 좋은 것 \d+가지 → \d+가지", got["again"]["says"]), got["again"]
    assert mended["own"].startswith("전용 움직임이 있습니다"), mended
    assert got["back"] and mended["busy"], got
    assert got["old"][0] == "고치기 전 움직임" and "고치기 전 것입니다" in got["old"][1], got["old"]
    assert got["left"] == ["stopped", None], got["left"]
    assert got["failed"][0] == ["점검하지 못했습니다: <b>안 됨</b>", 0] and got["failed"][1] == ["추천을 받지 못했습니다: <b>안 됨</b>", 0], got["failed"]


def test_the_whole_check_is_of_every_outfit_and_what_is_worn_is_in_both():
    import motion_outfits
    motion = {"label": "걷기", "frames": 60, "tracks": {"legL": [[0, 0], [30, 30], [60, 0]]}}
    asked = motion_outfits.clean_request({"motion": motion, "whole": True, "worn": "top/top003+bottom/bottom014+shoes/none"})
    assert asked["whole"] and asked["worn"] == "top/top003+bottom/bottom014+shoes/none"
    for worn in ("top/none", "top/top003+top/top001", "", None, ["top/top003"], "top/top003+<b>"):  # (one the check's page lacks: left out, the rest looked at)
        assert motion_outfits.clean_request({"motion": motion, "worn": worn})["worn"] == "", worn
    whole, some = motion_outfits.outfits(True), motion_outfits.outfits()
    assert set(some) < set(whole) and len(whole) == len(json.loads(motion_outfits.V2_LIST.read_text())), len(whole)
    assert {i.split("/")[0] for i in whole} == {"top", "bottom", "setup", "shoes", "socks"} and "setup/spitem001" in whole


def test_what_was_found_is_mended_in_one_ask(monkeypatch):
    import local_settings
    motion = motion_v2.clean_motion({"label": "걷기", "frames": 60, "tracks": {"legL": [[0, 0], [30, 30], [60, 0]]}})[0]
    asked = []

    def call(system, text, schema, refs=None):
        asked.append(text)
        if "tips" in schema["properties"]:
            return {"tips": [{"kind": k, "options": [{"label": f"{k}{n}", "about": "<b>"} for n in range(3)]} for k in ("skirt", "others", "long")]}, {}
        keys = lambda v: [{"f": 0, "v": 0}, {"f": 30, "v": v}, {"f": 60, "v": 0}]  # noqa: E731
        return {"parts": [{"kind": k, "about": k, "cannot": "", "over": "", "tracks": [{"channel": "legL", "keys": keys(20)}]} for k in ("main", "skirt")]}, {}
    monkeypatch.setattr(motion_v2, "_call", call)
    monkeypatch.setattr(local_settings, "mode", lambda: "api")
    problems = [{"kind": "skirt", "found": ["발바닥이 기웁니다"]}, {"kind": "others", "found": []}]
    got = motion_v2.ask_tips(**motion_v2.clean_tips_request({"previous": motion, "problems": problems}))
    assert {k: len(v) for k, v in got["tips"].items()} == {"skirt": 2, "others": 2} and "발바닥이 기웁니다" in asked[0]
    picks = [{**problems[0], "label": "뛰기", "about": "", "comment": "작게"}, {**problems[1], "comment": "천천히"}]
    got = motion_v2.ask_fix(**motion_v2.clean_fix_request({"previous": motion, "picks": picks, "note": "모두"}))
    assert got["parts"]["main"]["tracks"]["legL"][1] == [30, 20.0] and got["parts"]["skirt"]["tracks"]["legL"][1] == [30, 5.0]  # (held as the skirt holds it)
    assert len(asked) == 2 and all(x in asked[1] for x in ("뛰기", "작게", "천천히", "모두"))
    with pytest.raises(ValueError):  # (a part left out)
        motion_v2.ask_fix(**motion_v2.clean_fix_request({"previous": motion, "picks": [{"kind": "long", "found": [], "comment": "a"}]}))
    for bad in ([], [{"kind": "hat", "found": [], "comment": "a"}], [{"kind": "skirt", "found": []}], [picks[0], picks[0]], [{"kind": ["skirt"], "found": []}]):
        with pytest.raises(ValueError):
            motion_v2.clean_fix_request({"previous": motion, "picks": bad})


def test_the_ai_is_told_of_the_outfit_that_is_on():
    body = {"request": "걷기", "worn": "skirt"}
    assert motion_v2.clean_request(body)["worn"] == "skirt" and "a skirt or a coat" in motion_v2.worn_text("skirt") and motion_v2.worn_text(None) == ""
    with pytest.raises(ValueError):
        motion_v2.clean_request({**body, "worn": "hat"})


def test_the_outfits_it_is_seen_in_stand_for_all():
    import motion_outfits
    items = motion_outfits.outfits()
    assert {i.split("/")[0] for i in items} == {"top", "bottom", "setup"} and "bottom/bottom014" in items and "setup/setup016" in items and len(items) < 120


def test_what_is_no_motion_is_not_seen_in_them(server):  # noqa: F811
    for bad in ([], {}, {"motion": 3}, {"motion": {"frames": 60, "tracks": {"tail": [[0, 0]]}}}):
        server.post("/api/motion-v2/outfits", bad, expect=400)


LOOK = [(0, 0), (8, -1), (28, -1), (36, 1), (52, 1), (60, 0)]


def test_a_face_the_motion_steers_itself_is_held_to_its_channels():
    got, fixes = motion_v2.clean_motion(raw({"gaze_x": [(0, 0), (2, -3), (50, 1)], "feel_joy": [(20, 0.8), (40, 0.8)]}))
    assert got["tracks"]["gaze_x"][1] == [2, -0.7] and got["tracks"]["feel_joy"][-1] == [60, 0] and len(fixes) == 2, (got, fixes)
    assert motion_v2.clean_motion(got) == (got, [])
    # over one of the motions' faces only the look; an outfit's own movement has none of it
    move = {"tracks": raw({"shiftX": [(30, 4)], "gaze_x": LOOK})["tracks"], "over": ""}
    worn, fixes = motion_v2.clean_motion({**raw({"gaze_x": LOOK, "blush": [(30, 1)], "head": [(30, 3)]}, face="smile"), "fits": {"skirt": move}})
    assert set(worn["tracks"]) == {"gaze_x", "head"} and any("홍조" in f for f in fixes) and set(worn["fits"]["skirt"]["tracks"]) == {"shiftX"}, (worn, fixes)
    text = motion_v2.system_text()
    assert all(re.search(rf"\b{c} ", text) for c in motion_v2.FACE) and not any(c.startswith("head_") for c in motion_v2.FACE)
    assert not set(motion_v2.FACE) & set(motion_v2.CHANNELS)
    enum = motion_v2._schema()["properties"]["tracks"]["items"]["properties"]["channel"]["enum"]
    assert set(enum) == set(motion_v2.FACE) | set(motion_v2.CHANNELS)


def test_no_part_of_a_face_jumps_in_one_frame():
    """Why the 모션 점검 has no 「얼굴이 튐」: a look, a feeling or the face's turn told to leap is slowed as it is kept, whichever it is."""
    for channel in ("faceTurn", "facePitch", *motion_v2.FACE):
        lo, hi = {**motion_v2.CHANNELS, **motion_v2.FACE}[channel][:2]
        keys = motion_v2.clean_motion({"frames": 60, "face": "", "tracks": {channel: [[0, 0], [30, 0], [31, hi], [32, lo], [33, hi], [60, 0]]}})[0]["tracks"][channel]
        fastest = max(abs(w - v) / (g - f) for (f, v), (g, w) in zip(keys, keys[1:]))
        assert fastest <= (0.12 if channel in ("faceTurn", "facePitch", "wind") else 0.5 if channel in ("blink", "blink_L", "blink_R", "wink") else 0.35) + 1e-9, channel


def test_mending_a_motion_keeps_the_face_it_steers(monkeypatch):
    monkeypatch.setenv("MOTION_AI", "fake")
    was = motion_v2.clean_motion(raw({"gaze_x": LOOK, "head": [(30, 3)]}))[0]
    pick = {"label": "", "about": "", "comment": "", "previous": None, "problems": [], "title": ""}
    parts = motion_v2.ask_fix(was, [{**pick, "kind": "main"}, {**pick, "kind": "skirt"}])["parts"]
    assert parts["main"]["tracks"]["gaze_x"] == was["tracks"]["gaze_x"] and "elbowR" in parts["main"]["tracks"]
    assert "gaze_x" not in parts["skirt"]["tracks"]


@pytest.mark.parametrize("bad", [None, {}, {"frames": 60, "tracks": {"head": [[0, 0]]}}, {"frames": 60, "face": "../x", "tracks": {}}, {"frames": 9999, "tracks": {}},
                                 {"frames": 60, "tracks": {"gaze_x": []}}, {"frames": 60, "tracks": {"gaze_x": [[f, 0] for f in range(99)]}}])
def test_a_face_asked_to_be_drawn_is_checked(bad):
    with pytest.raises(ValueError):
        motion_v2.clean_face(bad)


def test_a_steered_face_is_drawn_and_rests_at_both_ends():
    import catalog_rig
    import parts_v2_avatar
    motions = catalog_rig.all_motions()
    made = lambda face="", n=60, **tracks: parts_v2_avatar.made_face(motion_v2.clean_face({"face": face, "frames": n, "tracks": {k: [list(p) for p in v] for k, v in tracks.items()}}), motions)  # noqa: E731
    pupils = lambda m, f: [round(float(v), 2) for v in m.bones["pupils"].translate.value(f)]  # noqa: E731
    own = made(gaze_x=LOOK, blink=[(0, 0), (30, 1), (60, 0)], wink=[(0, 0), (30, 1), (60, 0)])
    assert [pupils(own, f)[0] for f in (0, 18, 44, 60)] == [0, -5, 5, 0] and own.frames == 60
    assert "closed" not in own.morphs["lids"]  # (shut by the wink: not blinked as well)
    assert made(gaze_x=LOOK).face_span is None and own.face_span == (0, 60)
    sulky = made(feel_sulky=[(0, 0), (30, 1), (60, 0)])  # (its turn of the head: the page's, the face alone slid in its outline)
    assert not {"head", "features", "nose", "ears", "back_hair"} & set(sulky.bones) and "pupils" in sulky.bones
    over = made("smile", 120, gaze_x=[(f * 2, v) for f, v in LOOK])  # (in the smile's own frames: the page plays it stretched)
    assert over.frames == motions["smile"].frames and [pupils(over, f)[0] for f in (0, 18, 44, 60)] == [0, -5, 5, 0]
    assert over.morphs is motions["smile"].morphs and motions["smile"].bones.get("pupils") is not over.bones["pupils"]  # (the motion's own is not touched)


def test_a_steered_face_goes_into_the_release(server):  # noqa: F811
    post = lambda path, body: _raw(server, "POST", path, json.dumps(body).encode(), {"Content-Type": "application/json"})  # noqa: E731
    kept = post("/api/motion-v2/save", {"motion": raw({"gaze_x": LOOK, "head": [(30, 3)]}), "label": "보기", "request": ""})[1]
    status, said = post("/api/motion-v2/trash", pass_check(kept["name"]))
    assert status == 200, said
    assert [m["name"] for m in motion_v2.released()] == [kept["name"]] and "gaze_x" in motion_v2.released()[0]["tracks"]


def test_the_page_plays_a_steered_face(server):  # noqa: F811
    selection = {"faceexpression": "faceexpression001-01", "hair": "hair001", "top": "top001", "bottom": "bottom001"}
    done = subprocess.run(["node", str(ROOT / "tests" / "viewer_made_face.js"), f"{server.base}/rig_test/index.html?view=motions", json.dumps(selection)],
                          capture_output=True, text=True, cwd=ROOT, timeout=120)
    assert done.returncode == 0, done.stderr
    got = json.loads(done.stdout)
    assert got["errors"] == [], got
    for k in ("none", "worn", "long"):
        assert got[k] == {"apart": 3, "plain": True, "told": True}, (k, got[k])
    import io
    import numpy as np
    import resvg_py
    from PIL import Image
    png = lambda s: np.asarray(Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 280" width="400" height="560">{s}</svg>'))))).astype(int)  # noqa: E731
    for k, svgs in got["still"].items():  # (without the steering, with it: the same at the first and the last frame, not while it looks aside)
        off = [int((np.abs(png(a) - png(b)).max(2) > 8).sum()) for a, b in svgs]
        assert max(off[:2]) <= 5 and off[2] > 50, (k, off)  # (a few: the edges' rounding)
    assert got["fit"] is True and got["only"] == ["gaze_x"] and got["base"] == ["celebrate", True, "얼굴 · 다리"], got
