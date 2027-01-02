"""말로 만들기 (outfit_drafts.BY_WORDS): pipeline/words_make.py, its job in the studio server, and the page (tests/viewer_words_make.js). No AI is asked
(MOTION_AI=fake answers words_make.EXAMPLE)."""
import io
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "tools"), str(ROOT / "tools" / "pose_rig_lab"), str(ROOT / "tests")]
import words_make as hm  # noqa: E402
import outfit_drafts as od  # noqa: E402
import studio_server  # noqa: E402
from catalog_model import Catalog  # noqa: E402
from studio_fixtures import run_server, store  # noqa: E402,F401

KEYS = ["front_hair", "core_hair"]
step = hm._step


@pytest.fixture
def drafts(tmp_path, monkeypatch):
    monkeypatch.setenv("AVATAR_OUTFIT_DRAFTS_DIR", str(tmp_path / "drafts"))
    monkeypatch.setenv("MOTION_AI", "fake")
    monkeypatch.setattr(od, "_going", set())
    return tmp_path / "drafts"


def area(steps):
    return abs(hm.build(steps).area)


def test_the_shapes_are_put_together_cut_and_mirrored():
    assert area([step("add", "ellipse", [100, 100, 10, 20, 0])]) == pytest.approx(628.3, rel=.01)
    assert area([step("add", "bar", [50, 50, 90, 50, 5])]) == pytest.approx(400 + 78.5, rel=.01)
    ball = step("add", "ellipse", [60, 60, 10, 10, 0])
    assert area([{**ball, "mirror": True}]) == pytest.approx(2 * 314, rel=.01)
    assert area([ball, {**ball, "do": "cut"}]) == 0
    x0, y0, x1, y1 = hm.build([step("add", "lock", [100, 50, 100, 90, 16, 0])]).bounds  # (its point at the tip, as wide as said at the root)
    assert y1 == pytest.approx(90, abs=.1) and x1 - x0 == pytest.approx(16, rel=.05)
    left = hm.build([step("add", "strand", [100, 50, 100, 90, 4, 10])]).bounds  # (bend: to the right hand of one going down)
    assert left[0] == pytest.approx(88, abs=.5) and left[2] < 103


def test_an_answer_is_cleaned_and_drawn_as_the_catalogs_hairs_are():
    recipe, fixes = hm.clean_recipe(hm.EXAMPLE, KEYS)
    assert recipe == json.loads(json.dumps(hm.EXAMPLE)) and fixes == [] and hm.faults(recipe) == []
    roller = {"steps": [step("add", "bar", [80, 60, 100, 60, 5])], "where": "front", "color": "#FF88AA", "tone": 0, "clip": False}
    got = hm.drawings({**recipe, "details": [*recipe["details"], roller]}, KEYS)
    assert 'id="front_hair"' in got["front_hair"] and 'fill="#FF88AA"' in got["front_hair"] and 'fill="white" fill-opacity="0.14"' in got["front_hair"]
    assert 'id="core_hair"' in got["core_hair"] and "#FF88AA" not in got["core_hair"]
    bad = {"about": "a<b>", "hair": [step("add", "ellipse", [100, 90, 50, 9999, 0]), step("add", "ellipse", [1, 2]), step("add", "path", d="M0 0L9 9<script>Z"),
                                     {"do": "run"}, step("add", "lock", [5, 5, 5, 5, 9, 0]), "x"],
           "back": [step("add", "ellipse", [100, 100, 50, 50, 0])],
           "details": [{"steps": [step("add", "ellipse", [90, 60, 9, 9, 0])], "where": "back", "color": "url(#x)", "tone": 9, "clip": True},
                       {"steps": [step("add", "ellipse", [90, 60, 9, 9, 0])], "where": "front", "color": "red", "tone": None, "clip": True}], "cannot": [{"what": "불꽃"}, 3]}
    recipe, fixes = hm.clean_recipe(bad, KEYS)
    assert len(recipe["hair"]) == 1 and recipe["hair"][0]["at"][3] == 150 and recipe["back"] == []
    assert [(x["color"], x["tone"], x["where"]) for x in recipe["details"]] == [("", .6, "front")] and len(fixes) == 6
    assert recipe["cannot"] == [{"what": "불꽃", "instead": ""}]
    for none in (None, [], {}, {"hair": [step("cut", "ellipse", [1, 1, 1, 1, 0])]}):
        with pytest.raises(ValueError):
            hm.clean_recipe(none, [*KEYS, "back_hair"])
    with pytest.raises(ValueError, match="뒷머리"):
        hm.drawings(hm.EXAMPLE, [*KEYS, "back_hair"])
    low = {**hm.EXAMPLE, "hair": [*hm.EXAMPLE["hair"], step("add", "ellipse", [78, 100, 9, 9, 0])]}
    assert "left eye" in hm.faults(low)[0]


