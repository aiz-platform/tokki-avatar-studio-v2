"""The effects of a motion made by words (pipeline/motion_effects.py): held to their form, kept through a change and as picked in the
연출안, drawn by the page, in a Lottie, and the hair in the wind."""
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "pipeline")]
import motion_effects  # noqa: E402
import motion_v2  # noqa: E402
from studio_fixtures import lottie_web_frames, server  # noqa: E402,F401

LEAF = {"name": "leaf", "kind": "draw", "layer": "front", "on": "stage", "shapes": [{"d": "m0 0h5v5z", "color": "#7dbb6a", "width": 0}], "pivot": [2, 2],
        "tracks": [{"channel": "x", "keys": [{"f": 0, "v": 999}, {"f": 90, "v": -10}]}], "scatter": []}
MOTION = {"label": "x", "about": "", "cannot": "", "frames": 60, "face": "", "over": "", "tracks": []}


def test_effects_are_held_to_their_form_and_a_bad_one_does_not_lose_the_motion():
    bits = motion_v2.fake_effect("#FF4D6D")
    fixes = []
    got = motion_effects.clean([LEAF, {**LEAF, "name": "leaf_2", "shapes": []}, bits, {**bits, "name": "more", "scatter": [{**bits["scatter"][0], "count": 900, "gone": 999}]},
                                {**LEAF, "name": "<b>"}, {**LEAF, "name": "bad", "shapes": [{"d": "M0 0A1 1", "color": "#000000", "width": 0}]},
                                {**LEAF, "name": "url", "shapes": [{"d": "M0 0L1 1", "color": "url(#x)", "width": 0}]}, "x"], 60, fixes)
    assert [e["name"] for e in got] == ["leaf", "leaf_2", "bits", "more"] and fixes == ["읽지 못했거나 너무 많은 효과 4개를 뺌"]
    assert got[0]["shapes"] == got[1]["shapes"] == [{"d": "M0 0L5 0L5 5Z", "color": "#7DBB6A", "width": 0}] and got[0]["tracks"] == {"x": [[0, 300], [60, -10]]}
    assert got[3]["scatter"]["count"] == 30 and got[3]["scatter"]["gone"] == 60  # (60 bits together)
    assert motion_effects.clean(got, 60) == got  # (what is kept reads back the same)
    motion = motion_v2.clean_motion({**MOTION, "effects": [LEAF]})[0]
    assert motion["effects"] and motion_v2.clean_motion(motion) == (motion, []) and motion_v2.own_face(motion)
    assert "effects" not in motion_v2.clean_motion({**MOTION, "face": "smile", "effects": []})[0]


@pytest.mark.parametrize("d", ["", "L0 0", "M0", "M0 0L1", "M0 0A1 1 0 0 0 1 1", "M0 0\"/><script>", "M0 0L1e9 0", None, "M0 0Z5 5"])
def test_only_plain_paths_are_read(d):
    with pytest.raises(ValueError):
        motion_effects.path(d)


def test_what_is_only_named_is_kept_and_what_was_picked_is_made():
    was = motion_v2.clean_motion({**MOTION, "effects": [LEAF, {**LEAF, "name": "cloud"}]})[0]
    names = lambda m: [e["name"] for e in m["effects"]]  # noqa: E731
    twice = motion_v2.with_effects({"frames": 120, "keep": ["leaf"], "effects": []}, was, None)
    assert names(twice) == ["leaf"] and twice["effects"][0]["tracks"]["x"][-1][0] == 120
    assert names(motion_v2.with_effects({"frames": 60}, was, None)) == ["leaf", "cloud"]
    plan = motion_v2.clean_plan({**motion_v2.fake_plan("색종이", None)})
    item = next(x for x in plan["items"] if x["kind"] == "effect")
    item["picked"] = 1
    answer = lambda: {"frames": 60, "keep": [], "effects": [{**motion_v2.fake_effect("#000000"), "scatter": [{**motion_v2.fake_effect("#000000")["scatter"][0], "start": 20}]}, LEAF]}  # noqa: E731
    made = motion_v2.clean_motion({**MOTION, **motion_v2.with_effects(answer(), None, plan)})[0]["effects"]
    assert [(e["name"], e["shapes"][0]["color"], e["scatter"]["start"]) for e in made] == [("bits", "#FFD23F", 20)]  # (as picked, its time the answer's)
    assert "with their shapes []" in motion_v2.plan_text(plan, False)
    item["comment"] = "별로"
    assert names(motion_v2.with_effects(answer(), None, plan)) == ["bits", "leaf"]  # (something said against it: the answer's)
    assert motion_v2.clean_plan(json.loads(json.dumps(plan))) == plan
    look = motion_effects.clean([LEAF, {**LEAF, "name": "leaf_2", "shapes": [{**LEAF["shapes"][0], "color": "#111111"}]}], 60)
    made = motion_effects.as_picked([{**LEAF, "name": "leaf_2", "shapes": []}, {**LEAF, "name": "leaf_3"}], look)
    assert [(e["name"], e["shapes"][0]["color"]) for e in made] == [("leaf", "#7DBB6A"), ("leaf_3", "#7DBB6A"), ("leaf_2", "#111111")]  # (each picture its own)


