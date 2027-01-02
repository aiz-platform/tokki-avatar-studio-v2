"""점검하고 고치기 (pipeline/draft_mend.py, studio_server.run_words_mend): what the checks found in a 시안 told to Claude, and only a version that is better kept."""
import base64
import json
import shutil
import sys
from pathlib import Path

import draft_mend
import outfit_drafts as od
import pytest
import worn_check

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import studio_server  # noqa: E402

GAP = {"kind": "입은 틈", "pose": "대기", "at": [59, 122], "size": .5, "when": ""}
EYE = {"kind": "눈을 가림", "pose": "대기", "at": [78, 103], "size": .6, "when": ""}


@pytest.fixture
def drafts(tmp_path, monkeypatch):
    monkeypatch.setenv("AVATAR_OUTFIT_DRAFTS_DIR", str(tmp_path))
    od._going.clear()
    yield tmp_path
    od._going.clear()


def put(drafts, key, found, checked=worn_check.VERSION):
    shutil.copytree(od.GIVEN / key, drafts / key, ignore=shutil.ignore_patterns("v[2-9]"))  # (its first version alone: the next is the one mended)
    at = drafts / key / "v1"
    (at / "found.json").write_text(json.dumps(found))
    (at / "checked.json").write_text(json.dumps({"worn": checked}))


def mended(monkeypatch, key, rounds):
    """run_words_mend with each round's check finding those (None: it cannot be worn)."""
    import words_make
    asked, rounds = [], iter(rounds)
    was, layers = od.recipe(key, 1)
    was = {k: x for k, x in was.items() if k not in ("fixes", "request", "from")}

    def drawn(request, keys, refs, was_, layers_, progress, note):
        asked.append((request, note, refs))
        return {"hairs": [{"recipe": was, "fixes": [], "layers": layers}], "usage": {"costUsd": .1}, "mode": "fake"}

    def made(k, v, progress):
        at, found = od._dir(k) / f"v{v}", next(rounds)
        od._going.discard((k, v))
        if found is None:
            raise RuntimeError("입히지 못했습니다")
        (at / "found.json").write_text(json.dumps(found))
        (at / "checked.json").write_text(json.dumps({"worn": worn_check.VERSION}))
    monkeypatch.setattr(words_make, "make", drawn)
    monkeypatch.setattr(od, "make", made)
    monkeypatch.setattr(studio_server, "new_job", lambda *a, **k: pytest.fail("checked here, not by another job"))
    studio_server.create_inputs["m"] = studio_server.clean_mend_request({"key": key, "v": 1})
    job = {"id": "m"}
    return studio_server.run_words_mend(job, lambda *a: None), asked, job


@pytest.mark.parametrize("rounds,best,count,versions", [
    ([[]], 2, 0, [1, 2]),          # mended at once: not asked again
    ([[GAP], []], 2, 0, [1, 2]),   # the first no better, taken away; the second is
    ([[GAP], [GAP]], 1, 1, [1]),   # never better: as it was
    ([[EYE], [EYE]], 1, 1, [1]),   # another fault in its place is no better
    ([None, []], 2, 0, [1, 2]),    # one that cannot be worn
])
def test_only_a_better_version_is_kept(drafts, monkeypatch, rounds, best, count, versions):
    put(drafts, "headwear905", [GAP])
    got, asked, job = mended(monkeypatch, "headwear905", rounds)
    one = od.read("headwear905", got["v"])
    assert (got["v"], got["was"], got["had"], got["count"], one["versions"]) == (best, 1, 1, count, versions)
    assert len(asked) == got["tried"] == len(rounds) and got["changed"] == 0
    assert job["usage"]["costUsd"] == pytest.approx(.1 * len(rounds))
    request, note, pictures = asked[0]
    assert request.startswith("점검에서 나온 볼 곳 1개 고치기") and "about (59, 122), size 0.5" in note and len(pictures) == 1
    assert base64.b64decode(pictures[0]["data"])[:4] == b"\x89PNG"


def test_what_was_said_fine_stays_so_and_is_not_told(drafts, monkeypatch):
    other = {**EYE, "pose": "축하 · 만세@40"}
    put(drafts, "headwear905", [GAP, other])
    od.note({"key": "headwear905", "v": 1, "pose": other["pose"], "with": "", "ok": True})
    got, asked, _ = mended(monkeypatch, "headwear905", [[other]])
    assert (got["v"], got["count"]) == (2, 0) and "covers an eye" not in asked[0][1]


def test_what_cannot_be_mended_is_refused(drafts):
    put(drafts, "headwear905", [])
    for body, why in (({"key": "headwear905", "v": 1}, "볼 곳이 없"), ({"key": "headwear905", "v": 7}, "버전이 없"), ({"key": "none", "v": 1}, "종류"), (None, "종류")):
        with pytest.raises(ValueError, match=why):
            studio_server.clean_mend_request(body)
    put(drafts, "headwear904", [GAP], checked=0)
    with pytest.raises(ValueError, match="점검이 끝난"):
        studio_server.clean_mend_request({"key": "headwear904", "v": 1})


def test_a_wide_brim_is_for_the_designer_to_judge(drafts):
    """Mended by itself, a wizard's hat lost its brim (2027-01-02)."""
    put(drafts, "headwear902", [{"kind": "모자가 기준보다 넓음", "pose": "축하 · 만세@40", "at": [100, 70], "value": 2}])
    one = od.read("headwear902")
    assert (one["count"], one["mend"]) == (1, 0)
    with pytest.raises(ValueError, match="볼 곳이 없"):
        studio_server.clean_mend_request({"key": "headwear902", "v": 1})


def test_the_first_version_is_never_dropped(drafts):
    put(drafts, "headwear905", [])
    with pytest.raises(ValueError):
        od.drop("headwear905", 1)
    assert od.read("headwear905")["versions"] == [1]


def test_a_place_in_a_pose_is_drawn_by_the_page(drafts):
    put(drafts, "top901", [{"kind": "꺾임", "pose": "동작02", "at": [100, 170], "off": 1.2, "bottom": "bottom/bottom001"}])
    _, note, pictures = draft_mend.told("top901", 1, draft_mend.left(od.read("top901", 1)))
    assert "off 1.2" in note and base64.b64decode(pictures[0]["data"])[:4] == b"\x89PNG"


def test_another_design_is_no_better_however_clean(drafts, monkeypatch):
    put(drafts, "headwear905", [GAP])
    monkeypatch.setattr(draft_mend, "changed", lambda *a: .41)
    got, asked, _ = mended(monkeypatch, "headwear905", [[], []])
    assert (got["v"], got["count"], got["tried"]) == (1, 1, 2)
    assert "thrown away" not in asked[0][1] and "changed 41% of the drawing" in asked[1][1]


def test_how_much_changed():
    def svg(d):
        return {"hat": f'<svg width="200" height="280" viewBox="0 0 200 280" xmlns="http://www.w3.org/2000/svg"><path d="{d}"/></svg>'}
    whole, half = svg("M0 0H100V100H0Z"), svg("M0 0H50V100H0Z")
    assert draft_mend.changed(whole, half) == pytest.approx(.47, abs=.01)  # (50 of 100, the 3 near the edge aside)
    assert draft_mend.changed(svg("M50 50H100V58H50Z"), svg("M50 52H100V60H50Z")) == 0  # (only moved)
