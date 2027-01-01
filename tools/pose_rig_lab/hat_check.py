"""Every hat, head item and hair of the catalog in use by a raised hand: one that reaches past where the motions look for a hat,
or hangs over the elbow (docs/parts-v2.md 「새 모자를 넣을 때 볼 것」). The 점검 tab's 모션 runs it (tools/check_all.py).

usage: hat_check.py [headwear/headwear007 ...]   (all of them without)
"""
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SLOTS = ("headwear", "headitem", "hair")
KINDS = {"hat_wide": "모자가 기준보다 넓음", "hat_low": "모자가 팔꿈치를 가림"}
# looked at by the user and kept: a long hair, the hand over it (2026-12-30)
KEPT = {("hair/hair035", "hat_low")}
BODY_BAND = 135  # (the page's: under it a layer lies behind the body)


def _layers(task):
    item, head_box, catalog = task
    sys.path.insert(0, str(ROOT / "pipeline"))
    import catalog_rig
    import motions
    import parts_v2_avatar
    from catalog_model import Catalog
    slot, name = item.split("/")
    with tempfile.TemporaryDirectory() as tmp:  # (its scenes apart from the studio's, which may be at work)
        catalog_rig.RIGGED, catalog_rig.WORK, parts_v2_avatar.WORK = Path(tmp) / "rigged", Path(tmp) / "items", Path(tmp) / "v2"
        idle = next(m for m in (make() for make in motions.ALL) if m.name == "idle")
        catalog = catalog or Catalog()
        face = catalog.slots["faceexpression"]["items"][0]["id"]
        avatar = parts_v2_avatar.avatar(catalog, {"faceexpression": face, slot: name}, idle, head_box, {})
    return item, {"layers": [l for l in avatar["layers"] if l["slot"] == slot and l["bone"] == "head" and l["band"] >= BODY_BAND], "avatar": avatar}


def items():
    sys.path.insert(0, str(ROOT / "pipeline"))
    from catalog_model import Catalog
    slots = Catalog().slots
    return [f"{s}/{i['id']}" for s in SLOTS for i in slots.get(s, {}).get("items", [])]


def check(todo, workers=6, catalog=None):
    """[{item, kind, value, message, png}] of these, those looked at and kept left out. catalog: one with a 시안 standing in."""
    sys.path.insert(0, str(ROOT / "pipeline"))
    import catalog_rig
    from app_paths import page_script
    from catalog_model import Catalog
    box = catalog_rig.reference_head_box(Catalog())
    with ProcessPoolExecutor(workers) as pool:
        hats = {item: got for item, got in pool.map(_layers, [(i, box, catalog) for i in todo]) if got["layers"]}
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "hats.json").write_text(json.dumps(hats))
        page = os.environ.get("AVATAR_RIG_PAGE") or ROOT / "catalog" / "rig_test" / "index.html"
        done = subprocess.run([*page_script("hat_check_run.js"), str(page), str(Path(tmp) / "hats.json")], cwd=ROOT / "tools", capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(done.stderr[-300:] or "hat_check_run.js failed")
    return [f for f in map(json.loads, done.stdout.splitlines()) if (f["item"], f["kind"]) not in KEPT]


if __name__ == "__main__":
    todo = sys.argv[1:] or items()
    found = check(todo)
    for f in found:
        print(f"{f['item']}: {KINDS[f['kind']]}. {f['message']}")
    print(f"모자 · 머리 장식 · 헤어 {len(todo)}개, 눈으로 볼 것 {len(found)}")
