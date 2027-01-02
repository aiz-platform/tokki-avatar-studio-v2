"""출시 점검 (pipeline/release_gate.py): what a motion has to pass to go into the release, and when it has to again."""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "tools"), str(ROOT / "tests")]
import motion_v2  # noqa: E402
import release_gate  # noqa: E402
import studio_server  # noqa: E402
from studio_fixtures import pass_check, server  # noqa: E402,F401

PAGE = studio_server.RIG_TEST_PAGE
LOOK = {"kind": "swap", "level": "look", "frame": 10, "value": 3, "message": "앞뒤가 바뀝니다"}
FIX = {**LOOK, "kind": "hand", "level": "fix", "message": "숨긴 손이 보입니다"}


def saved(server, label="인사"):  # noqa: F811
    motion = motion_v2.clean_motion(motion_v2.fake_motion("", None))[0]
    return server.post("/api/motion-v2/save", {"motion": motion, "label": label, "request": ""})["name"]


def found(name, *rows):
    release_gate.keep(name, release_gate.mark(release_gate.motion_of(name), PAGE), [{"item": f"top/top00{i + 1}", "fit": "", "found": f} for i, f in enumerate(rows)])


def test_the_server_takes_only_a_motion_checked_mended_and_watched(server):  # noqa: F811
    name = saved(server)
    ask = lambda ok, expect=400: server.post("/api/motion-v2/trash", {"do": "release", "name": name, "ok": ok}, expect=expect)  # noqa: E731
    assert "먼저" in ask(["watched"])["error"]
    found(name, [FIX], [])
    assert "꼭 고칠 것 1가지" in ask(["watched", "hand"])["error"]
    found(name, [LOOK], [{**LOOK, "value": 9, "frame": 20}])
    told = server.get(f"/api/motion-v2/release/{name}")
    assert told["look"] == [{"kind": "swap", "message": "앞뒤가 바뀝니다", "frame": 20, "item": "top/top002", "n": 2}] and not told["passed"]
    for ok in ([], ["watched"], ["swap"], "watched", [{}]):
        assert "확인한 뒤" in ask(ok)["error"], ok
    assert motion_v2.released() == []
    assert [m["checked"] for m in ask(["swap", "watched"], 200)["motions"]] == [True] and len(motion_v2.released()) == 1


def test_one_released_is_checked_again_once_an_outfit_or_a_rule_changed(server, monkeypatch):  # noqa: F811
    name = saved(server, "손 인사")
    server.post("/api/motion-v2/trash", pass_check(name))
    release_gate.refuse(motion_v2.released(), PAGE)
    monkeypatch.setattr(release_gate, "rules", lambda page: "another")
    assert [m["checked"] for m in server.get("/api/motion-v2")] == [False]
    for kind in ("lottie", "data"):
        assert "손 인사" in server.post("/api/item-lottie", {"motions": [name], "kind": kind}, expect=400)["error"]
    with pytest.raises(ValueError, match="손 인사"):
        release_gate.refuse(motion_v2.released(), PAGE)
    assert server.get(f"/api/motion-v2/release/{name}")["state"] == "old"


def test_the_check_of_a_kept_motion_is_kept(server):  # noqa: F811
    name = saved(server)
    job = server.post("/api/motion-v2/outfits", {"name": name}, expect=202)
    got = server.wait(job["id"])
    assert got["state"] == "done" and got["result"] == server.get(f"/api/motion-v2/release/{name}"), got
    assert (got["result"]["state"], got["result"]["outfits"], got["result"]["passed"]) == ("checked", 2, False)
    for bad in ("m2_00000000", "../x", None):
        server.post("/api/motion-v2/outfits", {"name": bad}, expect=400)


def test_an_item_that_moves_by_itself_does_not_stop_a_motion(server, monkeypatch):  # noqa: F811
    """spitem004's own noodles were taken for the motion's jump: no motion could go into the release (2027-01-02)."""
    monkeypatch.setattr(studio_server.motion_outfits, "outfits", lambda whole=False: ["setup/spitem004"])
    job = server.post("/api/motion-v2/outfits", {"name": saved(server)}, expect=202)
    assert server.wait(job["id"])["result"]["fix"] == []


def test_what_a_check_goes_by_is_in_its_mark(tmp_path):
    """The outfits are read out of the page, each whole: a changed one is another mark, a changed screen is not."""
    text = PAGE.read_text()
    got = release_gate.DATA.findall(text)
    assert len(got) == 14 and all(re.search(r";(?:  //.*)?\n$", g) for g in got), [g[-60:] for g in got]
    page = tmp_path / "page.html"
    page.write_text(text)
    was = release_gate.rules(page)
    page.write_text(text.replace("개발자에게 메모", "메모") + " ")
    assert release_gate.rules(page) == was
    page.write_text(text.replace("const TOP_FITS = {", 'const TOP_FITS = {"x": 1,', 1) + "  ")
    assert release_gate.rules(page) != was
