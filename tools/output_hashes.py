"""What the studio draws, kept as hashes: a picture or a motion changed by accident is named.

    .venv/bin/python tools/output_hashes.py            # compare with tests/fixtures/output_hashes.json (exit 1: changed)
    .venv/bin/python tools/output_hashes.py --accept   # the change is meant, and the owner saw it: write the file anew

Read from the test catalog (tests/fixtures/catalog) with git's settings, whatever this Mac has loaded:
  motions   every code motion's tracks, its motion types' too, and the items' own moves' (_accessory)
  v1        every item's Lottie fragments as a generate writes them: at rest and in MOTIONS, its motion types' too
            (a face of each 인상 in every motion: its effects are its own)
  v2        the layers of every item a v2 avatar draws by the pipeline (face, hair, hats, what is held), in V2_MOTIONS
The v2 outfits are data (tools/pose_rig_lab/made/), in git themselves. A hash says that something changed, not whether it
looks worse: look at the items named in the studio before --accept."""
import argparse
import hashlib
import json
import os
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEPT = ROOT / "tests" / "fixtures" / "output_hashes.json"
MOTIONS = ("idle", "hop", "think", "celebrate")  # still, both arms and legs, an arm in front, the upper arms too
V2_MOTIONS = ("idle", "angry")
SHOWN = 40  # names printed at the most, a kind of change


def digest(data):
    return hashlib.sha256(data if isinstance(data, bytes) else json.dumps(data, sort_keys=True).encode()).hexdigest()[:12]


def item_hashes(task):
    """One item in a process of its own: [(kind, "<slot>/<item>", {motion: hash})]."""
    slot, item, head_box, folder = task
    import catalog_rig
    import motions
    import parts_v2_avatar
    from catalog_model import Catalog
    catalog, every = Catalog(), [make() for make in motions.ALL]
    folder = Path(folder) / slot / item  # (its own: a v2 avatar's scene writes the base body's files too)
    catalog_rig.RIGGED, catalog_rig.WORK = folder / "rigged", folder / "items"
    parts_v2_avatar.WORK = folder / "v2"
    whole = slot == catalog_rig.FACE_SLOT and item.endswith("-01")
    catalog_rig.rig_item(catalog, slot, item, True, [m for m in every if whole or m.name in MOTIONS], head_box)
    made = sorted((catalog_rig.RIGGED / slot / item).glob("*.json"))
    out = [("v1", f"{slot}/{item}", {f.stem: digest(f.read_bytes()) for f in made})]
    if slot == "base" or slot in parts_v2_avatar.SLOTS:
        rigs, worn = {}, {} if slot == "base" else {slot: item}
        layers = {m.name: [l for l in parts_v2_avatar.avatar(catalog, worn, m, head_box, rigs)["layers"] if l["slot"] == slot]
                  for m in every if m.name in V2_MOTIONS}
        out.append(("v2", f"{slot}/{item}", {name: digest(l) for name, l in layers.items()}))
    return out


def hashes():
    """{"motions": {motion: hash}, "v1": {item: {motion: hash}}, "v2": {item: {motion: hash}}}"""
    import catalog_rig
    import motions
    from catalog_model import Catalog
    catalog = Catalog()
    head_box = catalog_rig.reference_head_box(catalog)
    shared = catalog_rig.shared_rigs(catalog)
    items = [("base", "-")] + [(slot, i["id"]) for slot, s in catalog.slots.items()
                               if catalog.kind(slot) == "asset" and slot != "emoji" for i in s["items"]]
    items = [(slot, i) for slot, i in dict.fromkeys(catalog_rig.rig_source(shared, *i) for i in items)
             if slot != catalog_rig.FACE_SLOT or i.startswith(catalog_rig.SUPPORTED_FACE_PREFIXES)]
    with tempfile.TemporaryDirectory(prefix="avatar_hashes_") as folder, ProcessPoolExecutor() as pool:
        catalog_rig.RIGGED = Path(folder)
        catalog_rig.write_tracks({m.name: m for m in (make() for make in motions.ALL)})
        out = {"motions": {f.stem: digest(f.read_bytes()) for f in sorted((Path(folder) / "_tracks").glob("*.json"))}, "v1": {}, "v2": {}}
        for got in pool.map(item_hashes, [(*i, head_box, folder) for i in items]):
            for kind, item, made in got:
                out[kind][item] = made
    return out


def flat(got):
    return {f"motions {m}": h for m, h in got["motions"].items()} | \
        {f"{kind} {item} {m}": h for kind in ("v1", "v2") for item, made in got[kind].items() for m, h in made.items()}


def compare(kept, now):
    """The lines saying what changed, went and came; []: nothing."""
    kept, now = flat(kept), flat(now)
    out = []
    for what, names in (("바뀜", [n for n in kept if n in now and kept[n] != now[n]]), ("없어짐", [n for n in kept if n not in now]),
                        ("새로 생김", [n for n in now if n not in kept])):
        out += [f"{what}: {n}" for n in names[:SHOWN]] + ([f"{what}: 그 밖에 {len(names) - SHOWN}개"] if len(names) > SHOWN else [])
    return out


def text(got):
    """(an item a line: a diff names it)"""
    lines = ['{"motions": ' + json.dumps(got["motions"])]
    for kind in ("v1", "v2"):
        lines.append(f'"{kind}": {{\n' + ",\n".join(f"{json.dumps(i)}: {json.dumps(m)}" for i, m in got[kind].items()) + "}")
    return ",\n".join(lines) + "}\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--accept", action="store_true", help="write what is drawn now as the hashes to compare with")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="avatar_no_motions_") as empty:
        for name in ("AVATAR_ACCESSORY_PARTS", "AVATAR_HAIR_MOTION", "AVATAR_CATALOG_PINNED", "AVATAR_DATA_DIR"):
            os.environ.pop(name, None)
        os.environ |= {"AVATAR_CATALOG_DIR": str(ROOT / "tests" / "fixtures" / "catalog"), "AVATAR_USER_MOTIONS_DIR": empty,
                       "AVATAR_RIGGED_DIR": empty}
        sys.path.insert(0, str(ROOT / "pipeline"))  # (the workers get both: they are started from this process)
        now = hashes()
    changed = compare(json.loads(KEPT.read_text()), now) if KEPT.exists() else ["처음 만듦"]
    if args.accept:
        KEPT.write_text(text(now))
    print("\n".join(changed) or f"바뀐 것 없음 ({len(flat(now))}개)")
    return 1 if changed and not args.accept else 0


if __name__ == "__main__":
    sys.exit(main())
