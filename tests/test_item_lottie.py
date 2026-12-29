"""아이템별 Lottie of parts v2 (tools/pose_rig_lab/item_lottie.py): what of a drawing is whose, and a small release put
together again as an app does it, against the page's own drawing."""
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pytest

from test_viewer import CHROME, ROOT, run_server

sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
import item_lottie  # noqa: E402


def test_each_piece_goes_to_its_item_and_band():
    box = '<path fill="#123456" d="M{0} 50H{1}V60H{0}Z"/>'
    markup = "".join([
        '<g id="own-head">' + box.format(1, 2) + "</g>",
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
        {-1: 1, 30: 80, 0: 5, 10: 50, 20: 70, 40: 90, 1: 10, 3: 30, 15: 60, 2: 20, 4: 40}
    assert set(item_lottie.split(markup, ("shoes",), ())) == {2, 4}


def test_a_leg_lifted_in_front_of_the_body_lies_between_it_and_the_arms():
    """축하: the thigh under the shirt, the calf, the shoe and a wide hem on it (bottom006) over it and what is drawn on it."""
    box = '<path fill="#123456" d="M{0} 50H{1}V60H{0}Z"/>'
    order = ['id="own-legs"', 'data-shoe="R"', 'data-v2="torso"', 'data-v2="hem"', 'data-v2="calfL"', 'data-shoe="L"', 'data-v2="calfL"', 'data-v2="foreL"']
    markup = "".join(f"<g {of}>{box.format(10 * i + 10, 10 * i + 19)}</g>" for i, of in enumerate(order))
    got = item_lottie.split(markup, item_lottie.SLOTS, ())
    assert {band: [round(leaf["p"].bounds[0]) for leaf in leaves] for band, leaves in got.items()} == {1: [10], 2: [20], 10: [30, 40], 12: [50], 14: [60], 16: [70], 20: [80]}


def test_only_a_place_as_wide_as_it_is_seen_counts():
    a = np.zeros((1, 20, 20, 3), np.uint8)
    thin, wide = a.copy(), a.copy()
    thin[0, 5:7, :], wide[0, 5:8, 5:8] = 255, 255
    assert item_lottie.apart(a, thin) == 0 and item_lottie.apart(a, wide) == 1


def test_a_page_that_stops_on_the_way_is_asked_for_the_rest(monkeypatch):
    asked = []

    def lines(made, jobs):
        asked.append(jobs)
        yield jobs[0]
        if len(jobs) > 1:
            raise item_lottie.PageStopped("stopped")
    monkeypatch.setattr(item_lottie, "WORKERS", 1)
    monkeypatch.setattr(item_lottie, "page_lines", lines)
    with ThreadPoolExecutor(1) as pool:
        assert item_lottie.each(pool, [], [(j, ()) for j in "abc"], str.upper, lambda: None) == ["A", "B", "C"]
        assert asked == [["a", "b", "c"], ["b", "c"], ["c"]]

        def none(made, jobs):
            raise item_lottie.PageStopped("stopped")
            yield
        monkeypatch.setattr(item_lottie, "page_lines", none)
        with pytest.raises(item_lottie.PageStopped):  # (nothing came at all: it would stop for ever)
            item_lottie.each(pool, [], [("a", ())], str.upper, lambda: None)


@pytest.mark.skipif(not CHROME.exists() or not shutil.which("node"), reason="needs Chrome and node")
def test_a_release_put_together_draws_what_the_page_draws(tmp_path):
    """A skirt and trousers, a boot and a slipper: the two tucks of a top, the two shapes of the boot, the hem that lies otherwise on the slipper; and the folder's page plays it."""
    out = tmp_path / "item-lottie"
    items = ["top/top001", "bottom/bottom006", "bottom/bottom032", "shoes/shoes003", "shoes/shoes014"]
    ran = subprocess.run([sys.executable, "tools/pose_rig_lab/item_lottie.py", "--motions", "st_wave", "--out", str(out), "--items", *items, "--check", "4"],
                         cwd=ROOT, env={**os.environ, "AVATAR_CATALOG_DIR": str(ROOT / "tests" / "fixtures" / "catalog")}, capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    assert "off " not in ran.stdout
    release = json.loads((out / "release.json").read_text())
    kinds = {f"{i['slot']}/{i['item']}": [k["with"] for k in i["motions"]["st_wave"]] for i in release["items"]}
    assert kinds["head/sample"] == [None] and kinds["shoes/shoes003"] == [["bottom/bottom006"], ["bottom/bottom032"]]
    assert [k.get("shoes") for i in release["items"] if i["item"] == "bottom006" for k in i["motions"]["st_wave"]] == [["shoes/shoes003"], ["shoes/shoes014"]]
    files = [p for i in release["items"] for k in i["motions"]["st_wave"] for p in k["parts"]]
    assert all((out / p["file"]).stat().st_size == p["bytes"] for p in files)
    seen = subprocess.run(["node", str(Path(__file__).with_name("item_lottie_page.js")), str(out / "index.html")], capture_output=True, text=True)
    assert seen.returncode == 0, seen.stderr
    seen = json.loads(seen.stdout)
    assert seen["errors"] == [] and [n >= 5 for n in seen["parts"]] == [True, True]


@pytest.mark.skipif(not CHROME.exists() or not shutil.which("node"), reason="needs Chrome and node")
def test_the_release_tab_saves_it(tmp_path):
    env = {"AVATAR_PARTS": "v2", "AVATAR_OUTPUT_DIR": str(tmp_path / "output"), "AVATAR_USER_MOTIONS_DIR": str(tmp_path / "motions"),
           "AVATAR_RELEASE_ITEMS": "top/top001,bottom/bottom001,shoes/shoes001"}
    for url in run_server(tmp_path / "rigged", env):
        ran = subprocess.run(["node", str(Path(__file__).with_name("viewer_item_lottie.js")), url, "st_wave"], capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    said = json.loads(ran.stdout)
    assert said == {"groups": ["동작", "감정", "운동 · 춤"], "before": {"text": "내보내기", "disabled": True}, "after": {"text": "내보내기", "disabled": False},
                    "note": "아이템 3개의 Lottie를 모션 1개로 내보냈습니다", "errors": []}
    made, = (tmp_path / "output").glob("*/item-lottie/release.json")
    assert [i["item"] for i in json.loads(made.read_text())["items"]] == ["sample", "top001", "bottom001", "shoes001"]
