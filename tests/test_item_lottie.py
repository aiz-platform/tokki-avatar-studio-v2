"""아이템별 Lottie of parts v2 (tools/pose_rig_lab/item_lottie.py): what of a drawing is whose, and a small release put
together again as an app does it, against the page's own drawing."""
import json
import os
import shutil
import subprocess
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pytest

from studio_fixtures import CHROME, ROOT, run_server

sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
import item_lottie  # noqa: E402


def test_each_piece_goes_to_its_item_and_band():
    box = '<path fill="#123456" d="M{0} 50H{1}V60H{0}Z"/>'
    markup = "".join([
        '<g id="own-back">' + box.format(1, 2) + "</g>",
        '<g data-v2="upperL">' + box.format(5, 9) + "</g>",
        '<g id="own-legs">' + box.format(10, 19) + "</g>",
        '<g data-shoe="L">' + box.format(20, 29) + "</g>",
        '<g data-v2="thighR">' + box.format(30, 39) + "</g>",
        '<g data-shoe="R">' + box.format(40, 49) + "</g>",
        '<g data-v2="torso">' + box.format(50, 59) + "</g>",
        '<g id="own-tuck">' + box.format(60, 69) + "</g>",
        '<g data-v2="foreR">' + box.format(70, 79) + "</g>",
        '<g id="own-head">' + box.format(80, 89) + "</g>",
        '<g data-v2="foreL">' + box.format(90, 99) + "</g>"])
    got = item_lottie.split(markup, ("head", *item_lottie.SLOTS), ())
    assert {band: round(leaves[0]["p"].bounds[0]) for band, leaves in got.items()} == \
        {-1: 1, 300: 80, 0: 5, 100: 50, 200: 70, 4000: 90, 1: 10, 9: 30, 100.25: 60, 6: 20, 12: 40}
    assert set(item_lottie.split(markup, ("shoes",), ())) == {6, 12}


def test_a_one_piece_outfit_lies_under_the_head_or_over_it():
    box = '<path fill="#123456" d="M{0} 50H{1}V60H{0}Z"/>'
    draw = lambda *order: "".join(f"<g {of}>{box.format(10 * i + 10, 10 * i + 19)}</g>" for i, of in enumerate(order))
    bands = lambda markup, slot: {band: [round(leaf["p"].bounds[0]) for leaf in leaves] for band, leaves in item_lottie.split(markup, (slot,), ()).items()}
    robe = draw('id="own-back"', 'data-v2="torso"', 'id="own-head"', 'data-v2="foreL"')
    assert bands(robe, "setup") == {100: [20], 4000: [40]} and bands(robe, "head") == {-1: [10], 300: [30]}
    bowl = draw('id="own-back"', 'id="own-head"', 'data-v2="special"', 'id="own-head"')
    assert bands(bowl, "spitem") == {4000: [30]} and bands(bowl, "head") == {-1: [10], 300: [20], 5000: [40]}