@pytest.mark.parametrize("item", ["hair002", "hair011", "hair020", "hair028", "hair037"])
def test_a_hair_with_no_recipe_is_told_as_one(item):
    """Uploaded, or begun as a copy: what is seen of it stays when it is changed by words."""
    from PIL import Image, ImageChops
    layers = {x.layer_key: x.svg.read_text() for x in Catalog().item_layers("hair", item)}
    recipe = hm.recipe_of(layers)
    assert hm.clean_recipe(recipe, list(layers))[1] == []
    a, b = (Image.open(io.BytesIO(hm.picture([hm.on_head(x)], 180, near=hm._near("bddeco")))).convert("L") for x in (layers, hm.drawings(recipe, list(layers))))
    assert sum(v > 40 for v in ImageChops.difference(a, b).tobytes()) < 20


@pytest.mark.parametrize(("kind", "example"), [("hat", hm.EXAMPLE_HAT), ("hood", hm.EXAMPLE_HOOD), ("headitem", hm.EXAMPLE_HEADITEM), ("faceitem", hm.EXAMPLE_FACEITEM),
                                                  ("facedeco", hm.EXAMPLE_FACEDECO), ("back_bditem", hm.EXAMPLE_BACK), ("front_bddeco", hm.EXAMPLE_HELD)])
def test_a_hat_has_a_colour_and_things_behind_and_on_it(kind, example):
    recipe, fixes = hm.clean_recipe(example, [kind])
    assert recipe == json.loads(json.dumps(example)) and fixes == [] and hm.faults(recipe, kind) == []
    svg = hm.drawings({**recipe, "details": [*recipe["details"], {**hm._laid([step("add", "ellipse", [90, 50, 9, 9, 0])], "#00FF00", clip=False), "alpha": .5},
                                             hm._laid([step("add", "ellipse", [60, 30, 9, 9, 0])], "#0000FF", where="back", clip=False)]}, [kind])[kind]
    assert f'id="{kind}"' in svg and 'fill="#00FF00" fill-opacity="0.5"' in svg
    assert svg.index("#0000FF") < svg.index(f'id="{kind}"') < svg.index("#00FF00")
    if kind in hm.ON_BODY:  # (behind the trunk; in a hand, which shows)
        away = {**recipe, "mass": [step("add", "ellipse", [40, 170, 9, 9, 0])], "details": []}
        over = {**recipe, "mass": [step("add", "ellipse", [80, 200, 12, 12, 0])], "details": []}
        assert len(hm.faults(away, kind)) == 1 and [("covers" in x) for x in hm.faults(over, kind)] == [True] * (kind == "front_bddeco")
    gray, fixes = hm.clean_recipe({**example, "color": "red"}, [kind])
    assert gray["color"] == "#8C8C8C" and len(fixes) == 1
    if kind not in ("hat", "hood"):
        return
    high = {**recipe, "mass": [step("add", "ellipse", [98, 40, 60, 12, 0]), step("add", "ellipse", [80, 103, 9, 9, 0])]}
    said = " ".join(hm.faults(high, kind))
    wide = {**hm.EXAMPLE_HOOD, "mass": [hm.EXAMPLE_HOOD["mass"][0], step("cut", "ellipse", [90, 108, 44, 34, 0])]}
    assert "background shows" in hm.faults(wide, "hood")[0]
    assert "sticks out" in said and "left eye" in said and "right eye" not in said


