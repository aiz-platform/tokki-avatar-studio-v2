"""An item's SVG that is not in the catalog (a designer's draft, pipeline/outfit_drafts.py) made parts v2 and checked.

    .venv/bin/python tools/pose_rig_lab/draft.py top/top901 <drawing.svg> <out folder>

(the folder is the draft's version: its base and the item's other layers are read there). Writes items.json (the outfit
converted as parts_v2.py's main converts one of the catalog, as its base is; none for what is worn on the head, the back or in
a hand, which only moves) and, with a base, effect.json (pipeline/item_effect.py), then found.json (of what is worn so: what
pipeline/worn_check.py and hat_check.py find, and checked.json, by which check): what the
outline check and the combination check find in the page's poses and 모션 점검 in its motions (pose: "<motion's label>@<frame>"),
[{"kind", "pose", "at": [x, y], "bottom", ...}]. Prints
"converted" between the two. The page with the draft put in is page_with's.
"""
import importlib.util
import json
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PAGE = ROOT / "catalog" / "rig_test" / "index.html"
MARK = "/*DRAFT*/null"  # (page.html: the draft shown, none in the page as built)
TOP_WITH = ["bottom/bottom001", "bottom/bottom005"]  # a draft top is checked with these bottoms...
FEET_WITH = ["bottom/bottom001", "bottom/bottom002", "bottom/bottom019", "bottom/bottom005"]  # ...shoes and socks with short, long and ankle trousers and a skirt...
BOTTOM_WITH = ["top/top001", "shoes/shoes002"]       # ...a draft bottom with this top and the sample's shoes
# 모션 점검's findings that hang on the outfit (motion_check.js MC_KINDS; the others are the motion's own, the same in any outfit)
MOVE_KINDS = {"swap": "앞뒤가 튐", "hand": "숨은 손이 보임", "ankle": "발목 길이가 바뀜", "shape": "모양이 튐"}


def lab_build():
    spec = importlib.util.spec_from_file_location("lab_build", HERE / "build.py")  # (not pipeline/build.py)
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    return build


def page_with(draft):
    """The 리깅 테스트 page with a draft in it, {"id", "name", "items", ...} (its outfit first among the page's), its neck's
    hole told as the page's own are (a lifted arm's sleeve came over a V without)."""
    of = f"{draft['id'].split('/')[0]}/{draft.get('base')}"  # (its base's 의상 조정, by the base's number in these files)
    fits = {k: v for k, f in (("fit", "top_fits"), ("hip", "hip_widths"), ("rules", "item_rules")) if (v := json.loads((HERE / f"{f}.json").read_text()).get(of))}
    data = json.dumps({**draft, "fits": fits, "necks": lab_build().necks_v2(draft["items"])}, ensure_ascii=False).replace("<", "\\u003c")
    return PAGE.read_text().replace(MARK, data, 1)