def test_a_sock_goes_between_the_skin_the_trousers_and_the_shoe():
    """The bands of the others are the same with the sock and without it."""
    box = '<path fill="#123456" d="M{0} 50H{1}V60H{0}Z"/>'
    leg = lambda sd, *of: "".join([f'<g id="own-legs">{box.format(1, 9)}</g>', *of[:1], f'<g data-v2="thigh{sd}">{box.format(1, 9)}</g>'])
    shoe = lambda sd, sock="": f'{sock}<g data-shoe="{sd}"><g id="own-foot">{sock or box.format(1, 9)}</g>{box.format(1, 9)}</g>'
    long, sock = f'<g id="own-legs"><g id="own-sock">{box.format(1, 9)}</g></g>', f'<g id="own-sock">{box.format(1, 9)}</g>'
    slots = (*item_lottie.SLOTS, "socks")
    bare = item_lottie.split(leg("L") + leg("R") + shoe("L") + shoe("R"), slots, ())
    worn = item_lottie.split(leg("L", long) + leg("R", long) + shoe("L", sock) + shoe("R", sock), slots, ())
    assert list(bare) == [1, 3, 7, 9, 11, 12, 17, 18]
    assert list(worn) == [1, 2, 3, 7, 8, 9, 10, 11, 12, 16, 17, 18]
    assert {band for band in worn if item_lottie.slot_at(band) == "socks"} == {2, 8, 10, 16}
    # (a wide hem is drawn over the sock and under the shoe, bottom006)
    calf = lambda sd: f'<g data-v2="calf{sd}">{box.format(1, 9)}</g>'
    bare = item_lottie.split(leg("L") + leg("R") + calf("L") + shoe("L") + calf("R") + shoe("R"), slots, ())
    worn = item_lottie.split(leg("L") + leg("R") + sock + calf("L") + shoe("L") + sock + calf("R") + shoe("R"), slots, ())
    assert list(bare) == [1, 3, 7, 9, 11, 12, 15, 17, 18] and set(worn) - set(bare) == {8, 14}


def test_a_leg_lifted_in_front_of_the_body_lies_between_it_and_the_arms():
    """축하: the thigh under the shirt, the calf, the shoe and a wide hem on it (bottom006) over it and what is drawn on it."""
    box = '<path fill="#123456" d="M{0} 50H{1}V60H{0}Z"/>'
    order = ['id="own-legs"', 'data-shoe="R"', 'data-v2="torso"', 'data-v2="hem"', 'data-v2="calfL"', 'data-shoe="L"', 'data-v2="calfL"', 'data-v2="foreL"']
    markup = "".join(f"<g {of}>{box.format(10 * i + 10, 10 * i + 19)}</g>" for i, of in enumerate(order))
    got = item_lottie.split(markup, item_lottie.SLOTS, ())
    assert {band: [round(leaf["p"].bounds[0]) for leaf in leaves] for band, leaves in got.items()} == {1: [10], 6: [20], 100: [30, 40], 109: [50], 112: [60], 115: [70], 200: [80]}


@pytest.mark.skipif(not CHROME.exists() or not shutil.which("node"), reason="needs Chrome and node")
def test_two_items_are_tried_at_the_rest_and_in_each_order_of_any_trousers():
    """The arms swing all through a walk: what a hand holds shows at its first and last frame alone, before a toilet with no hands.
    And a leg lifted in bottom034 lies under its shoe for a moment in which it does not in bottom008: tried past it, the leg lay over the shoe's top."""
    with ProcessPoolExecutor(2) as pool:
        some = item_lottie.samples_of(pool, (), 104, [("top/top001", f"bottom/bottom{n}", "shoes/shoes001", "walk_left", 0) for n in ("008", "034")])
    assert some[0] == 0 and 66 in some


def test_what_is_on_the_head_keeps_the_catalog_s_order():
    """A hat's file holds the hat alone, between the hair and the raised arm; confetti lies on the body, behind it or over."""
    box = '<path fill="#123456" d="M{0} 50H{1}V60H{0}Z"/>'
    order = ["own-worn~faceexpression~f1-01~-1", "own-worn~hair~h1.a~0", "body", "own-worn~faceexpression~f1-01~torso", "own-worn~hair~h1.a~540", "own-worn~headwear~w1~675", "own-worn~faceexpression~f1-01~720"]
    markup = "".join(f'<g {"data-v2" if of == "body" else "id"}="{"torso" if of == "body" else of}">{box.format(10 * i + 10, 10 * i + 19)}</g>' for i, of in enumerate(order))
    got = item_lottie.split_worn(markup, ())
    bands = lambda name: {band: round(leaves[0]["p"].bounds[0]) for band, leaves in got[name].items()}
    assert list(item_lottie.split(markup, ("top",), ())) == [100]
    assert bands("w1") == {1675: 60} and bands("h1.a") == {-1000: 20, 1540: 50}
    assert bands("f1-01") == {-1001: 10, 103: 40, 1720: 70}