def test_a_beard_is_in_the_apps_colour_under_the_nose():
    recipe, fixes = hm.clean_recipe({**hm.EXAMPLE_BEARD, "color": "#FFFFFF"}, ["beard"])
    svg = hm.drawings(recipe, ["beard"])["beard"]
    assert fixes == [] and hm.faults(recipe, "beard") == [] and 'id="front_hair"' in svg and recipe["color"] == hm.COLOR and 'id="nose"' not in svg
    lip = {**recipe, "mass": [step("add", "ellipse", [90, 117, 20, 6, 0])], "details": []}
    svg = hm.drawings(lip, ["beard"])["beard"]
    assert svg.index('id="front_hair"') < svg.index('id="nose"') and "mouth" in hm.faults(lip, "beard")[0]
    assert len(hm.recipe_of({"beard": svg})["mass"]) == 1 and hm.recipe_of({"beard": svg})["details"] == []


def test_what_is_on_the_face_stays_on_it():
    off = {**hm.EXAMPLE_FACEDECO, "mass": [step("add", "ellipse", [140, 135, 9, 9, 0])], "details": []}
    assert "off the skin" in hm.faults(off, "facedeco")[0]
    seen = hm.on_head({"facedeco": "DECO"})  # (the avatar's order: the skin, this, the eyes and the nose, the hair)
    assert seen.index('cx="98.4"') < seen.index("DECO") < seen.index('cx="78"') < seen.index('cx="86.5"')


@pytest.mark.parametrize("item", ["headwear002", "headwear004", "headwear016", "headwear030", "headwear033", "headitem001", "headitem005", "headitem015", "faceitem001", "faceitem010", "faceitem013", "faceitem016", "backitem009", "backitem015",
                                  "item009", "item021", "Item031", "Item035", "facedeco003", "facedeco008", "facedeco014", "beard005", "beard009", "beard012"])
def test_a_hat_with_no_recipe_is_told_as_one(item):
    slot = {"backitem": "bditem", "item": "bddeco"}.get(item[:-3].lower(), item[:-3])
    from PIL import Image, ImageChops
    layers = {x.layer_key: x.svg.read_text() for x in Catalog().item_layers(slot, item)}
    recipe = hm.recipe_of(layers)
    assert hm.clean_recipe(recipe, list(layers))[1] == []
    a, b = (Image.open(io.BytesIO(hm.picture([hm.on_head(x)], 180, near=hm._near("bddeco")))).convert("L") for x in (layers, hm.drawings(recipe, list(layers))))
    assert sum(v > 25 for v in ImageChops.difference(a, b).tobytes()) < 20


@pytest.mark.parametrize(("slot", "whole", "layer"), [("headwear", False, "hat"), ("headwear", True, "hood"), ("headitem", False, "headitem"), ("faceitem", False, "faceitem"),
                                                     ("facedeco", False, "facedeco"), ("beard", False, "beard"), ("bditem", False, "back_bditem"), ("bddeco", False, "front_bddeco"), ("bddeco", True, "front_bddeco")])
def test_a_hat_is_made_and_changed(drafts, monkeypatch, slot, whole, layer):
    monkeypatch.setattr(studio_server, "new_job", lambda *a, **k: None)
    for body in ({"request": "모자", "name": "새 모자", "slot": slot, "whole": whole}, {"request": "더 크게", "key": f"{slot}901", "v": 1}):
        studio_server.create_inputs["j"] = studio_server.clean_words_request(body)
        got = studio_server.run_words_make({"id": "j"}, lambda *a: None)
        od._going.clear()
    assert got["key"] == f"{slot}901" and got["versions"] == [4]
    one = od.read(f"{slot}901")
    assert not studio_server.item_effect._ids(Catalog().item_layers(slot, one["base"])) & set(Catalog().bindings) - {layer, *(["front_hair"] if slot == "beard" else [])}
    if slot == "bddeco":
        assert (one["base"] in studio_server.auto_rig.held_whole()) == whole
    assert [x["key"] for x in one["layers"]] == [layer] and one["said"]["from"] == 1 and len(one["looks"]) == 4


