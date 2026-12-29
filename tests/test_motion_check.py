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
                                               "ankle": [], "ankleBefore": ["march", "dance_combo"],
                                               "shapes": {"knee": [["shape", "ok"]], "mended": [], "broken": [["shape", "fix", 6, 6]]}}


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
    for url in run_server(tmp_path / "rigged", {"AVATAR_OUTFIT_DRAFTS_DIR": str(tmp_path / "drafts"), "AVATAR_APP": app, "AVATAR_DATA_DIR": str(tmp_path / "data") if app else ""}):
        got = node("motion_check_page.js", url)
    assert got["errors"] == []
    assert "꼭 고칠 것 0" in got["checked"] and got["ok"] > 0
    assert got["stopped"] == ["disco", None, True] and got["saved"].startswith("저장했습니다")
    assert got["solid"] == "rgb(255, 255, 255)"  # (the box was see-through)
    assert got["memos"] == [["모션 디스코 포인트 · 0.7초", "팔이 너무 빨라요 <b>"]]
    assert got["count"] == "메모 1" and got["countAfter"] == "메모"  # (those to do)
    said = got["copied"][0].split("\n")
    assert said[0] == "[모션 디스코 포인트 (disco)] 0.7초 (20프레임)" and said[1].startswith("입은 것: ") and said[2] == "메모: 팔이 너무 빨라요 <b>"
    assert got["copied"][1] == got["copied"][0]
    kind = got["finding"].split(" · ", 1)[1]
    assert got["drafted"].startswith("[") and got["drafted"].endswith(kind)
    look = got["fine"][0][0]
    assert look > 0 and got["fine"] == [[look, 0], [look - 1, 1], [look, 0], [look - 1, 1], [look - 1, 1]], got["fine"]
    assert got["answer"] == got["stays"] == "답: 느리게 했어요 <b>"
    assert got["opened"] == ["disco", 20, "팔이 너무 빨라요 <b>"] and got["done"] == "할 것 0개 · 처리함 1개"
