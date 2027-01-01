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
import studio_server  # noqa: E402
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
    assert motion["effects"] and motion_v2.clean_motion(motion) == (motion, [])
    assert "effects" not in motion_v2.clean_motion({**MOTION, "face": "smile", "effects": []})[0]


def test_what_is_alive_and_what_keeps_coming():
    flame, embers = motion_v2.FAKE_FIRE
    got = motion_effects.clean([flame, embers, {**embers, "name": "smoke", "stream": [{**embers["stream"][0], "rate": 900, "life": 60, "stop": 999}]}, {**flame, "name": "stiff", "bend": []},
                                {**embers, "name": "none", "stream": []}], 60)
    assert [e["name"] for e in got] == ["flame", "embers", "smoke", "stiff"] and [e["label"] for e in got[:2]] == ["불길", "불티"]
    assert got[0]["bend"]["lick"] == 0.6 and "bend" not in got[3] and got[2]["stream"]["rate"] == 30 and got[2]["stream"]["stop"] == 60  # (60 seen at once)
    assert motion_effects.clean(got, 60) == got
    assert motion_effects.stretched(got, 2)[1]["stream"]["stop"] == 100 and motion_effects.stretched(got, 2)[1]["stream"]["life"] == 24
    assert [motion_effects.ahead([e]) for e in got] == [True] * 4 and not motion_effects.ahead(motion_effects.clean([LEAF, motion_v2.fake_effect("#FF4D6D")], 60)) and not motion_effects.ahead(None)
    assert motion_v2.clean_plan({**motion_v2.fake_plan("불길", None), "cannot": '""'})["cannot"] == ""
    made = motion_effects.as_picked([{**flame, "shapes": [], "bend": [{**flame["bend"][0], "sway": 20}]}, {**embers, "shapes": []}], got[:2])
    assert made[0]["shapes"] == got[0]["shapes"] and motion_effects.clean(made, 60)[0]["bend"]["sway"] == 20 and made[1]["label"] == "불티"


def test_light_and_what_it_goes_with():
    flame, embers = motion_v2.FAKE_FIRE
    was = {k: v for k, v in embers["stream"][0].items() if k != "stay"}
    got = motion_effects.clean([{**flame, "on": "eyeL", "lit": True}, {**embers, "on": "handR", "lit": "yes", "stream": [{**was, "stay": 7}]}, {**embers, "name": "old", "on": "foot", "stream": [was]}], 60)
    assert [(e["on"], e.get("lit")) for e in got] == [("eyeL", True), ("handR", None), ("stage", None)] and [e["stream"]["stay"] for e in got[1:]] == [1, 0]
    assert motion_effects.clean(got, 60) == got
    leaf = motion_effects.clean([LEAF], 60)[0]
    assert [motion_effects.ahead([{**leaf, **x}]) for x in ({}, {"on": "head"}, {"on": "mouth"}, {"lit": True})] == [False, False, True, True]


def test_a_face_tells_where_its_eyes_are():
    import catalog_rig
    import parts_v2_avatar
    from catalog_scene import Catalog
    catalog, rigs = Catalog(), {}
    box = catalog_rig.reference_head_box(catalog)
    for item, spots in (("faceexpression001-01", [[212.55, 280.68], [275.2, 280.68], [268.5, 325]]), ("faceexpression002-01", None)):
        rigs[("faceexpression", item)] = catalog_rig.item_rig(catalog, "faceexpression", item, box, parts_v2_avatar.WORK)[:2]
        left, right, mouth = parts_v2_avatar.spots(catalog, {"faceexpression": item}, box, rigs)
        assert left[0] < mouth[0] and 50 < right[0] - left[0] < 75 and mouth[1] > left[1] + 30, item
        assert spots is None or all(abs(a - b) < 1 for p, q in zip((left, right, mouth), spots) for a, b in zip(p, q)), (left, right, mouth)  # (page.html FACE_SPOTS)
    assert parts_v2_avatar.spots(catalog, {}, box, rigs) is None


