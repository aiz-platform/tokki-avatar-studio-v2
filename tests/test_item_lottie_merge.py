"""An outfit's item Lotties merged into one (tools/pose_rig_lab/item_lottie_merge.js), against the same put together in Python."""
import json
import subprocess
import sys

import pytest

from studio_fixtures import ROOT

sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
import item_lottie  # noqa: E402

NODE = """const { pick, merge } = require(process.argv[1]), { release, files, worn } = JSON.parse(require("fs").readFileSync(0));
const before = JSON.stringify(files);
const out = worn.map((w) => { try { return { picked: pick(release, "wave", w), ...merge(release, "wave", w, files) }; } catch (e) { return { error: e.message }; } });
console.log(JSON.stringify({ out, kept: before === JSON.stringify(files) }));"""
FILL = {"ty": "gr", "it": [{"ty": "fl", "c": {"a": 0, "k": [1, 1, 1, 1]}, "o": {"a": 0, "k": 100}}]}


def release_of(items):
    """A release of {"slot/item": (what else is said of it, [(its kind, {band: file})])}, and its files."""
    files, listed = {}, []
    for key, (more, kinds) in items.items():
        slot, item = key.split("/")
        for _, parts in kinds:
            for band, file in parts.items():
                files[file] = item_lottie.file_of([(file, [FILL])], 60, file)
        listed.append({"slot": slot, "item": item, **more, "motions": {"wave": [
            {**goes, "parts": [{"band": band, "file": file, **({"foot": True} if item_lottie.is_foot(band) else {}), **({"loop": 100} if file.startswith("loop") else {})} for band, file in parts.items()]} for goes, parts in kinds]}})
    return {"fps": item_lottie.lottie.FPS, "width": item_lottie.lottie.CANVAS[0], "height": item_lottie.lottie.CANVAS[1], "motions": [{"name": "wave", "frames": 60}], "items": listed}, files


ITEMS = {
    "head/sample": ({}, [({"with": None}, {300: "sample"})]),
    "head/marks": ({}, [({"with": None}, {1900: "marks"})]),
    "hair/h1": ({}, [({"with": ["bottom/b1", "bottom/b2"], "covered": how}, {-1000: f"h1.{len(how)}.back", 1585: f"h1.{len(how)}"}) for how in ([], ["front_hair"], ["front_hair", "back_hair"])]),
    "headwear/hat": ({"covers": ["back_hair", "front_hair"]}, [({"with": None}, {1675: "hat"})]),
    "top/t1": ({}, [({"with": ["bottom/b1"]}, {0: "t1.arm", 100: "t1.over", 4000: "t1.hand"}), ({"with": ["bottom/b2"]}, {100: "t1.tucked"})]),
    "bottom/b1": ({}, [({"with": ["top/t1"], "shoes": ["shoes/s1"]}, {3: "b1.shod"}), ({"with": ["top/t1"], "shoes": ["none"]}, {3: "b1.bare"})]),
    "bottom/b2": ({}, [({"with": ["top/t1"]}, {3: "b2", 100.25: "b2.waist"})]),
    "shoes/s1": ({}, [({"with": ["bottom/b1", "bottom/b2"]}, {11: "s1.foot", 12: "s1"})]),
    "socks/k1": ({"colour": "#FF8000"}, [({"with": ["bottom/b1", "bottom/b2"], "alone": alone}, {10: f"k1.{alone}"}) for alone in (False, True)]),
    "setup/w1": ({}, [({"with": None}, {100: "w1"})]),
    "spitem/n1": ({}, [({"with": None}, {4000: "loop.n1"})]),
}


def merged(*worn, items=ITEMS):
    release, files = release_of(items)
    ran = subprocess.run(["node", "-e", NODE, str(ROOT / "tools" / "pose_rig_lab" / "item_lottie_merge.js")], input=json.dumps({"release": release, "files": files, "worn": worn}),
                         capture_output=True, text=True, check=True)
    got = json.loads(ran.stdout)
    assert got["kept"]  # (a file is used again for the next outfit)
    return got["out"], release, files


@pytest.mark.parametrize("worn", [
    {"head": "sample", "top": "t1", "bottom": "b1", "shoes": "s1", "socks": "k1"},
    {"head": "sample", "top": "t1", "bottom": "b1", "shoes": "s1", "socks": ""},
    {"head": "sample", "top": "t1", "bottom": "b1", "socks": "k1"},
    {"head": "sample", "top": "t1", "bottom": "b2", "shoes": "s1", "socks": "k1"},
    {"hair": "h1", "top": "t1", "bottom": "b2", "shoes": "s1"},
    {"hair": "h1", "headwear": "hat", "top": "t1", "bottom": "b1", "shoes": "s1"},
    {"headwear": "hat", "setup": "w1"},
])
def test_an_outfit_is_picked_and_put_together_as_the_export_does(worn):
    (got,), release, files = merged(worn)
    key = {slot: f"{slot}/{item}" for slot, item in worn.items() if item}
    parts = item_lottie.parts_for({f"{i['slot']}/{i['item']}": i["motions"] for i in release["items"]}, "wave", key.get("top") or key["setup"], key.get("bottom", ""),
                                  "" if "setup" in key else key.get("shoes", "none"), key.get("socks", ""), None if "head" in key else [key[s] for s in ("hair", "headwear") if s in key],
                                  ["front_hair", "back_hair"] if "headwear" in key else ())
    parts = sorted((p for of in parts.values() for p in of), key=lambda p: p["band"])
    assert got["parts"] == got["picked"] == parts
    shapes = [(p["file"], [item_lottie.dyed(FILL, "#FF8000") if p.get("foot") and worn.get("socks") else FILL]) for p in parts[::-1]]
    assert got["lottie"] == item_lottie.file_of(shapes, 60, "wave")


def test_what_cannot_be_put_together_is_refused():
    out, *_ = merged({"top": "t9", "bottom": "b1"}, {"top": "t1"}, {"setup": "w1", "socks": "k1"}, {"head": "sample", "spitem": "n1"})
    assert [o["error"].split(":")[0] for o in out] == ["릴리즈에 없습니다", "함께 입을 모양이 없습니다", "함께 입을 모양이 없습니다", "혼자 반복하는 아이템이라 하나로 합칠 수 없습니다. 파일마다 따로 재생하세요"]
    assert "top/t9" in out[0]["error"] and "socks/k1" in out[2]["error"]