def feet(key, svg):
    """Shoes or socks as the page wears them (build.py), with the drawing to keep as the catalog's item's ("svg")."""
    import foot_drafts
    build = lab_build()
    slot, item = key.split("/")
    drawn = foot_drafts.feet(slot, svg.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / f"{item}.svg"
        f.write_text(drawn)
        return [{"id": key, "svg": drawn, **(build.shoes_v2 if slot == "shoes" else build.socks_v2)([f])[key]}]


def convert(key, svg, base=None):
    """The drawing as the page's items; with a base (top001), cut as that item is, whose number the exceptions go by."""
    if key.startswith(("shoes/", "socks/")):
        return feet(key, svg)
    import catalog_rig
    import parts_v2
    slot, item = key.split("/")[0], base or key.split("/")[1]

    class WithDraft(parts_v2.WithSetups):
        def item_layers(self, s, i):
            if (s, i) != (slot, item):
                return super().item_layers(s, i)
            return [parts_v2.Layer(slot, slot, item, svg, None, self.bands.get(slot, 0))]

    cat = WithDraft()
    head_box = catalog_rig.reference_head_box(cat)
    if slot == "top":
        out = [parts_v2.convert(cat, head_box, slot, item)]
    else:
        import parts_v2_legs
        lab = parts_v2_legs.lab_legs()
        out = [parts_v2_legs.convert(cat, head_box, slot, item, lab, m) for m in (None, *parts_v2_legs.SPREADS)]
    return [{**i, "id": i["id"].replace(f"{slot}/{item}", key, 1)} for i in out]


def convert_setup(key, files, skirt=None):
    """A whole outfit's top, bottom and shoes ({layer: its drawing}), each made as one of its own. skirt: the catalog's the bottom is cut as."""
    item = key.split("/")[1]
    return [i for slot, f in files.items() for i in convert(f"{slot}/{item}", f, skirt if slot == "bottom" else None)]


def effect(key, base, files, items, work):
    """effect.json: what moves otherwise than in the base (pipeline/item_effect.py), and a hat or hair's by a raised hand."""
    import catalog_rig
    import item_effect
    import outfit_drafts
    from catalog_model import Catalog
    slot, catalog = key.split("/")[0], Catalog()
    here = outfit_drafts.stand_in(catalog, slot, base, files)
    pieces = (convert(f"{slot}/{base}", base_svg(catalog, slot, base), base), items) if items else None
    got = item_effect.effect(catalog, here, slot, base, catalog_rig.reference_head_box(catalog), work, pieces)
    import hat_check
    if slot in hat_check.SLOTS:
        was, now = ({f["kind"]: f["message"] for f in hat_check.check([f"{slot}/{base}"], 1, c)} for c in (catalog, here))
        got["says"] += [now[k] for k in now if k not in was]
        got["same"] = not got["says"]
    return got


def base_svg(catalog, slot, base):
    import parts_v2
    again = parts_v2.BOTTOMS_V2 / f"{base}.svg"
    return again if slot == "bottom" and again.exists() else catalog.item_layers(slot, base)[0].svg


def outline_pose(pose, figs, rest, bottom):
    sys.path[:0] = [str(ROOT / "pipeline"), str(HERE)]
    import outline_check as oc
    checked = oc.check_pose(figs, rest, bottom)
    return [{**f, "pose": pose} for f in checked[0]["found"]] if checked else []


def outline(key, page):
    if key.startswith(("shoes/", "socks/")):  # (not bent: nothing of theirs to break)
        return []
    if key.startswith("setup/"):
        return [f for slot in ("top", "bottom") for f in outline(key.replace("setup/", f"{slot}/"), page)]
    import outline_check as oc
    poses, bottom = oc.poses_of(page, key), key.startswith("bottom/")
    with ProcessPoolExecutor(5) as pool:  # (a pose takes 10 to 20 s)
        jobs = [pool.submit(outline_pose, p, figs, poses.get(oc.REST_POSE), bottom) for p, figs in poses.items()]
        return [f for job in jobs for f in job.result()]


def combos(key, page):
    import combo_check as cc
    if key.startswith("setup/"):
        return [{**f, "kind": cc.KINDS[f["kind"]], "bottom": "", "with": ""} for f in cc.check_item(key, [key.replace("setup/", "bottom/")], page)]
    if key.startswith("top/"):
        return [{**f, "kind": cc.KINDS[f["kind"]]} for f in cc.check_item(key, TOP_WITH, page)]
    if key.startswith(("shoes/", "socks/")):
        return [{**f, "kind": cc.KINDS[f["kind"]]} for f in cc.check_item(key, FEET_WITH, page)]
    return [{**f, "kind": cc.KINDS[f["kind"]], "bottom": key, "with": w} for w in BOTTOM_WITH for f in cc.check_item(w, [key], page)]


def moves(key, page):
    import motion_check
    other = "" if key.startswith("setup/") else "top/top001" if key.startswith("bottom/") else "bottom/bottom001"
    return [{"kind": MOVE_KINDS[f["kind"]], "pose": f"{f['label']}@{f['frame']}", "at": f["at"], "with": other}
            for _, found in motion_check.check([f"{key}+{other}" if other else key], page, shapes=True) for f in found if f["kind"] in MOVE_KINDS]


def worn(slot, base, files):
    """What is worn on the head, the back or in a hand, seen on the avatar: still (worn_check.py), and by a raised hand (hat_check.py)."""
    import hat_check
    import outfit_drafts
    import worn_check
    from catalog_model import Catalog
    here = outfit_drafts.stand_in(Catalog(), slot, base, files)
    with ThreadPoolExecutor(2) as pool:
        still = pool.submit(worn_check.look, here, slot, base)
        raised = pool.submit(hat_check.check, [f"{slot}/{base}"], 1, here) if slot in hat_check.SLOTS else None
        return [{**f, "pose": "대기"} for f in still.result()] + [
            {"kind": hat_check.KINDS[f["kind"]], "pose": "축하 · 만세@40", "at": [100, 70], "value": f["value"]} for f in (raised.result() if raised else [])]


def main(key, svg, out):
    out = Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    sys.path[:0] = [str(ROOT / "pipeline"), str(HERE)]
    import catalog_rig
    import outfit_drafts
    draft = out.parent / "draft.json"  # (none: a drawing looked at by hand)
    info = json.loads(draft.read_text()) if draft.exists() else {}
    base = info.get("base")
    slot = key.split("/")[0]
    with tempfile.TemporaryDirectory() as tmp:
        catalog_rig.WORK = Path(tmp) / "work"  # (never the folder other jobs write)
        if (out / "items.json").exists():  # (checked again, its pieces as the designer changed them: parts.json)
            items = json.loads((out / "items.json").read_text())
        else:
            items = [] if slot in outfit_drafts.WORN_ON else convert_setup(key, outfit_drafts.layer_files(out.parent, int(out.name[1:])), info.get("skirt")) if slot == "setup" else convert(key, Path(svg).resolve(), base)
            (out / "items.new").write_text(json.dumps(items, ensure_ascii=False))
            (out / "items.new").replace(out / "items.json")
        parts = json.loads((out / "parts.json").read_text()) if (out / "parts.json").exists() else {}
        print("converted", flush=True)
        if base:
            (out / "effect.json").write_text(json.dumps(effect(key, base, outfit_drafts.layer_files(out.parent, int(out.name[1:])), items, Path(tmp) / "effect"), ensure_ascii=False))
        if slot in outfit_drafts.WORN_ON:
            import worn_check
            found = worn(slot, base, outfit_drafts.layer_files(out.parent, int(out.name[1:])))
            (out / "checked.json").write_text(json.dumps({"worn": worn_check.VERSION}))
            (out / "found.json").write_text(json.dumps(found, ensure_ascii=False))
            return
        page = Path(tmp) / "index.html"
        page.write_text(page_with({"id": key, "name": key, "base": base, "items": items, "parts": parts}))
        with ThreadPoolExecutor(3) as pool:
            found = [f for job in [pool.submit(check, key, page) for check in (outline, combos, moves)] for f in job.result()]
    (out / "found.json").write_text(json.dumps(found, ensure_ascii=False))


if __name__ == "__main__":
    main(*sys.argv[1:4])