def test_a_gradient_is_held_to_its_form():
    curtain = motion_v2.FAKE_AURORA[0]
    shape, stop = curtain["shapes"][0], {"at": 0.5, "color": "#112233", "opacity": 1}
    shaded = lambda **more: motion_effects.clean([{**curtain, "shapes": [{**shape, **more}]}], 60)[0]["shapes"][0].get("shade")  # noqa: E731
    kind = lambda stops, **more: [{"kind": "linear", "dir": 0, "stops": stops, **more}]  # noqa: E731
    got = motion_effects.clean(motion_v2.FAKE_AURORA, 60)
    assert [e["shapes"][0]["shade"]["stops"][0] for e in got] == [[0, "#2EE6A8", 0], [0, "#FFE9A8", 0.9]] and motion_effects.clean(got, 60) == got
    assert motion_effects.ahead(got[:1]) and motion_effects.as_picked([{**curtain, "shapes": []}], got[:1])[0]["shapes"] == got[0]["shapes"]
    assert shaded(shade=kind([{**stop, "at": 9}, {**stop, "at": -1, "opacity": 7}] * 4, dir=9999)) == {"kind": "linear", "dir": 360, "stops": [[0, "#112233", 1]] * 4}
    # none but its form: the shape keeps its plain colour
    for bad in ([], "x", kind([stop]), kind([stop, {**stop, "color": "url(#x)"}]), kind([stop, {**stop, "color": '"/><script>'}]), kind([stop, {**stop, "at": "0"}]), kind("x"), kind([stop, stop], kind="conic")):
        assert shaded(shade=bad) is None, bad
    assert shaded(shade=kind([stop, stop]), width=3) is None  # (a line)


def test_a_version_is_mended_by_its_look(monkeypatch):
    import ai_client
    import local_settings
    told = {}
    picture = {"mediaType": "image/png", "data": "iVBORw0KGgo="}
    motion = motion_v2.clean_motion({**MOTION, "effects": motion_v2.FAKE_FIRE})[0]
    monkeypatch.setattr(local_settings, "mode", lambda: "api")
    monkeypatch.setattr(ai_client, "_ask_api", lambda system, blocks, model, effort, schema, *more: told.update(blocks=blocks, schema=schema) or (
        {**MOTION, "keep": ["flame"], "effects": [], "mended": ["불을 키웠습니다", 3, " "]}, {}))
    inputs = motion_v2.clean_request({"request": "불길", "previous": motion, "drawn": picture})
    got = motion_v2.ask(inputs["request"], inputs["previous"], drawn=inputs["drawn"])
    assert got["mended"] == ["불을 키웠습니다"] and [e["name"] for e in got["motion"]["effects"]] == ["flame"] and "mended" not in got["motion"]
    assert [b["type"] for b in told["blocks"]] == ["text", "image", "text"] and "@이미지1 shows it as drawn" in told["blocks"][2]["text"] and "mended" in told["schema"]["required"]
    assert "drawn" not in motion_v2.clean_request({"request": "불길"})
    for bad in ({"request": "불길", "drawn": picture}, {"request": "불길", "previous": motion, "drawn": {}}, {"request": "불길", "previous": motion, "drawn": "x"}):
        with pytest.raises(ValueError):
            motion_v2.clean_request(bad)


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