def test_a_new_hair_is_three_versions_and_a_change_the_next(drafts, monkeypatch):
    made = []
    monkeypatch.setattr(studio_server, "new_job", lambda *a, inputs=None, **k: made.append(inputs))

    def run(body):
        studio_server.create_inputs["j"] = studio_server.clean_words_request(body)
        return studio_server.run_words_make({"id": "j"}, lambda *a: None)
    got = run({"request": "단발", "name": "새 단발", "whole": False})
    key = got["key"]
    assert got["versions"] == [1, 2, 3] and [i["v"] for i in made] == [1, 2, 3] and got["mode"] == "fake"
    od._going.clear()
    one = od.read(key)
    assert one["name"] == "새 단발" and one["base"] and [x["key"] for x in one["layers"]] == KEYS
    assert one["said"]["request"] == "단발" and "from" not in one["said"] and [x["v"] for x in one["looks"]] == [1, 2, 3]
    asked = []
    monkeypatch.setattr(hm, "_ask", lambda content, n, kind: (asked.append(content), ({"hairs": [hm.EXAMPLE]}, {"costUsd": .1}, "fake"))[1])
    got = run({"request": "앞머리를 짧게", "key": key, "v": 2})
    assert got["versions"] == [4] and got["usage"]["costUsd"] == pytest.approx(.2) and od.read(key)["said"]["from"] == 2
    texts = " ".join(b.get("text", "") for b in asked[0])
    assert "앞머리를 짧게" in texts and json.dumps(hm.EXAMPLE["hair"][1]["d"]) in texts and len(asked) == 2
    od._going.clear()
    # brought in by a work zip: no recipe there, the drawing is told as one
    (drafts / key / "v4" / "recipe.json").unlink()
    assert run({"request": "더 짧게", "key": key, "v": 4})["versions"] == [5]
    name, data = od.svg_zip(key, 2)
    assert name == f"{key}_v2_svg.zip" and zipfile.ZipFile(io.BytesIO(data)).namelist() == [f"{key}.front_hair.svg", f"{key}.core_hair.svg"]


def test_what_is_asked_is_checked(drafts):
    png = {"mediaType": "image/png", "data": "aGk="}
    ok = studio_server.clean_words_request({"request": " 긴 생머리 ", "name": "a", "whole": True, "images": [png]})
    keys = [x.layer_key for x in Catalog().item_layers("hair", ok["base"])]
    assert "back_hair" in keys and ok["request"] == "긴 생머리"
    for bad in ([], {"request": " ", "name": "a"}, {"request": "a", "name": ""}, {"request": "a" * 5000, "name": "a"}, {"request": "a", "name": "a", "images": [png] * 4},
                {"request": "a", "name": "a", "images": [{**png, "mediaType": "image/svg+xml"}]}, {"request": "a", "key": "top901", "v": 1},
                {"request": "a", "name": "a", "slot": "spitem"}, {"request": "a", "key": "hair901", "v": 1}, {"request": "a", "key": "hair901/../x", "v": 1}):
        with pytest.raises(ValueError):
            studio_server.clean_words_request(bad)


def test_drawings_that_cannot_be_read_keep_the_bill(drafts, monkeypatch):
    import ai_client
    monkeypatch.setattr(hm, "_ask", lambda content, n, kind: ({"hairs": [{}]}, {"costUsd": .1}, "fake"))
    with pytest.raises(ai_client.MotionAIError) as e:
        hm.make("단발", KEYS)
    assert e.value.usage == {"costUsd": .1}


