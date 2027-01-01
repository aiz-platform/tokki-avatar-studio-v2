"""모션 점검 (tools/pose_rig_lab/motion_check.js): what it must find, that the motions shipped have none of it, and the card
and the memos of the studio's 모션 menu, in the studio and in the Mac app's mode alike."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def node(script, *args):
    done = subprocess.run(["node", str(ROOT / "tests" / script), *args], capture_output=True, text=True, cwd=ROOT, timeout=170)
    assert done.returncode == 0, done.stderr[-3000:]
    return json.loads(done.stdout)


def test_a_motion_broken_on_purpose_is_found_and_a_calm_one_is_not():
    assert node("motion_check_faults.js") == {"calm": [], "jerk": ["speed"], "unrested": ["rest", "rest"], "swapped": ["swap"], "shown": ["hand"], "jumps": [], "raised": [],
                                               "hands": {"lump": [["clasp", "fix"]], "mended": [], "shaking": [["clasp", "fix"]], "raised": [["hat", "look"]], "passing": [], "over": [],
                                                         "auto_curious": [], "auto_awkward": [["hat", "ok"]], "auto_celebrate": [], "auto_sorry": [], "auto_scared": [], "squat": []},
                                               "made": {"high": [["foreL", "foreR"], [], True, True], "straight": [["foreR"], [], True, True], "behind": [None, [["hat", "ok"]], True, True],
                                                        "kept": [None, [["hat", "look"]], False, True], "over": [None, [], True, True], "based": [["foreR"], [], True, True]},
                                               "effects": {"seen": [], "off": [["fxhid", "look", "「별」"]], "half": [["fxhid", "look", "「별」 2개 중 1개"]], "small": [["fxhid", "look", "「small」"]], "behind": [["fxhid", "look", "「behind」"]],
                                                           "spread": [["fxmany", "fix", "효과를 놓을 수 있는 "]], "walk": []},
                                               "ankle": [], "ankleBefore": ["march", "dance_combo"],
                                               "shapes": {"knee": [["shape", "ok"]], "wide": [["shape", "fix"]], "over": [["shape", "ok", True]], "mended": [], "broken": [["shape", "fix", 6, 6]]}}


def _hats():
    sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
    import hat_check
    return hat_check


def test_no_hat_reaches_past_where_the_check_looks():
    """MC_HATS (motion_check.js): widen the rows when a new hat is named here."""
    hat_check = _hats()
    todo = hat_check.items()
    assert len(todo) > 80
    assert hat_check.check(todo) == []


def test_a_hat_too_wide_or_over_the_elbow_is_named(monkeypatch):
    """Boxes for hats, in the canvas's units (lab / 0.3665): out past the widest at the chin; down over the elbows; a small one."""
    import tempfile
    hat_check = _hats()
    box = lambda x, y, w, h: {"template": f'<rect x="{x / 0.3665}" y="{y / 0.3665}" width="{w / 0.3665}" height="{h / 0.3665}"/>', "values": []}  # noqa: E731
    hats = {"wide": box(10, 130, 100, 10), "low": box(60, 100, 80, 80), "small": box(60, 60, 80, 40)}
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / "hats.json"
        file.write_text(json.dumps({k: {"layers": [v], "avatar": {"frames": 0, "skin": None, "layers": []}} for k, v in hats.items()}))
        done = subprocess.run(["node", str(ROOT / "tools" / "pose_rig_lab" / "hat_check_run.js"), str(ROOT / "catalog" / "rig_test" / "index.html"), str(file)],
                              capture_output=True, text=True, cwd=ROOT / "tools", timeout=60)
    assert done.returncode == 0, done.stderr[-2000:]
    found = [json.loads(line) for line in done.stdout.splitlines()]
    assert [(f["item"], f["kind"]) for f in found] == [("wide", "hat_wide"), ("low", "hat_low")] and all(f["png"] for f in found)
    assert {k for k in hat_check.KINDS} == {"hat_wide", "hat_low"}


