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
                                               "ankle": [], "ankleBefore": ["march", "dance_combo"],
                                               "shapes": {"knee": [["shape", "ok"]], "mended": [], "broken": [["shape", "fix", 6, 6]]}}


def _hat(task):
    """The layers a hat or a hair is drawn by in front of the body, still."""
    import os
    import tempfile
    slot, item, head_box = task
    os.environ["AVATAR_CATALOG_DIR"] = str(ROOT / "tests" / "fixtures" / "catalog")
    sys.path.insert(0, str(ROOT / "pipeline"))
    import catalog_rig
    import motions
    import parts_v2_avatar
    from catalog_model import Catalog
    with tempfile.TemporaryDirectory() as tmp:
        catalog_rig.RIGGED, catalog_rig.WORK, parts_v2_avatar.WORK = Path(tmp) / "rigged", Path(tmp) / "items", Path(tmp) / "v2"
        idle = next(m for m in (make() for make in motions.ALL) if m.name == "idle")
        layers = parts_v2_avatar.avatar(Catalog(), {slot: item}, idle, head_box, {})["layers"]
    return f"{slot}/{item}", [l for l in layers if l["slot"] == slot and l["bone"] == "head" and l["band"] >= 135]


def test_no_hat_reaches_past_where_the_check_looks(tmp_path):
    """MC_HATS (motion_check.js): widen the rows when a new hat is named here."""
    from concurrent.futures import ProcessPoolExecutor
    import catalog_rig
    from catalog_model import Catalog
    catalog = Catalog()
    box = catalog_rig.reference_head_box(catalog)
    with ProcessPoolExecutor(6) as pool:
        hats = dict(pool.map(_hat, [(slot, i["id"], box) for slot in ("headwear", "headitem", "hair") for i in catalog.slots[slot]["items"]]))
    assert sum(map(bool, hats.values())) > 80
    (tmp_path / "hats.json").write_text(json.dumps({k: v for k, v in hats.items() if v}))
    assert node("hat_reach.js", str(tmp_path / "hats.json")) == []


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