def test_what_is_in_a_hand_lies_by_its_arm():
    box = '<path d="M{0} 0H{1}V9H{0}Z" fill="#000000"/>'
    piece = lambda i, of: f'<g {"id" if of.startswith("own") else "data-v2"}="{of}">{box.format(10 * i + 10, 10 * i + 19)}</g>'
    grip, glove = "own-worn~bddeco~wand~grip120", "own-worn~bddeco~wand~hand870"
    order = ["own-worn~bditem~wings~back90", "upperL", grip, "foreL", glove, "torso", "own-worn~bddeco~sash~torso", "upperR", "foreR", glove, "own-head", "foreR", glove]
    markup = "".join(piece(i, of) for i, of in enumerate(order))
    bands = lambda whole: {name: {band: [round(leaf["p"].bounds[0]) for leaf in leaves] for band, leaves in of.items()} for name, of in item_lottie.split_worn(markup, (), whole).items()}
    assert bands(False) == {"wings": {-1910: [10]}, "wand": {-0.219975: [30], 0.217525: [50], 200.8701: [100], 4000.8701: [130]}, "sash": {102: [70]}}
    assert bands(True) == bands(False)  # (a one-piece outfit's arms are apart from its body for this)
    assert set(item_lottie.split(markup, ("setup",), ())) == {0, 100, 200, 4000}
    markup = piece(0, "torso") + piece(1, "own-tuck") + piece(2, "own-worn~bddeco~sash~torso")  # (a skirt's waist over the top, a sash over both)
    (tuck,), (sash,) = item_lottie.split(markup, ("bottom",), ()), bands(False)["sash"]
    assert 100 < tuck < sash
    late = lambda *of: '<g id="own-late">' + "".join(of) + "</g>"  # (hands put together: the right forearm over the left's glove)
    markup = piece(0, "torso") + piece(1, "foreL") + piece(2, glove) + late(piece(3, "foreR"), piece(4, glove))
    assert bands(False) == bands(True) == {"wand": {200.8701: [30], 250.8701: [50]}}
    assert [set(item_lottie.split(markup, (slot,), ())) for slot in ("top", "setup")] == [{100, 200, 250}] * 2
    markup = piece(0, "foreL") + piece(1, glove) + piece(2, "own-upper") + late(piece(3, "foreR"), piece(4, glove)) + piece(5, "own-upper") + piece(6, "torso")
    assert bands(False) == bands(True) == {"wand": {0.217525: [20], 0.717525: [50]}}  # (hands behind the back: the upper arms over what is in them)
    assert [[str(band) for band in item_lottie.split(markup, (slot,), ())] for slot in ("top", "setup")] == [["0", "0.25", "0.5", "0.75", "100"]] * 2  # (as the files are named)
    markup = piece(0, "torso") + piece(1, "foreL") + piece(2, glove) + piece(3, "own-head") + f'<g opacity="0.4">{piece(4, "foreL")}{piece(5, glove)}</g>'
    assert {band: [leaf["op"] for leaf in of] for band, of in item_lottie.split_worn(markup, ())["wand"].items()} == {200.8701: [1], 4000.8701: [1]}  # (no hand through it as it comes in front)


def test_the_bowl_of_noodles_plays_round_by_itself(tmp_path):
    """spitem004, the designer's own motion: behind the head (over the back hair) and before it, its first drawing its last too."""
    (key, loop), = item_lottie.loops().items()
    assert (key, loop["frames"], len(loop["back"]), len(loop["front"])) == ("spitem/spitem004", 100, 4, 6)
    parts = item_lottie.write_loop(key, loop, tmp_path, ())
    assert [(p["band"], p["loop"], p["file"]) for p in parts] == [(b, 100, f"lottie/loop/spitem004.{b}.lottie") for b in (-955, 4000)]
    made = item_lottie.opened(tmp_path / "data" / "loop" / "spitem004.js")
    assert [data["op"] for _, data in made] == [100, 100]
    for _, data in made:
        first, later, last = item_lottie.drawn(data, [0, 50, 100])
        assert item_lottie.apart(first[None], last[None]) == 0 < item_lottie.apart(first[None], later[None])


