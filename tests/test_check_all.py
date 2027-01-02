"""tools/check_all.py and the studio's 점검 tab: runs kept, issues new or not against the last run, dismissible."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import check_all  # noqa: E402

CHROME = Path(__file__).resolve().parent.parent / "tools" / "chrome" / "current" / "chrome-headless-shell"
SEL = {"faceexpression": "faceexpression001-01", "hair": "hair001", "top": "top003", "bottom": "bottom001"}


@pytest.fixture
def runs(tmp_path, monkeypatch):
    monkeypatch.setattr(check_all, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(check_all, "KEPT", tmp_path / "kept")
    monkeypatch.setattr(check_all, "KEYS", tmp_path / "keys.json")
    monkeypatch.setattr(check_all, "BASE", tmp_path / "base")
    monkeypatch.setattr(check_all, "IGNORES", tmp_path / "ignores.json")
    monkeypatch.setattr(check_all, "FIXED", tmp_path / "fixed.json")
    monkeypatch.setattr(check_all, "CHECKLIST", tmp_path / "checklist.md")  # (never the repo's docs)
    return tmp_path


def make_run(run_id, issues, groups=("move",)):
    run = check_all.Run(list(groups), quick=False)
    run.id, run.dir = run_id, check_all.RUNS / run_id
    run.summary["id"] = run_id
    (run.dir / "images").mkdir(parents=True, exist_ok=True)
    for g in groups:
        run.summary["groups"][g] = {"checked": 1, "seconds": 0}
    for issue in issues:
        run.add(dict(issue))
    return run.finish()


def issue(frame, kind="pop", motion="wave", sel=SEL):
    return {"group": "move", "target": "인상1 · 반팔", "kind": kind, "mode": "motion", "selection": sel,
            "motion": motion, "frame": frame, "message": "..."}


def test_an_issue_is_new_only_the_first_run_it_shows_and_dismissed_ones_stay_hidden(runs):
    first = make_run("20260101-000000", [issue(20)])
    assert [i["new"] for i in first["issues"]] == [False]  # no run before it: nothing to compare with
    second = make_run("20260102-000000", [issue(21), issue(40, "jump")])  # (21: the same one, moved a frame)
    assert [(i["frame"], i["new"]) for i in second["issues"]] == [(21, False), (40, True)]
    assert second["groups"]["move"]["issues"] == 2 and second["groups"]["move"]["new"] == 1
    check_all.save_ignores({second["issues"][1]["id"]: {"note": "", "at": 0}})
    third = make_run("20260103-000000", [issue(21), issue(40, "jump")])
    assert [i["ignored"] for i in third["issues"]] == [False, True] and third["groups"]["move"]["issues"] == 1


def test_a_case_hidden_or_fixed_before_is_marked_when_it_comes_back_and_listed_in_the_checklist(runs):
    """Hidden in a run: hidden there only; the same case (any frame) in a later run is open again, marked hidden
    before with why. A case once fixed (check_fixed.json) coming back is marked too. Both in the checklist."""
    first = make_run("20260101-000000", [issue(20), issue(40, "jump")])
    pop = first["issues"][0]
    check_all.save_ignores({pop["id"]: {"note": "그림이 원래 그렇다", "at": 1, "run": "20260101-000000",
                                        "case": check_all.case_of(pop), "message": "..."}})
    check_all.FIXED.write_text(json.dumps({"fixed": [{"date": "2026-01-01", "cases": [check_all.case_of(issue(0, "jump"))],
                                                      "what": "급변", "cause": "원인", "fix": "고친 곳", "guard": "규칙"}]}))
    assert check_all.mark([dict(pop)], "20260101-000000")[0]["ignored"]  # (in the run it was hidden in)
    second = make_run("20260102-000000", [issue(33), issue(47, "jump")])  # (frames moved)
    hidden, jump = second["issues"]
    assert not hidden["ignored"] and hidden["hiddenBefore"] == {"at": 1, "note": "그림이 원래 그렇다"}
    assert jump["fixedBefore"]["fix"] == "고친 곳" and second["groups"]["move"]["issues"] == 2  # both open
    text = check_all.CHECKLIST.read_text()
    assert "그림이 원래 그렇다" in text and "고친 곳" in text and "인상1 · 반팔" in text


def test_the_same_problem_on_other_targets_is_listed_once(runs):
    """A motion's problem shows on every outfit worn: one issue, the other targets under it. Hidden once, the case of
    each target is hidden; new only when none of its targets had it."""
    def move(item, kind="hand", at=(80, 120)):
        return {"group": "move", "target": f"top/{item}", "kind": kind, "mode": "move", "motion": "wave", "frame": 1, "at": at, "message": item}
    # (모양이 튐 is the outfit's own: one problem only at one place)
    found = [move("top002"), move("top001"), move("top001", "foot"), move("top003", "shape"), move("top004", "shape", (20, 20))]
    first = make_run("20260101-000000", found)
    assert [(i["target"], [a["target"] for a in i.get("also", [])]) for i in first["issues"]] == [
        ("top/top001", ["top/top002"]), ("top/top001", []), ("top/top003", []), ("top/top004", [])]
    assert first["groups"]["move"]["issues"] == 4
    assert check_all.fold(first["issues"]) == first["issues"]  # (folded already: as it is)
    # the first target fixed: the others still have it, so it is not new; one more target is not a new problem either
    second = make_run("20260102-000000", [move("top002"), move("top005")])
    assert [(i["target"], i["new"]) for i in second["issues"]] == [("top/top002", False)]
    # hidden with the cases of all its targets: back on another of them, it is marked hidden before
    one = first["issues"][0]
    check_all.save_ignores({one["id"]: {"note": "주머니", "at": 1, "run": "20260101-000000", "case": check_all.case_of(one),
                                        "cases": [check_all.case_of(m) for m in check_all.members(one)]}})
    third = make_run("20260103-000000", [move("top002")])
    assert third["issues"][0]["hiddenBefore"] == {"at": 1, "note": "주머니"}


def test_how_big_a_finding_is_is_read_from_what_every_kind_says():
    """(the words of outline_message and the measures read from them, together: a kind said otherwise has no size)"""
    f = {"deg": 9, "off": 0.5, "corners": 10, "length": 2, "area": 0.5, "gap": 1, "share": [0.2, 0.1], "colour": "#fff"}
    def level(kind, **of):  # noqa: E306
        said = check_all.outline_message({**f, "deg": [3, 4] if kind == "각진 곡선" else 9, **of, "kind": kind})
        (one,) = check_all.mark([{"id": "a|b|c", "group": "outline", "target": "top/top001", "pose": "대기", "kind": check_all.OUTLINE_KINDS[kind], "message": said}], "r", {}, [])
        return one["size"], one["level"]
    assert {k: level(k)[0] for k, v in check_all.OUTLINE_KINDS.items() if v in check_all.MEASURE} == {
        "꺾임": 1.667, "안쪽 꺾임": 1.667, "틈": 5, "조각": 5, "턱": 2.5, "각진 곡선": 2, "피부 비침": 0.4, "없던 띠": 0.4, "맨다리 틈": 1.333}
    assert level("꺾임", off=0.29)[1] == "small" and level("꺾임", off=0.3)[1] == "look" and level("틈", area=0.09)[1] == "small"
    assert level("피부 비침")[1] == "look"  # (thin, but never put away)


def test_a_kept_run_of_parts_v1_is_still_read(runs):
    old = [{"group": "arm", "target": f"setup/{i}", "kind": "arm", "motion": "think", "frame": 1, "message": "px"} for i in ("setup021", "setup022")]
    assert check_all.mark(check_all.fold(old_ids(old)), "20260101-000000") and check_all.fold(old_ids(old)) == old_ids(old)


def old_ids(issues):
    return [{**i, "id": check_all.fingerprint(i)} for i in issues]


def test_a_run_still_going_shows_its_groups_but_is_no_last_run(runs):
    """A run is saved after each group (the tab shows them as they finish); one not finished (still going, or
    stopped) is not what the next run compares with."""
    make_run("20260101-000000", [issue(20)])
    going = check_all.Run(["move", "outline"], quick=False)
    going.id, going.dir = "20260102-000000", check_all.RUNS / "20260102-000000"
    going.summary["id"] = going.id
    (going.dir / "images").mkdir(parents=True, exist_ok=True)
    going.summary["groups"]["move"] = {"checked": 1, "seconds": 0}
    going.add(issue(60, "jump"))
    saved = going.save()
    assert saved["finished"] is None and saved["groups"]["move"]["issues"] == 1
    assert json.loads((going.dir / "summary.json").read_text())["finished"] is None
    third = make_run("20260103-000000", [issue(20), issue(60, "jump")])
    assert [i["new"] for i in third["issues"]] == [False, True]  # against the first (finished) run


def test_a_kept_run_is_a_copy_that_stays_when_the_runs_are_cleared(runs):
    """보관: the run's summary and pictures copied under a name; read from there once build/check_runs is gone;
    kept again: only named again; 보관 해제: the copy removed."""
    made = make_run("20260101-000000", [issue(20)])
    (check_all.RUNS / "20260101-000000" / "images" / "0.png").write_bytes(b"png")
    assert check_all.kept_info("20260101-000000") is None
    assert check_all.keep("20260101-000000", "  손 흔들기 고치기 전  ")["name"] == "손 흔들기 고치기 전"
    assert check_all.run_dir("20260101-000000") == check_all.RUNS / "20260101-000000"  # (the run itself, while there)
    shutil.rmtree(check_all.RUNS)
    folder = check_all.run_dir("20260101-000000")
    assert folder == check_all.KEPT / "20260101-000000" and (folder / "images" / "0.png").read_bytes() == b"png"
    assert json.loads((folder / "summary.json").read_text()) == made
    assert check_all.keep("20260101-000000", "다른 이름")["name"] == "다른 이름"  # (no run to copy: named again)
    assert check_all.kept_info("20260101-000000")["name"] == "다른 이름"
    with pytest.raises(ValueError):
        check_all.keep("20260102-000000")
    check_all.unkeep("20260101-000000")
    assert check_all.run_dir("20260101-000000") is None and check_all.kept_info("20260101-000000") is None
    with pytest.raises(ValueError):
        check_all.unkeep("20260101-000000")
    make_run("20260103-000000", [issue(20)]), make_run("20260104-000000", [])
    check_all.keep("20260103-000000", "하나"), check_all.keep("20260104-000000", "둘")
    assert check_all.unkeep_all() == 2 and not list(check_all.KEPT.glob("*/summary.json"))
    assert check_all.run_dir("20260103-000000") == check_all.RUNS / "20260103-000000"  # (the runs themselves stay)


@pytest.mark.skipif(not CHROME.exists() or not shutil.which("node"), reason="needs Chrome and node")
def test_the_check_tab_lists_and_dismisses(runs, tmp_path):
    """A run made beforehand: its issues listed as cards, one dismissed (to the ignores) and shown again."""
    from studio_fixtures import run_server
    make_run("20260101-000000", [outline("top/top003", "베이직", [81, 196])], groups=("outline",))
    make_run("20260102-000000", [outline("top/top003", "베이직", [81, 196]), outline("top/top004", "팔짱", [81, 196])], groups=("outline",))
    env = {"AVATAR_CHECK_RUNS": str(check_all.RUNS), "AVATAR_CHECK_KEPT": str(check_all.KEPT),
           "AVATAR_CHECK_IGNORES": str(check_all.IGNORES),
           "AVATAR_CHECK_FIXED": str(check_all.FIXED), "AVATAR_CHECKLIST": str(check_all.CHECKLIST)}
    for url in run_server(tmp_path / "rigged", env):
        out = subprocess.run(["node", str(ROOT / "tests" / "viewer_check_tab.js"), url], check=True,
                             capture_output=True, text=True, cwd=ROOT, timeout=300).stdout
        shown = json.loads(out)
        break
    assert shown["errors"] == [] and shown["listed"] == 2 and shown["fresh"] == 1 and "외곽선" in shown["summary"]
    assert shown["afterDismiss"] == 1 and shown["hidden"] == 1 and shown["back"] == 2
    # 부위 · 의상 (several at once): 상의 of both; top003 alone its one; top003 and top004 both; 전체 back
    assert shown["picks"]["parts"][:1] == ["전체"] and "상의 2" in shown["picks"]["parts"], shown["picks"]
    assert shown["picks"]["outfits"] == ["전체", "top003 1", "top004 1"], shown["picks"]  # (상의 picked: its outfits only)
    assert shown["picks"]["top"] == 2 and shown["picks"]["one"] == 1 and shown["picks"]["two"] == 2 and shown["picks"]["all"] == 2, shown["picks"]
    assert shown["folds"] == [1, False, 0, True, 20, "x24", 24, False, 1], shown["folds"]
    assert shown["levels"] == ["볼 것 2", "새로 생긴 것 1", "꼭 고칠 것 0", "눈으로 볼 것 2", "작은 것 0", "숨긴 것 0"], shown["levels"]
    assert shown["memo"][1].startswith("[꺾임] ") and shown["memo"][2:] == [True, 1, True, "check"], shown["memo"]
    assert shown["moved"] == ["nod", 7, "[관절이 튐] 목이 돕니다", ["top/top004"]], shown["moved"]
    assert json.loads(check_all.IGNORES.read_text()) == {}  # dismissed, then shown again
    # 기록: the latest shown first of the two; the older one picked shows its own issue, and is kept under a name
    assert shown["runs"] == 2 and shown["older"] == 1 and shown["keptButton"] == "보관 해제"
    assert any(re.fullmatch(r"\d{4}-\d\d-\d\d_\d\d-\d\d-\d\d_전체점검_문제1", name) for name in shown["offered"])
    assert shown["keptOption"].startswith("★ 테스트용")
    # 전체삭제: the kept copy gone, the run itself still listed (no longer starred)
    assert "★" not in shown["cleared"] and shown["clearOff"] and not list(check_all.KEPT.glob("*/summary.json"))
    assert (check_all.RUNS / "20260101-000000" / "summary.json").exists()


def outline(item, pose, at, kind="kink"):
    return {"group": "outline", "target": item, "kind": kind, "mode": "pose", "pose": pose, "at": at,
            "message": "선이 7° 꺾임"}


def kept_picture(item, pose, kind="changed"):
    return {"group": "same", "target": item, "kind": kind, "mode": "pose", "pose": pose, "at": [100, 160], "message": "기준 그림과 다름"}


def now_picture(run_id, item, pose, data=b"now"):
    folder = check_all.RUNS / run_id / "now"
    folder.mkdir(exist_ok=True)
    (folder / check_all._picture_name(item, pose)).write_bytes(data)


def test_a_combination_problem_at_one_place_of_a_pose_is_listed_once_whatever_is_worn(runs):
    """The same sliver on many combinations is one problem (a rule of the page's draws them all); in another pose, of
    another kind or on the shoes, another. Every combination in it is a case of its own when it comes back."""
    def combo(item, bottom, pose, at, kind="top_out"):
        return {"group": "combo", "target": f"{item} · {bottom}", "items": [item, bottom], "kind": kind, "mode": "pose", "pose": pose, "at": at, "message": "x"}
    made = make_run("20260101-000000", [combo("top/top009", "bottom/bottom010", "베이직", [89, 180]), combo("top/top001", "bottom/bottom002", "베이직", [90, 182]),
                                        combo("top/top009", "bottom/bottom010", "동작01", [89, 180]), combo("top/top009", "bottom/bottom010", "베이직", [89, 180], "waist_gap"),
                                        combo("shoes/shoes003", "bottom/bottom005", "베이직", [89, 180])], groups=("combo",))
    assert [(i["target"], len(i.get("also", []))) for i in made["issues"] if i["pose"] == "베이직" and i["kind"] == "top_out"] == [
        ("top/top001 · bottom/bottom002", 1), ("shoes/shoes003 · bottom/bottom005", 0)]
    assert made["groups"]["combo"]["issues"] == 4
    assert check_all.case_of(made["issues"][0]) == "combo|top/top001 · bottom/bottom002|베이직|top_out"


def test_pictures_are_kept_as_right_only_when_asked_an_outfit_at_a_time_or_all(runs):
    """An outfit's changed poses are one issue; 기준으로 저장 keeps all of them and closes it in that run, the others
    left; with no issue named, every open one. Nothing left to keep, or no such run: refused."""
    made = make_run("20260101-000000", [kept_picture("top/top018", "대기"), kept_picture("top/top018", "뒷짐"),
                                        kept_picture("top/top013", "대기", "nobase")], groups=("same",))
    for item, pose in (("top/top018", "대기"), ("top/top018", "뒷짐"), ("top/top013", "대기")):
        now_picture("20260101-000000", item, pose)
    assert len(made["issues"]) == 2 and not check_all.BASE.exists()
    issue = next(i for i in made["issues"] if i["target"] == "top/top018")
    assert check_all.approve("20260101-000000", issue["id"]) == 1
    assert sorted(p.name for p in check_all.BASE.iterdir()) == ["top-top018-대기.png", "top-top018-뒷짐.png"]
    saved = json.loads((check_all.RUNS / "20260101-000000" / "summary.json").read_text())
    assert [i["target"] for i in check_all.mark(saved["issues"], "20260101-000000", {}, []) if not i["ignored"]] == ["top/top013"]
    assert check_all.approve("20260101-000000") == 1 and len(list(check_all.BASE.iterdir())) == 3
    for bad in (("20260101-000000", None), ("20260101-000000", "없음"), ("20260109-000000", None)):
        with pytest.raises(ValueError):
            check_all.approve(*bad)


@pytest.mark.skipif(not CHROME.exists() or not shutil.which("node"), reason="needs Chrome and node")
def test_an_outfit_changed_from_its_kept_pictures_is_found_and_one_with_none_is_not_passed(runs, monkeypatch):
    """No kept pictures: listed. Kept: nothing. A thin line drawn on one pose's kept picture: that pose, at the line."""
    import cv2
    monkeypatch.setattr(check_all, "v2_outfits", lambda: ["top/top018"])
    monkeypatch.setattr(check_all, "v2_setups", list)

    def check(run_id):
        run = check_all.Run(["same"], quick=False)
        run.id, run.dir = run_id, check_all.RUNS / run_id
        run.summary["id"] = run_id
        (run.dir / "images").mkdir(parents=True)
        assert check_all.run_same(run, 1, lambda *a: None) == 1
        run.summary["groups"]["same"] = {"checked": 1, "seconds": 0}
        out = run.finish()
        assert out["failed"] == []
        return [m for i in out["issues"] for m in check_all.members(i)]
    first = check("20260101-000000")
    assert len(first) >= 10 and {i["kind"] for i in first} == {"nobase"}
    check_all.approve("20260101-000000")
    assert check("20260102-000000") == []
    path = check_all.BASE / "top-top018-대기.png"
    k, im = check_all.SAME_SCALE, cv2.imdecode(__import__("numpy").fromfile(path, "uint8"), 1)
    im[165 * k:172 * k, 95 * k:95 * k + 4] = 200
    path.write_bytes(cv2.imencode(".png", im)[1].tobytes())
    (found,) = check("20260103-000000")
    assert (found["pose"], found["kind"]) == ("대기", "changed") and abs(found["at"][0] - 95.2) < 0.5 and abs(found["at"][1] - 168.5) < 0.5


def test_the_checks_are_of_the_outfits_converted():
    assert check_all.USUAL == ["move", "outline", "combo", "same"]
    path = list(sys.path)
    outfits = check_all.v2_outfits()
    assert sys.path == path  # (the lab's folder is not left in front of the pipeline's)
    assert outfits and all(o.split("/")[0] in ("top", "bottom") for o in outfits)
    assert set(check_all.QUICK_OUTLINE) <= set(outfits)
    setups = check_all.v2_setups()
    assert "setup/setup045" in setups and not set(setups) & set(outfits)
    assert all(check_all.ALL_KINDS[k] == v for v, k in check_all.OUTLINE_KINDS.items())


def test_an_outfits_outline_problem_at_one_place_in_many_poses_is_listed_once(runs):
    """The same kink of an outfit in other poses is one problem, the poses under it; another place, another kind or
    another outfit is another. A fix moving it a little is still the same one in the next run."""
    found = [outline("bottom/bottom001", "베이직", [80.5, 195.9]), outline("bottom/bottom001", "팔짱", [81.2, 196.4]),
             outline("bottom/bottom001", "베이직", [119.2, 195.9]), outline("bottom/bottom001", "동작01", [80.5, 195.9], "step"),
             outline("bottom/bottom002", "베이직", [80.5, 195.9])]
    first = make_run("20260101-000000", found, groups=("outline",))
    assert [(i["target"], i["pose"], [a["pose"] for a in i.get("also", [])]) for i in first["issues"]] == [
        ("bottom/bottom001", "베이직", ["팔짱"]), ("bottom/bottom001", "베이직", []), ("bottom/bottom001", "동작01", []),
        ("bottom/bottom002", "베이직", [])]
    assert first["groups"]["outline"]["issues"] == 4
    ids = {i["id"] for i in first["issues"]}
    assert len(ids) == 4 and all("|베이직|" in i or "|동작01|" in i for i in ids)
    second = make_run("20260102-000000", [outline("bottom/bottom001", "베이직", [80.9, 195.7])], groups=("outline",))
    assert second["issues"][0]["new"] is False
    assert check_all.case_of(second["issues"][0]) == "outline|bottom/bottom001|베이직|kink"


def test_what_a_pose_showed_is_kept_until_it_is_drawn_otherwise(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(check_all.ROOT / "tools" / "pose_rig_lab"))
    monkeypatch.setattr(check_all, "data_path", lambda *a: tmp_path.joinpath(*a))
    figs = {"drawn": '<g clip-path="url(#v2-stripes-11)"/><g clip-path="url(#v2-stripes-12)"/>'}
    kept = lambda told, pose="대기": check_all._kept("outline", "top/top001", pose, told)  # noqa: E731
    kept(figs)[1]([1])
    assert kept(figs)[0] is None and not any(tmp_path.iterdir())  # (off: nothing kept)
    monkeypatch.delenv("AVATAR_CHECK_CACHE")
    kept(figs)[1]([])
    assert kept(figs)[0] == [] and kept(figs, "팔짱")[0] is None  # (nothing found is kept too; another pose is another)
    counted = {"drawn": figs["drawn"].replace("11", "31").replace("12", "32")}
    assert kept(counted)[0] == []  # (the same clips, counted later in the page's life)
    assert kept({"drawn": figs["drawn"].replace("12", "11")})[0] is None and kept({"drawn": figs["drawn"] + " "})[0] is None
    monkeypatch.setattr(check_all, "version", lambda name: "0")
    assert kept(figs)[0] is None  # (another version of what draws and reads the picture)


@pytest.mark.skipif(not CHROME.exists() or not shutil.which("node"), reason="needs Chrome and node")
def test_the_outline_check_runs_on_the_v2_outfits(runs, monkeypatch):
    """The quick outline check where there is no Rust (the app): a v2 top and bottom in every 리깅 테스트 pose, each finding with its pose, place,
    words and a picture round it."""
    monkeypatch.setenv("AVATAR_CHECK_ENGINE", "off")
    run = check_all.Run(["outline"], quick=True)
    checked = check_all.run_outline(run, True, 2, lambda *a: None)
    assert checked == len(check_all.QUICK_OUTLINE) and run.summary["failed"] == []
    found = run.summary["issues"]
    assert found, "bottom001's waist kinks (as drawn) are found"
    for i in found:
        assert i["target"] in check_all.QUICK_OUTLINE and i["kind"] in check_all.OUTLINE_KINDS.values()
        assert i["pose"] and len(i["at"]) == 2 and i["message"]
        assert (run.dir / i["image"]).read_bytes()[:4] == b"\x89PNG"
    # (the poses of an outfit apart: the same findings, in the same order)
    whole = check_all._outline_job("bottom/bottom001")
    apart = sorted(check_all._outline_job("bottom/bottom001", 0, 2) + check_all._outline_job("bottom/bottom001", 1, 2), key=lambda x: x["n"])
    assert whole == apart


@pytest.mark.skipif(not CHROME.exists() or not shutil.which("node"), reason="needs Chrome and node")
def test_the_check_tab_shows_its_checks_and_the_outlines_poses(runs, tmp_path):
    """The groups to check; an outline problem names its pose and the other poses with it."""
    from studio_fixtures import run_server
    make_run("20260101-000000", [outline("bottom/bottom001", "베이직", [80.5, 195.9]),
                                 outline("bottom/bottom001", "팔짱", [81.2, 196.4]),
                                 kept_picture("top/top018", "대기"),
                                 {"group": "diff", "target": "top/top001", "kind": "redrawn", "motion": "nod", "label": "끄덕끄덕", "mode": "move", "frame": 9, "changed": ["top/top001", "setup/setup051"],
                                  "level": "look", "message": "움직임이 바뀜 · 2벌, 가장 큰 곳의 넓이 3"}], groups=("outline", "same", "diff"))
    now_picture("20260101-000000", "top/top018", "대기")
    told = check_all.RUNS / "20260101-000000" / "summary.json"
    told.write_text(json.dumps({**json.loads(told.read_text()), "changed": {"outfits": ["bottom/bottom001"], "motions": ["고개 끄덕"]}, "before": {"id": "abc1234", "at": 1798761600, "title": "Nod <b>"}}))
    env = {"AVATAR_CHECK_BASE": str(check_all.BASE), "AVATAR_CHECK_RUNS": str(check_all.RUNS), "AVATAR_CHECK_KEPT": str(check_all.KEPT),
           "AVATAR_CHECK_IGNORES": str(check_all.IGNORES),
           "AVATAR_CHECK_FIXED": str(check_all.FIXED), "AVATAR_CHECKLIST": str(check_all.CHECKLIST)}
    for url in run_server(tmp_path / "rigged", env):
        out = subprocess.run(["node", str(ROOT / "tests" / "viewer_check_outline.js"), url], check=True,
                             capture_output=True, text=True, cwd=ROOT, timeout=300).stdout
        shown = json.loads(out)
        break
    assert shown["errors"] == []
    assert shown["groups"] == ["move", "outline", "combo", "same", "diff"]
    assert shown["sizes"] == ["types", "changed", "all", "quick"]
    assert shown["changed"].startswith("바뀐 모션 1개는 모든 옷에서 봤습니다: 고개 끄덕. 바뀐 옷 1벌은 모든 모션에서 봤습니다: "), shown["changed"]
    assert shown["menu"] == ["점검 항목 전체", "점검 항목 3개", "점검 항목 전체"], shown["menu"]
    # 모션 전후 비교: not one of 전체; what to compare with shows once it is picked
    assert shown["diff"]["before"] == [True, False] and shown["diff"]["commits"] > 0 and shown["diff"]["menu"] == "점검 항목 전체 + 전후 비교", shown["diff"]
    assert "Nod <b>" in shown["diff"]["note"] and "달라진 옷: " in shown["diff"]["card"] and "문제 아님" not in shown["diff"]["card"] and "열기" in shown["diff"]["card"], shown["diff"]
    # 확인된 그림: no 숨기기 on its card, 기준으로 저장 keeps the picture and closes it
    assert shown["base"] == {"dismiss": False, "all": True, "left": 0}, shown["base"]
    assert (check_all.BASE / "top-top018-대기.png").read_bytes() == b"now"
    assert shown["cards"] == 3 and "외곽선" in shown["summary"]
    assert "꺾임" in shown["tags"] and shown["where"] == "리깅 테스트 · 베이직 포즈"
    assert "팔짱 포즈" in shown["also"] and "꺾임" in shown["measure"]


def test_a_type_stands_for_its_items_plain_and_patterned_apart(monkeypatch):
    """대표 점검: one outfit a shape, another when it has a pattern, the ones often mended, and any of no type."""
    check_all.standing([])  # (its folder on the path)
    import item_types
    types = json.loads(item_types.TYPES.read_text())
    assert all(set(t.get("plain", [])) <= set(t["items"]) for of in types.values() for t in of)
    monkeypatch.setattr(item_types, "mended", lambda: {**dict.fromkeys(["top/top001", "top/top005", "top/top031", "top/top021", "top/top999"], 0), "top/top008": 2, "top/top020": 3})
    items = ["top/top001", "top/top005", "top/top008", "top/top021", "top/top031", "top/top999"]
    assert check_all.standing(items) == ["top/top001", "top/top008", "top/top999"]  # (plain, patterned: the one mended most, no type)
    assert check_all.standing([*items[:3], "top/top020", *items[3:]]) == ["top/top001", "top/top020", "top/top999"]
    assert check_all.standing(items, shapes=True) == ["top/top008", "top/top999"]


def test_a_run_of_types_is_no_measure_of_a_full_one(runs):
    """A problem on an outfit the 대표 점검 left out is not new in the next full check."""
    full = check_all.Run(["outline"], quick=False)
    full.add({"group": "outline", "target": "top/top031", "kind": "kink", "pose": "대기", "at": [1, 1], "message": "a"})
    full.summary["groups"] = {"outline": {"checked": 1}}
    full.finish()
    for name, types in (("b", True), ("c", False)):
        run = check_all.Run(["outline"], quick=False, types=types)
        run.id = full.id + name
        if not types:
            run.add({"group": "outline", "target": "top/top031", "kind": "kink", "pose": "대기", "at": [1, 1], "message": "a"})
        run.dir = check_all.RUNS / run.id
        run.dir.mkdir(exist_ok=True)
        run.summary["id"], run.summary["groups"] = run.id, {"outline": {"checked": 1}}
        got = run.finish()
    assert [i["new"] for i in got["issues"]] == [False]


def test_a_quick_run_is_no_measure_of_a_full_one(runs, monkeypatch):
    """A quick check looks at the poses alone: what the motions had before it is not new in the next full check."""
    monkeypatch.setattr(check_all, "_engine", lambda: True)
    make_run("20260101-000000", [in_motion("top/top001", "wave", 3, 0.4)], groups=("outline",))
    quick = check_all.Run(["outline"], quick=True)
    quick.summary["groups"] = {"outline": {"checked": 1}}
    quick.finish()
    assert [i["new"] for i in make_run("29990101-000000", [in_motion("top/top001", "wave", 3, 0.4)], groups=("outline",))["issues"]] == [False]


def in_motion(item, motion, frame, off, at=(1, 1)):
    return {"group": "outline", "target": item, "kind": "kink", "mode": "move", "motion": motion, "label": motion, "frame": frame, "at": list(at), "message": f"선이 9° 꺾임 (매끄러운 선에서 {off} 벗어남)"}


def test_an_outfits_outline_problem_in_many_motions_is_a_line_with_the_worst_first_and_a_new_one_apart(runs):
    first = make_run("20260101-000000", [in_motion("top/top001", "wave", 3, 0.4), in_motion("top/top001", "nod", 9, 0.9), outline("top/top001", "베이직", [1, 1])], groups=("outline",))
    assert [(i.get("motion"), len(i.get("also", []))) for i in first["issues"]] == [("nod", 1), (None, 0)]
    # the same ones, one of them moved and a little bigger; one grown half as big again; one in another motion
    again = make_run("20260102-000000", [in_motion("top/top001", "wave", 30, 0.5, (9, 9)), in_motion("top/top001", "nod", 9, 0.9), outline("top/top001", "베이직", [1, 1])], groups=("outline",))
    assert [i["new"] for i in again["issues"]] == [False, False]
    more = make_run("20260103-000000", [in_motion("top/top001", "wave", 3, 0.8), in_motion("top/top001", "nod", 9, 0.9), in_motion("top/top001", "run", 1, 0.4), outline("top/top001", "베이직", [1, 1])], groups=("outline",))
    assert sorted((i.get("motion") or "", i["new"], len(i.get("also", []))) for i in more["issues"]) == [("", False, 0), ("nod", False, 0), ("wave", True, 1)]


@pytest.mark.skipif(not CHROME.exists() or not shutil.which("node"), reason="needs Chrome and node")
def test_what_a_change_did_to_the_motions_is_listed_with_its_pictures_and_only_when_asked_for(runs, monkeypatch):
    mc = check_all._compare()
    was, now = mc.PAGE, runs / "now.html"
    old, new = "ry: T([[0, 0], [10, 0.6]", "ry: T([[0, 0], [10, 1.6]"
    text = was.read_text()
    assert old in text
    now.write_text(text.replace(old, new, 1))
    asked = []
    monkeypatch.setattr(mc, "page_of", lambda commit, folder: asked.append(commit) or was)
    monkeypatch.setattr(mc, "PAGE", now)
    monkeypatch.setattr(mc, "commits", lambda n=15: [{"id": "abc1234", "at": 1, "title": "Nod"}])
    monkeypatch.setattr(sys, "argv", ["check_all.py", "--groups", "diff", "--before", "abc1234", "--items", "top/top001", "bottom/bottom001", "--workers", "2"])
    assert check_all.main() == 0 and asked == ["abc1234"]
    (got,) = [json.loads(p.read_text()) for p in check_all.RUNS.glob("*/summary.json")]
    (one,) = got["issues"]
    assert (one["motion"], one["changed"], one["level"], one["new"]) == ("nod", ["top/top001", "bottom/bottom001"], "look", False) and got["before"]["title"] == "Nod", one
    assert (check_all.RUNS / got["id"] / one["image"]).exists() and "모든 옷" in one["message"] and not got["failed"]
    assert "diff" not in check_all.USUAL and not check_all.KEYS.exists()


def test_outlines_looked_for_another_way_are_not_all_new(runs, monkeypatch):
    monkeypatch.setattr(check_all, "_engine", lambda: False)
    make_run("20260101-000000", [outline("top/top001", "베이직", [1, 1])], groups=("outline",))
    monkeypatch.setattr(check_all, "_engine", lambda: True)
    assert [i["new"] for i in make_run("20260102-000000", [outline("top/top001", "대기", [9, 9])], groups=("outline",))["issues"]] == [False]


def test_what_changed_since_a_group_last_looked_is_looked_at_and_what_is_new_and_open_again(runs):
    keys = {"outfits": {"top/top001": "a", "setup/setup001": "b"}, "motions": {"wave": "c", "nod": "d"}}
    assert check_all.changed_since(keys, {}) == (["top/top001", "setup/setup001"], ["wave", "nod"])
    make_run("20260101-000000", [], groups=("outline",))
    run = check_all.Run(["outline"], quick=False)
    run.id, run.summary["groups"] = "20260102-000000", {"outline": {"checked": 1}}
    run.add(in_motion("top/top001", "wave", 3, 0.4))
    run.add({**outline("setup/setup001", "대기", [1, 1]), "message": "(매끄러운 선에서 0.1 벗어남)"})  # (a small one: not told again)
    run.finish()
    check_all.looked(run, keys)
    assert check_all.changed_since(keys, check_all.last_looked()["outline"]) == ([], ["wave"])
    assert check_all.changed_since({**keys, "motions": {"wave": "c", "nod": "x"}, "outfits": {**keys["outfits"], "top/top002": "n"}}, check_all.last_looked()["outline"]) == (["top/top002"], ["wave", "nod"])
    run.summary["failed"].append({"group": "outline", "target": "top/top001", "error": ""})  # (not all was looked at: as it was)
    run.summary["issues"] = []
    check_all.looked(run, keys)
    assert check_all.changed_since(keys, check_all.last_looked()["outline"]) == ([], ["wave"])


def test_a_jump_is_looked_for_again_till_it_is_mended(runs, monkeypatch):
    """모양이 튐 is found by the outlines' check and told in the motions' group: a new one left as it is, or one a run of the outlines alone
    did not tell, is looked for again by both."""
    import engine_check
    keys = {"outfits": {"top/top001": "a"}, "motions": {"wave": "c", "nod": "d"}}
    monkeypatch.setattr(check_all, "_engine", lambda: True)
    monkeypatch.setattr(engine_check, "asked", lambda items=(): {"outfits": [{"id": "top/top001"}], "names": {"wave": "w", "nod": "n"}})
    monkeypatch.setattr(engine_check, "keys", lambda what: keys)
    monkeypatch.setattr(check_all, "run_move", lambda run, *a: 1)
    asked = []

    def outline_check(run, *a):
        asked.append((list(run.items or []), sorted(run.only.get("top/top001", []))))
        if "move" in run.groups:
            run.add({"group": "move", "target": "top/top001", "kind": "shape", "mode": "move", "motion": "wave", "frame": 3, "level": "fix", "at": [1, 1], "message": "폭 6"})
        return 1
    monkeypatch.setattr(check_all, "run_outline", outline_check)
    make_run("20260101-000000", [], groups=("move", "outline"))
    n = iter(range(10))
    monkeypatch.setattr(check_all.time, "strftime", lambda *a: f"20270101-00000{next(n)}")

    def check(*args):
        monkeypatch.setattr(sys, "argv", ["check_all.py", *args])
        assert check_all.main() == 0
        return asked[-1]
    check("--groups", "outline")  # (every jump there is left untold)
    assert check("--changed", "--groups", "outline") == ([], [])
    assert check("--changed", "--groups", "move", "outline") == (["top/top001"], ["nod", "wave"])
    assert check("--changed", "--groups", "move", "outline") == ([], ["wave"])
    assert check("--changed", "--groups", "move", "outline") == ([], ["wave"])  # (still there)


def test_every_finding_of_the_engines_is_told_in_words_with_its_size():
    told = {k: check_all.outline_message(check_all.engine_finding({"kind": k, "size": 1.234, "off": 0.456 if "꺾임" in k else None})) for k in check_all.OUTLINE_KINDS if k not in ("무늬 빠짐", "없던 띠")}
    assert told["꺾임"] == "선이 1.2° 꺾임 (매끄러운 선에서 0.456 벗어남)" and told["틈"].endswith("(넓이 1.23)") and "None" not in "".join(told.values())
    assert check_all.outline_message(check_all.engine_finding({"kind": "끊김", "size": 4, "off": 0})) == "몸에서 떨어져 보이는 부분 (넓이 4)"


@pytest.mark.skipif(not CHROME.exists() or not shutil.which("node") or not shutil.which("cargo"), reason="needs Chrome, node and Rust")
def test_only_what_changed_is_checked(runs, monkeypatch, capsys):
    """A new outfit in every motion and a new motion on every outfit; then nothing, when nothing changed."""
    import engine_check
    what = engine_check.asked(["top/top019", "bottom/bottom001", "setup/setup051"])
    monkeypatch.setattr(engine_check, "asked", lambda items=(): what)
    keys = engine_check.keys(what)
    had = {"outfits": {i: k for i, k in keys["outfits"].items() if i != "top/top019"}, "motions": {m: k for m, k in keys["motions"].items() if m != "nod"}}
    check_all.KEYS.write_text(json.dumps({"outline": had}))
    monkeypatch.setattr(sys, "argv", ["check_all.py", "--changed", "--groups", "outline", "--workers", "4"])
    assert check_all.main() == 0
    (got,) = [json.loads(p.read_text()) for p in check_all.RUNS.glob("*/summary.json")]
    assert got["changed"] == {"outfits": ["top/top019"], "motions": [what["names"]["nod"]]} and not got["failed"]
    every = [m for i in got["issues"] for m in check_all.members(i)]
    assert {m["target"] for m in every if m["mode"] == "pose"} == {"top/top019"} and {m["motion"] for m in every if m["mode"] == "move" and m["target"] != "top/top019"} <= {"nod"}
    assert all((check_all.RUNS / got["id"] / i["image"]).exists() for i in got["issues"])
    shutil.rmtree(check_all.RUNS)
    assert check_all.main() == 0
    (got,) = [json.loads(p.read_text()) for p in check_all.RUNS.glob("*/summary.json")]
    assert got["changed"] == {"outfits": [], "motions": []} and got["groups"]["outline"]["checked"] == 0
    run = check_all.Run(["outline"], quick=True)  # (빠른 점검: every outfit, in the poses alone)
    assert check_all.run_outline(run, True, 4, lambda *a: None) == 3 and {i["mode"] for i in run.summary["issues"]} == {"pose"}