def test_the_page_draws_changes_and_gives_a_hair(store, drafts, tmp_path):  # noqa: F811
    (tmp_path / "ref.png").write_bytes(hm.picture([hm.HEAD], 100))
    for server in run_server(store, {"AVATAR_OUTFIT_DRAFTS_DIR": str(drafts), "AVATAR_RIG_TEST_KEPT_DIR": str(tmp_path / "kept"), "MOTION_AI": "fake"}):
        done = subprocess.run(["node", str(ROOT / "tests" / "viewer_words_make.js"), server, str(tmp_path / "ref.png")], capture_output=True, text=True, cwd=ROOT)
        assert done.returncode == 0, done.stderr[-3000:]
    out = json.loads(done.stdout)
    assert out["errors"] == [] and out["first"] == {"title": "새 파마", "asked": "부탁한 말: 뽀글뽀글 아줌마 파마. 앞머리에 분홍 헤어롤 하나", "refs": 0}, out
    assert out["second"]["v"] == "버전 4" and out["second"]["asked"].startswith("버전 2에서 부탁한 말"), out
    assert out["face"] == {"asks": "어떤 안경 · 가면 모양인가요?", "whole": False}, out
    assert out["held"] == {"drawn": True, "listed": True}, out
    assert out["whole3"] == {"cells": ["말로 만들기"], "layers": ["상의", "하의", "신발"], "again": 0, "pair": ["포즈별로 보기", "움직여 보기 · 고치기"], "hat": False}, out
    assert out["hat"] == {"versions": 3, "whole": "머리 전체를 감싸고 얼굴만 보이는 탈", "colors": False, "drawn": True, "hair": ["짧은 머리", "긴 머리"], "long": True}, out
    assert out["beside"] == ["고치기 전 · 버전 2", "시안 · 새 파마"] and out["colored"] and out["zip"][1] == 200, out


# ---- clothes (words_clothes.py)
def test_the_clothes_examples_are_kept_as_they_are_and_have_no_faults():
    for keys, example in ((["top"], hm.EXAMPLE_TOP), (["bottom"], hm.EXAMPLE_BOTTOM), (list(od.SETUP), hm.EXAMPLE_SETUP), (["shoes"], hm.EXAMPLE_SHOES), (["socks"], hm.EXAMPLE_SOCKS)):
        recipe, fixes = hm.clean_recipe(example, keys)
        assert recipe == json.loads(json.dumps(example)) and fixes == [], keys
        assert hm.faults(recipe, hm.kind_of(keys)) == [], keys
        drawn = hm.drawings(recipe, keys)
        assert list(drawn) == keys
        for svg in drawn.values():
            assert od.clean_svg(svg)


def test_a_shoe_or_sock_is_drawn_once_for_both_feet():
    """What Claude draws of the left one is on both, apart, where the app's feet are (od._fits refuses them else); what it draws past the middle is not."""
    for key, example in (("shoes", hm.EXAMPLE_SHOES), ("socks", hm.EXAMPLE_SOCKS)):
        r = json.loads(json.dumps(example))
        r["details"].append({**r["details"][0], "steps": [hm._step("add", "ellipse", [110, 234, 3, 3, 0])]})
        svg = hm.drawings(hm.clean_recipe(r, [key])[0], [key])[key]
        assert svg == hm.drawings(hm.clean_recipe(example, [key])[0], [key])[key]
        od._fits(key, svg)
    asked = studio_server.clean_words_request({"request": "a", "name": "a", "slot": "socks"})
    assert (asked["slot"], asked["base"]) == ("socks", None)


def test_a_knee_sock_with_a_motif_is_made_shorter():
    """Over the calf a sock is drawn by its colours' heights alone (foot_drafts.py): bands stay, any other pattern was refused and all three drawings lost."""
    r = json.loads(json.dumps(hm.EXAMPLE_SOCKS))
    r["mass"], r["details"] = [hm._step("add", "sock", [204])], [hm._laid([hm._step("add", "path", d="M76 207L100 207L100 210L76 210Z")], "#4E9A62")]
    got, fixes = hm.clean_recipe(r, ["socks"])
    assert got["mass"][0]["at"] == [204] and not fixes
    r["details"].append(hm._laid([hm._step("add", "ellipse", [90, 216, 3, 3, 0])], "#C8323C"))
    got, fixes = hm.clean_recipe(r, ["socks"])
    assert got["mass"][0]["at"] == [212] and "종아리" in fixes[0]