def test_the_page_draws_them_and_the_plan_shows_them(server, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(studio_server, "OUTPUT_DIR", tmp_path / "output")
    done = subprocess.run(["node", str(ROOT / "tests" / "viewer_effects.js"), f"{server.base}/rig_test/index.html?view=motions"], capture_output=True, text=True, cwd=ROOT, timeout=120)
    assert done.returncode == 0, done.stderr
    got = json.loads(done.stdout)
    assert got["errors"] == [] and got["ends"] == [0, 0] and got["mid"] == 42 and got["same"] and got["bodyOnly"], got
    assert got["line"] == [[150, 100], [150, 50]] and got["wide"] == [True] * 3 and got["beside"] == 0 and got["cloud"], got
    assert got["told"] == 3 and got["parts"] == "헤어 · 효과", got
    assert got["root"] and got["tip"] and got["stream"][0] == 0 < got["stream"][1] and got["stream"][2] == 0, got["stream"]
    assert got["ahead"] == [False, True, True] and got["marked"], got["ahead"]
    assert got["tuned"] == [["flame", "cloud"], [[0, 1.5]], [10, 1.5], 20, 1, 0.75, [[0, 1.2]]], got["tuned"]
    assert got["left"] == [True, True], got["left"]
    assert got["looks"] == [1, True] and got["tried"] == ["draft", "#FFD23F", True], got
    assert got["order"] == [1, 1, 1, 1, True] and got["places"] == [["back", "front"], ["back"], ["face"], ["front"]] and "2곳까지" in got["spread"], got
    assert got["dials"].pop("place") == ["추천 (맨 뒤)", "", "body"]
    assert got["dials"].pop("fixed") == ["추천 (머리)", ["handR", [129, 197], True, True], ["head", True]], got["dials"]  # (on a hand, lit; as it was)
    assert got["dials"] == {"names": [["불길", 3], ["불티", 3]], "playing": [["flame", 1.65]], "whole": 2, "off": True,
                            "kept": {"불길": {"size": 150, "place": "body"}, "불티": {"off": True}}, "blocked": True}, got["dials"]
    assert got["seenBefore"] == 0 and got["polished"] == {"asked": "불길", "size": [1257, 1392], "sent": ["flame"], "from": 1, "request": "✨ AI가 보고 다듬기",
                                                          "seen": 1, "box": "쓰던 글", "live": 2}, got["polished"]
    clean = motion_v2.clean_work(got["work"], got["work"]["id"])
    assert [(v.get("fx"), v.get("seen")) for v in clean["versions"]] == [(v.get("fx"), v.get("seen")) for v in got["work"]["versions"]]
    name, effects, *off = got["fireSaved"]
    assert effects == [["flame", 1.65]] and off == [False, True, False], got["fireSaved"]  # (as the dials stood; no Lottie can hold it)
    assert re.fullmatch(rf"output/[\d_-]+/v2_{name}\.gif", got["gif"]) and (tmp_path / got["gif"]).is_file(), got["gif"]  # (but as a GIF)
    # in the release: the engine's data holds it as pictures, a Lottie of it is refused; one of too many pieces is not put there
    assert got["fxMany"] and "너무 많아" in got["fxMany"] and got["fxTurn"] < 60, got
    motion_v2.trash({"do": "release", "name": name})
    with pytest.raises(ValueError, match="불길.*엔진 데이터"):
        studio_server.start_item_lottie({"motions": [name], "kind": "lottie"})
    (tmp_path / "made.json").write_text(json.dumps(motion_v2.released()))
    subprocess.run(["node", str(ROOT / "tools" / "pose_rig_lab" / "v2_kit.js"), str(tmp_path / "kit"), str(tmp_path / "made.json"), json.dumps([name])], check=True, cwd=ROOT, timeout=60)
    told = json.loads((tmp_path / "kit" / "kit.json").read_text())["motions"][name]
    assert "effects" not in told and [x["place"] for x in told["fx"]] == ["body"] and told["fx"][0]["layer"]["format"] == "avatar-fx", told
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


def test_the_page_draws_by_the_engine_as_it_is_now():
    """The built Rust in git is of the Rust in git, and the page has it: tools/pose_rig_lab/build.py --page-only makes both."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("lab_build", ROOT / "tools" / "pose_rig_lab" / "build.py")
    lab = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lab)
    built = lab.ENGINE_JS.read_text()
    assert built.startswith(lab.engine_stamp() + "\n") and built in lab.OUT.read_text()