def test_a_sock_of_another_leg_is_not_shared_though_it_looks_the_same():
    sock = '<g id="own-sock"><path fill="#123456" d="M50 200H80V230H50Z"/></g>'
    leg = '<g id="own-legs"><path fill="#F39F8D" d="M50 180H80V230H50Z"/></g>'
    shoe = '<g data-shoe="L"><path fill="#222222" d="M10 230H40V240H10Z"/></g>'
    worn = lambda *drawing: item_lottie.pieces(json.dumps(["".join(drawing)]), (), ("top", "bottom", "socks"))  # (as build compares them: the shoe left out)
    one, same, other = worn(shoe, leg, sock), worn(shoe, leg, sock), worn(leg, sock, shoe)
    bands = [{band for band in json.loads(zlib.decompress(p))[0] if item_lottie.slot_at(json.loads(band)) == "socks"} for p in (one, other)]
    assert bands[0] != bands[1]  # (the first's sock, worn with the other's shoe, would lie over it)
    assert item_lottie.alike("socks", [("a", one), ("b", same), ("c", other)]) == [["a", "b"], ["c"]]


def test_only_a_place_as_wide_as_it_is_seen_counts():
    a = np.zeros((1, 20, 20, 3), np.uint8)
    thin, wide = a.copy(), a.copy()
    thin[0, 5:7, :], wide[0, 5:8, 5:8] = 255, 255
    assert item_lottie.apart(a, thin) == 0 and item_lottie.apart(a, wide) == 1


def test_a_page_that_stops_on_the_way_is_asked_for_the_rest(monkeypatch):
    asked = []

    def lines(made, jobs, avatars):
        asked.append(jobs)
        yield jobs[0]
        if len(jobs) > 1:
            raise item_lottie.PageStopped("stopped")
    monkeypatch.setattr(item_lottie, "WORKERS", 1)
    monkeypatch.setattr(item_lottie, "page_lines", lines)
    with ThreadPoolExecutor(1) as pool:
        assert item_lottie.each(pool, [], [(j, ()) for j in "abc"], str.upper, lambda: None) == ["A", "B", "C"]
        assert asked == [["a", "b", "c"], ["b", "c"], ["c"]]

        def none(made, jobs, avatars):
            raise item_lottie.PageStopped("stopped")
            yield
        monkeypatch.setattr(item_lottie, "page_lines", none)
        with pytest.raises(item_lottie.PageStopped):  # (nothing came at all: it would stop for ever)
            item_lottie.each(pool, [], [("a", ())], str.upper, lambda: None)


