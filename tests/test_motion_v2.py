"""파츠 v2 motions made by words (pipeline/motion_v2.py): the answer held to the rig, kept apart from v1's, and the page's
way through it (the fake connection: no AI)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "pipeline")]
import motion_v2  # noqa: E402
import user_motions  # noqa: E402
from test_motion_create_server import _raw, server  # noqa: E402,F401  (the studio in this process, MOTION_AI=fake)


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
    assert not user_motions.load_all()  # (v1's list has none of it)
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


def test_the_page_makes_plays_and_saves_one(server):  # noqa: F811
    done = subprocess.run(["node", str(ROOT / "tests" / "viewer_motion_v2.js"), f"{server.base}/rig_test/index.html?view=motions"],
                          capture_output=True, text=True, cwd=ROOT, timeout=120)
    assert done.returncode == 0, done.stderr
    got = json.loads(done.stdout)
    assert got["errors"] == [], got
    assert got["draft"] == {"playing": "draft", "group": False, "face": "smile", "kept": True, "again": True,
                            "history": [["시안 1 · 손 흔들어 줘", "false"], ["시안 2 · 덜", "true"]]}, got
    assert got["screen"] == [[False, True], [True, False], "새 모션 만들기", True], got
    assert got["first"] == [140, False, "만들던 시안 이어서 하기 (새 모션)"], got
    assert got["reloaded"]["about"] and got["reloaded"]["playing"] == "draft", got  # (not lost with the page: it was paid for)
    assert got["saved"]["first"] == "<b>인사</b>" and got["saved"]["group"] == "내가 만든 모션" and not got["saved"]["kept"], got
    assert got["saved"]["bold"] == 0 and got["saved"]["playing"].startswith("m2_"), got  # (the name shown as text)
    assert got["feet"] == [246, 258] and got["rest"] is True, got
    assert got["worn"] == [[k, True, True, 0, True] for k in ("squat", "jump_squat", "lunge", "disco", "dance_combo", "hi_step", "knee_dance")], got
    assert got["face"] == [30, 60], got  # (a 60-frame face over 120 frames: as long as the motion)
    assert got["code"] == [False, True] and got["bar"] == ["btnMadeEdit", True], got
    assert got["edit"] == {"title": "「<b>인사</b>」 편집", "save": "이 모션에 저장", "name": "<b>인사</b>", "history": "원본"}, got
    assert got["same"] == {"n": 61, "bad": [], "told": True}, got["same"]
    assert got["laid"] == [9, True, True, True, True], got["laid"]
    assert got["ownBefore"] == {"title": "「축하 · 만세」 편집", "save": ["새 모션으로 저장", True, True], "picked": "auto_celebrate"}, got["ownBefore"]
    assert got["ownOrigin"] == ["auto_celebrate", True], got["ownOrigin"]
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