def test_the_bare_foot_runs_past_the_shoes_rim():
    """Ending at it, the shoe's colour showed there as a hairline across the ankle."""
    r = json.loads(json.dumps(hm.EXAMPLE_SHOES))
    r["details"] = [hm._laid([hm._step("add", "path", d="M84 222L95 222L95 230L84 230Z")], hm.FOOT_SKIN)]
    r = hm.clean_recipe(r, ["shoes"])[0]
    foot = hm._pathops(re.search(r'd="([^"]+)" fill="#F39F8D"', hm.drawings(r, ["shoes"])["shoes"])[1])
    assert foot.bounds[1] < hm._made(r["mass"], "shoes").bounds[1] - .2


def test_a_trunk_wider_than_the_armpits_is_brought_in_under_sleeves_alone():
    wide = step("add", "torso", [11, 11, 184, 12.2, 147])
    r = {"about": "", "color": "#FF0000", "details": [], "cannot": []}
    got = lambda mass: hm.clean_recipe({**r, "mass": mass}, ["top"])[0]["mass"][0]["at"][0]  # noqa: E731
    assert got([wide, step("add", "sleeve", [1, .8, 1.5, .3])]) == 9.1  # (wider, the sleeve and the trunk are one under the armpit and tear apart there)
    assert got([wide]) == 11


def test_a_trunk_of_another_colour_lies_on_the_sleeves():
    """As the catalog's: the whole in the sleeves' colour, the trunk on it. The other way round its colour was left on the shoulders."""
    svg = hm.drawings(hm.clean_recipe(hm.EXAMPLE_TOP, ["top"])[0], ["top"])["top"]
    sleeves = next(d["color"] for d in hm.EXAMPLE_TOP["details"] if d.get("on") == "sleeves" or any(s["kind"] == "sleeve" for s in d["steps"]))
    assert svg.index(sleeves) < svg.index(hm.EXAMPLE_TOP["color"])
    hood = step("add", "path", d="M86.4 143.2L90.9 138.7L109 138.7L113.5 143.2L109 148L91 148Z")  # (the trunk's, not the sleeves': it kept them from being told as whole)
    svg = hm.drawings(hm.clean_recipe({**hm.EXAMPLE_TOP, "mass": [*hm.EXAMPLE_TOP["mass"], hood]}, ["top"])[0], ["top"])["top"]
    assert svg.index(sleeves) < svg.index(hm.EXAMPLE_TOP["color"])


def test_a_stripe_down_the_sleeve_is_a_piece_an_arm_and_a_half():
    """One line of both arms was taken for a seam of the trunk and stayed there as the arms rose."""
    r = {"about": "", "color": "#FF0000", "mass": [step("add", "torso", [9.1, 10, 184, 12.2, 147]), step("add", "sleeve", [1, .8, 1.5, .3])], "cannot": [],
         "details": [{"steps": [step("add", "sleeve_side", [1, .8, 1.5, .3, 1.3, .8])], "where": "front", "color": "#FFFFFF", "tone": 0, "clip": True, "on": "all"}]}
    assert hm.drawings(hm.clean_recipe(r, ["top"])[0], ["top"])["top"].count('fill="#FFFFFF"') == 4


def test_a_skirt_is_told_from_trousers():
    skirt = {"about": "", "color": "#FF0000", "mass": [step("add", "skirt", [177.5, 202, 9.9, 12.5, 0, 16])], "details": [], "cannot": []}
    assert hm.is_skirt(skirt) and not hm.is_skirt(hm.EXAMPLE_BOTTOM)


def test_a_whole_outfit_drawn_is_a_draft_of_three_layers(drafts):
    got = hm.make("트레이닝복", list(od.SETUP))
    key, versions = od.add_drawn(got["hairs"], None, "트레이닝복", None, "setup")
    one = od.read(key, 1)
    assert key == "setup901" and versions == [1, 2, 3] and [x["key"] for x in one["layers"]] == list(od.SETUP)
    assert len(one["looks"][0]["under"]) == 2
    with pytest.raises(ValueError, match="말로 만들기"):
        od.add({"slot": "setup", "name": "a", "svg": "<svg/>"})