@pytest.mark.skipif(not CHROME.exists() or not shutil.which("node"), reason="needs Chrome and node")
def test_a_release_put_together_draws_what_the_page_draws(tmp_path):
    """A skirt and trousers, a boot and a slipper: the two tucks of a top, the two shapes of the boot, the hem that lies otherwise on the slipper; and the folder's page plays it."""
    out = tmp_path / "item-lottie"
    items = ["top/top001", "bottom/bottom006", "bottom/bottom032", "shoes/shoes003", "shoes/shoes014", "setup/setup001", "setup/setup034", "spitem/spitem001", "spitem/spitem004",
             "socks/socks007", "base/face001", "faceexpression/faceexpression001-01", "hair/hair001", "headwear/headwear001", "headwear/headwear002"]
    ran = subprocess.run([sys.executable, "tools/pose_rig_lab/item_lottie.py", "--motions", "auto_celebrate", "--out", str(out), "--items", *items, "--check", "4"],
                         cwd=ROOT, env={**os.environ, "AVATAR_CATALOG_DIR": str(ROOT / "tests" / "fixtures" / "catalog")}, capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    assert "off " not in ran.stdout
    release = json.loads((out / "release.json").read_text())
    kinds = {f"{i['slot']}/{i['item']}": [k["with"] for k in i["motions"]["auto_celebrate"]] for i in release["items"]}
    assert kinds["setup/setup034"] == kinds["spitem/spitem001"] == kinds["spitem/spitem004"] == [None]
    assert [k for k in kinds["head/sample"] if "setup/setup034" in k][0] != [k for k in kinds["head/sample"] if "bottom/bottom006" in k][0]  # (a robe leans less)
    assert kinds["shoes/shoes003"] == [["bottom/bottom006"], ["bottom/bottom032"]]
    assert [k.get("shoes") for i in release["items"] if i["item"] == "bottom006" for k in i["motions"]["auto_celebrate"]] == [["shoes/shoes003"], ["shoes/shoes014"], ["none"]]  # (none: socks alone, which lie between other legs of it than a boot does)
    assert [k["alone"] for i in release["items"] if (i["slot"], i["item"]) == ("socks", "none") for k in i["motions"]["auto_celebrate"] if k["parts"]] and "colour" not in next(i for i in release["items"] if i["item"] == "none")
    assert {i["item"]: i["covers"] for i in release["items"] if i["slot"] == "headwear"} == {"headwear001": ["front_hair"], "headwear002": ["front_hair", "back_hair"]}
    assert all({p["band"] for k in i["motions"]["auto_celebrate"] for p in k["parts"]} == {1675 if i["item"] == "headwear001" else 1630} for i in release["items"] if i["slot"] == "headwear")
    files = [p for i in release["items"] for k in i["motions"]["auto_celebrate"] for p in k["parts"]]
    assert all((out / p["file"]).stat().st_size == p["bytes"] for p in files)
    seen = subprocess.run(["node", str(Path(__file__).with_name("item_lottie_page.js")), str(out / "index.html")], capture_output=True, text=True)
    assert seen.returncode == 0, seen.stderr
    seen = json.loads(seen.stdout)
    assert seen["errors"] == [] and [n >= 5 for n in seen["parts"]] == [True, True] and seen["bare"]


@pytest.mark.skipif(not CHROME.exists() or not shutil.which("node"), reason="needs Chrome and node")
@pytest.mark.parametrize("kind", ["lottie", "data"])
def test_the_release_tab_saves_it(tmp_path, kind):
    env = {"AVATAR_OUTPUT_DIR": str(tmp_path / "output"), "AVATAR_USER_MOTIONS_DIR": str(tmp_path / "motions"),
           "AVATAR_RELEASE_ITEMS": "top/top001,bottom/bottom001,shoes/shoes001"}
    for url in run_server(tmp_path / "rigged", env):
        ran = subprocess.run(["node", str(Path(__file__).with_name("viewer_item_lottie.js")), url, "st_wave", kind], capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    said = json.loads(ran.stdout)
    note = said.pop("note")
    assert said == {"groups": ["동작", "감정"], "picture": True, "before": {"text": "내보내기 ▾", "disabled": True}, "after": {"text": "내보내기 ▾", "disabled": False}, "errors": []}
    if kind == "data":  # (what the engine reads: every outfit, this motion alone)
        kit, = (tmp_path / "output").glob("*/item-data/kit.json")
        items = json.loads((kit.parent / "index.json").read_text())
        assert note == f"아이템 {len(items)}개의 데이터를 모션 1개로 내보냈습니다" and "top/top001" in items
        assert list(json.loads(kit.read_text())["motions"]) == ["st_wave"] and all((kit.parent / "items" / f"{i}.json").exists() for i in items)
        return
    assert note == "아이템 3개의 Lottie를 모션 1개로 내보냈습니다"
    made, = (tmp_path / "output").glob("*/item-lottie/release.json")
    assert [i["item"] for i in json.loads(made.read_text())["items"]] == ["sample", "top001", "bottom001", "shoes001", "none"]