def test_the_motions_shipped_have_nothing_to_mend():
    """A top with wide trousers (hands behind show between the legs), a robe, bare arms: where the faults were."""
    sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
    import motion_check
    found = dict(motion_check.check(["top/top001", "setup/setup016", "setup/setup027", "bottom/bottom001", "bottom/bottom005"]))
    assert len(found) == 5
    assert [(o, f["motion"], f["message"]) for o, fs in found.items() for f in fs if f["level"] == "fix"] == []


def test_an_outfit_as_it_was_is_not_checked_again(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
    import app_paths
    import motion_check
    monkeypatch.delenv("AVATAR_CHECK_CACHE")
    monkeypatch.setattr(app_paths, "data_path", lambda *a: tmp_path.joinpath(*a))
    items, page = ["top/top001", "bottom/bottom001"], tmp_path / "page.html"
    text = motion_check.PAGE.read_text()
    page.write_text(text)
    first = dict(motion_check.check(items, page))
    files = [tmp_path / "build" / "motion_cache" / f"{i.replace('/', '-')}.json" for i in items]
    told = [json.loads(f.read_text()) for f in files]
    for f, r in zip(files, told):  # (marked: seen again only when told from here)
        f.write_text(json.dumps({**r, "found": ["kept"]}))
    assert dict(motion_check.check(items, page)) == {i: ["kept"] for i in items}
    # another outfit's own data changed: these two still as they were; the page's rules changed: both checked again
    at = text.index('"id": "top/top002"')
    page.write_text(text[:at] + '"id": "top/top002x"' + text[at + len('"id": "top/top002"'):])
    assert dict(motion_check.check(items, page)) == {i: ["kept"] for i in items}
    page.write_text(text + "<!-- -->")
    assert dict(motion_check.check(items, page)) == first


@pytest.mark.parametrize("app", ["", "1"])
def test_the_card_checks_and_a_memo_is_kept_listed_and_opened(tmp_path, app):
    from studio_fixtures import run_server
    for url in run_server(tmp_path / "rigged", {"AVATAR_OUTFIT_DRAFTS_DIR": str(tmp_path / "drafts"), "AVATAR_APP": app, "AVATAR_USER": "mina", "AVATAR_DATA_DIR": str(tmp_path / "data") if app else ""}):
        got = node("motion_check_page.js", url)
    assert got["errors"] == []
    assert "꼭 고칠 것 0" in got["checked"] and got["ok"] > 0
    assert got["stopped"] == ["disco", None, True] and got["saved"].startswith("메모를 등록했습니다") and got["closing"] == [1, True, True]
    assert got["solid"] == "rgb(255, 255, 255)"  # (the box was see-through)
    assert got["memos"] == [["모션 디스코 포인트 · 0.7초", "팔이 너무 빨라요 <b>", "작성자: mina", ["복사하기", "열기"]]]
    assert got["count"] == "메모 1"
    said = got["copied"][0].split("\n")
    assert said[:3] == ["작성자: mina", "메모: 팔이 너무 빨라요 <b>", "대상: 모션 디스코 포인트 (disco) · 0.7초 (20프레임)"] and said[3].startswith("입은 것: ") and len(said) == 4
    assert got["copied"][1] == got["copied"][0]
    kind = got["finding"].split(" · ", 1)[1]
    assert got["drafted"].startswith("[") and got["drafted"].endswith(kind)
    look = got["fine"][0][0]
    assert look > 0 and got["fine"] == [[look, 0], [look - 1, 1], [look, 0], [look - 1, 1], [look - 1, 1]], got["fine"]
    assert got["opened"] == ["disco", 20, "팔이 너무 빨라요 <b>"]
    assert got["wornOpened"] == got["worn"] and got["wornFresh"] == got["wornAgain"] == ["top/top002", "bottom/bottom002"]