def test_a_sleeve_and_a_hem_past_what_bends_are_brought_back():
    """A sleeve swelling only at the elbow lost its shoulder, and trousers under a top longer than the crotch stepped out below it (a hanbok)."""
    r = json.loads(json.dumps(hm.EXAMPLE_TOP))
    r["mass"] = [hm._step("add", "torso", [9.1, 10.5, 200, 12.2, 143]), hm._step("add", "sleeve", [1, 1.8, 4, .6])]
    got, _ = hm.clean_recipe(r, ["top"])
    torso, sleeve = (s["at"] for s in got["mass"])
    assert torso[2] == 188 and sleeve == [1, 2.4, 4, .6]


def test_a_pattern_may_be_of_two_dozen_shapes():
    """A lattice of twelve bars and more lost its last ones (the pineapple's)."""
    r = json.loads(json.dumps(hm.EXAMPLE_TOP))
    r["details"] = [hm._laid([hm._step("add", "bar", [90, 150 + i, 110, 150 + i, .3]) for i in range(24)], "#FFFFFF")]
    got, fixes = hm.clean_recipe(r, ["top"])
    assert len(got["details"][0]["steps"]) == 24 and not fixes


def test_a_sleeve_laid_under_the_coats_shoulder_is_cut(tmp_path):
    """A coat over white sleeves (a hanbok's): skiaops could not cut the sleeve's paint carried on to the shoulder, and the whole top failed."""
    import draft
    sleeve = hm._step("add", "sleeve", [1, 3.6, 3.1, 2.3])
    free = hm._step("cut", "path", d="M100 130L134 130L134 154L120 157L109.6 161.8L100 161.8Z", mirror=True)
    neck = hm._step("cut", "path", d="M95.5 139L104.4 139L104.4 143L99.95 152L95.5 143Z")
    r = {**json.loads(json.dumps(hm.EXAMPLE_TOP)), "color": "#24386E", "details": [{**hm._laid([sleeve, free], "#F4F2F5"), "on": "sleeves", "clip": True}],
         "mass": [hm._step("add", "torso", [9.1, 11.2, 184, 12.2, 143]), sleeve, neck]}
    f = tmp_path / "top.svg"
    f.write_text(hm.drawings(hm.clean_recipe(r, ["top"])[0], ["top"])["top"])
    assert draft.convert("top/top901", f)[0]["id"] == "top/top901"


def test_a_thin_wedge_down_a_side_is_no_outline_of_the_hems(tmp_path):
    """A hero's red line, a hair wide, from the armpit to the waist: taken for the body's outline, it had no row by the hem, and the top failed."""
    import draft
    wedge = hm._step("add", "path", d="M108.2 156L110.4 158L113 180.4L109.5 180.4Z", mirror=True)
    r = {**json.loads(json.dumps(hm.EXAMPLE_TOP)), "color": "#25325C", "details": [{**hm._laid([wedge], "#E5484D"), "on": "trunk", "clip": True}],
         "mass": [hm._step("add", "torso", [9.1, 10.3, 184, 12.2, 143]), hm._step("add", "sleeve", [1, 2, 2.4, 1.6])]}
    f = tmp_path / "top.svg"
    f.write_text(hm.drawings(hm.clean_recipe(r, ["top"])[0], ["top"])["top"])
    assert draft.convert("top/top901", f)[0]["id"] == "top/top901"


def test_a_long_trunk_does_not_widen_into_its_sleeves():
    """A padded jacket's hem, 11.2 at y 180: its sides ran along the sleeves' and were torn there when the arms turned."""
    r = json.loads(json.dumps(hm.EXAMPLE_TOP))
    r["mass"] = [hm._step("add", "torso", [9.1, 11.2, 180, 12.2, 143]), hm._step("add", "sleeve", [1, 3.2, 4.8, 2.4])]
    assert hm.clean_recipe(r, ["top"])[0]["mass"][0]["at"][1] == 10.64
    r["mass"][1]["at"][3] = .6
    assert hm.clean_recipe(r, ["top"])[0]["mass"][0]["at"][1] == 10.83
    r["mass"].pop()
    assert hm.clean_recipe(r, ["top"])[0]["mass"][0]["at"][1] == 11.2