def test_the_wind_takes_the_hair_its_way_and_lets_it_rest():
    import catalog_rig
    import parts_v2_avatar
    from catalog_rig import Catalog
    catalog, motions = Catalog(), catalog_rig.all_motions()
    box, rigs = catalog_rig.reference_head_box(catalog), {}

    def hair(way):
        made = motion_v2.clean_face({"face": "", "frames": 60, "tracks": {"wind": [[0, 0], [20, way], [40, way], [60, 0]]}})
        motion = parts_v2_avatar.made_face(made, motions)
        layers = parts_v2_avatar.avatar(catalog, {"hair": "hair017"}, motion, box, rigs, parts_v2_avatar.made_wind(made, motion.frames))["layers"]
        at = lambda f: re.findall(r"-?\d+\.?\d*", " ".join(v["u"][v["k"][f]] for l in layers if l["slot"] == "hair" for v in l["values"]))  # noqa: E731
        return [np.array(at(f), float) for f in (0, 30, 60)]
    left, right = hair(-1), hair(1)
    assert np.allclose(left[0], left[2]) and np.allclose(left[0], right[0])
    assert (left[1] - left[0]).min() < -5 and (right[1] - right[0]).max() > 5


def test_the_page_draws_them_and_the_plan_shows_them(server, tmp_path):  # noqa: F811
    done = subprocess.run(["node", str(ROOT / "tests" / "viewer_effects.js"), f"{server.base}/rig_test/index.html?view=motions"], capture_output=True, text=True, cwd=ROOT, timeout=120)
    assert done.returncode == 0, done.stderr
    got = json.loads(done.stdout)
    assert got["errors"] == [] and got["ends"] == [0, 0] and got["mid"] == 42 and got["same"] and got["bodyOnly"], got
    assert got["line"] == [[150, 100], [150, 50]] and got["wide"] == [True] * 3 and got["beside"] == 0 and got["cloud"], got
    assert got["told"] == 3 and got["parts"] == "헤어 · 효과", got
    assert got["picked"] == "true" and got["made"] == [["bits", "#FFD23F"]], got
    assert got["saved"] == [[["bits", "#FFD23F"]], True], got
    # Lottie 내보내기 draws the same
    import io
    import parts_v2_lottie
    import resvg_py
    from PIL import Image
    bare = [re.sub(r'<g data-v2="effect-[^>]*>(<path[^>]*/>)*</g>', "", s) for s in got["frames"]]
    apart = {}
    for frames, name, f in ((frames, name, f) for name, frames in (("bare", bare), ("effects", got["frames"])) for f in (20, 40)):
        out = tmp_path / f"{name}{f}"
        out.mkdir()
        lottie_web_frames(parts_v2_lottie.build(frames, name), [f], out)
        b, drawn = Image.open(next(out.glob("*.png"))).convert("RGBA"), re.sub(r'<path[^>]*fill="#616161"/>', "", frames[f], count=1)  # (a Lottie has no backdrop)
        a = Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 280" width="{b.width}" height="{b.height}">{drawn}</svg>')))).convert("RGBA")
        off = [np.asarray(Image.alpha_composite(Image.new("RGBA", x.size, "white"), x).convert("RGB")).astype(int) for x in (a, b)]
        apart[name, f] = (np.abs(off[0] - off[1]).max(2) > 60).mean()
    assert all(apart["effects", f] - apart["bare", f] < 0.002 for f in (20, 40)), apart  # (the figure's own edges aside)
