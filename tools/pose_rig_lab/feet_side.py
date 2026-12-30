"""The shoes and the socks seen from the side, for a foot turned in a motion (`footL`, `footR`): the catalog's own drawing,
whose two feet point outward, its left one laid on the leg. Written to made/feet_side.json, which the page, the engine's
kit and the Lotties read: filled paths alone, no clip or mask left in them.

    AVATAR_CATALOG_DIR=<a catalog> .venv/bin/python tools/pose_rig_lab/feet_side.py

{"shoes/<id>": {"m": markup, "tip": how far the toe is from the ankle's middle, "shows": what of a foot shows in it: none (0),
some (1), all but its toe's end (2), "neck": its ankle's front, if not the page's}, "socks/<id>": {"m", "tip", "join": where the leg's own sock ends, "foot": m under it,
"under": [in a shoe that shows some, in one that shows all]}, "skin": [the bare foot in the same two]}

A one-piece outfit's own are cut out of its drawing (own_shoe), under "shoes/<setup>", with what of its sock shows in them.
"""
import json
import re
import sys
from pathlib import Path

import pathops

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "pipeline"), str(HERE)]
import build  # noqa: E402
import parts_v2_legs  # noqa: E402
import parts_v2_lottie as lottie  # noqa: E402
import catalog_store  # noqa: E402

MADE = HERE / "made" / "feet_side.json"
MIDDLE, ANKLE, LEG = 99.935, 93.6, 89.2  # px: between the catalog's two feet; its left ankle's middle; the page's
SOCK_WIDE, BOOT_WIDE, UNDER_WIDE = 1.06, 1.08, 1.03  # its ankle is narrower than the page's leg
BOOTS = ("shoes003", "shoes007", "shoes011", "shoes013")  # (up over the ankle)
SOME, WHOLE = ("shoes005", "shoes009", "shoes012", "shoes016", "shoes022"), ("shoes006", "shoes014", "shoes017", "shoes020", "shoes021")
SKIN = "M82.9 226V226.61L74.59 230.56C72.55 231.53 71.51 233.82 72.13 235.99C72.44 237.1 73.46 237.86 74.61 237.86H92.78C94.32 237.86 95.57 236.63 95.6 235.09L95.5 226Z"
BARE_FOOT = SKIN.replace("M82.9 226V", "M82.9 216V").replace("L95.5 226Z", "L95.5 226V216Z")  # (with nothing on: up the ankle too)
JOIN, JOINS = 227.2, {"socks012": 225.9, "socks018": 225.9}  # px: the front sock's leg ends and the side's foot begins (their patterns meet)
# (a shoe's opening: the foot in it no further out than its sides)
SKIN_IN, SOCK_IN = "M76.5 200H95.7V232H95.1V235.5H76.5Z", "M75.4 229L77.5 200H96V228L95.15 232V235H75.4Z"

# a one-piece outfit's: its shoe's own shapes are the lowest ones, those that begin over CUFF its clothes, a leg or a sock:
# of them only what is under the page's leg (LEG_END) or its sock's
CUFF, LEG_END, SOCK_END, GROUND, SOLE = 216.5, 225, 227, 229.5, 236  # px
WIDER = {f"setup0{n}": 1.2 for n in range(19, 24)}  # (their hems are wider than their shoes: the bare leg showed beside them)
NECK = {"setup030": 2.2, "setup031": 2.2, "setup032": 2.2, "setup057": 4}  # px: the same of a boot: its neck alone, so much further out, down to NECK_END
NECK_END = 228
BLACK = {"setup044": {"#F07816": "#4A4A4A"}}  # the colour its shoe has from the front (the user's choice, 2026-12-30: it changed as the foot turned)
NECK_X = {**dict.fromkeys(WIDER, 81), "setup030": 80, "setup031": 80, "setup032": 80, "setup057": 78.2}  # px: where their ankle's front is, the page's ANKLE_FRONT for the others
BARE = ("setup005", "setup006", "setup011", "setup029")  # a bare foot shows in them
THICK = {"setup061": 242, "setup062": 242}  # px: their soles go down under the ground, to here: drawn lower, as from the front
TRIM = {f"setup0{n}" for n in (*range(19, 24), 33, 34, 35, 57)}  # what is drawn over the shoe, laces, stripes, a cuff


def cut(path, *by):
    for d in by:
        path = lottie.combine(path, lottie.to_path(d), pathops.PathOp.INTERSECTION)
    return path


def left(svg, wide, heel=0, low=1):
    """The left foot's shapes on the page's left leg, `wide` times as wide, its heel `heel` px further back, `low` times as high from LEG_END down."""
    inner = re.sub(r"^.*?<svg[^>]*>|</svg>\s*$", "", svg, flags=re.S)
    m = f"matrix({wide} 0 0 {low} {LEG - ANKLE * wide + heel} {LEG_END * (1 - low)})"
    half = f'<defs><clipPath id="half"><path d="M50 150H{MIDDLE}V250H50Z"/></clipPath></defs>'
    leaves = lottie.Frame(f'<g transform="{m}">{half}<g clip-path="url(#half)">{inner}</g></g>').leaves
    return [{**leaf, "p": p} for leaf in leaves if list(p := lottie.simple(leaf["p"]))]


def side(leaves, *by):
    """(the shapes within `by` as markup, their box)"""
    out, box = [], None
    for leaf in leaves:
        p = cut(leaf["p"], *by)
        if not list(p):
            continue
        b = p.bounds
        box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
        fill = {"white": "#FFFFFF", "black": "#000000"}.get(leaf["fill"], leaf["fill"])
        out.append(f'<path d="{parts_v2_legs.d_of(p)}" fill="{fill}"' + (f' fill-opacity="{leaf["op"]:g}"' if leaf["op"] < 1 else "") + "/>")
    return "".join(out), box


def own_shoe(name, svg, front, sock):
    """A one-piece outfit's shoe; front, sock: its own ones from the front (build.py)."""
    wide = WIDER.get(name, BOOT_WIDE)
    leaves = left(svg, wide, (BOOT_WIDE - wide) * (MIDDLE - ANKLE), (237.9 - LEG_END) / (THICK[name] - LEG_END) if name in THICK else 1)
    top, low = (lambda leaf: leaf["p"].bounds[1]), (lambda leaf: leaf["p"].bounds[3])
    of_sock = lambda leaf: sock and sock["boot"] < LEG_END and leaf["fill"] == sock["fill"]
    own = [leaf for leaf in leaves if low(leaf) > SOLE and CUFF < top(leaf) < SOCK_END and not of_sock(leaf)]
    end, out = SOCK_END if sock else LEG_END, []
    for leaf in leaves:
        above = top(leaf) < CUFF or of_sock(leaf)
        if low(leaf) < GROUND and (top(leaf) < 200 or name == "setup018") or above and own and not sock or low(leaf) < (LEG_END - 3 if name in TRIM else LEG_END + 1):
            continue
        p = cut(leaf["p"], f"M50 {end}H150V250H50Z") if above or not own and top(leaf) < LEG_END else leaf["p"]
        if list(p) and (p.bounds[2] - p.bounds[0] > 0.5 or p.bounds[0] < 95):  # (not the line between the legs)
            out.append({**leaf, "p": p, "fill": BLACK.get(name, {}).get(leaf["fill"], leaf["fill"])})
    first = min((leaf for leaf in out if low(leaf) > GROUND), key=top)
    if not sock and (front["boot"] < min(map(top, out)) or name in NECK):  # (up under the clothes, as far as the front one goes)
        y = top(first)
        x0, _, x1, _ = cut(first["p"], f"M50 {y}H150V{y + .4}H50Z").bounds
        out_by, down = NECK.get(name, 0), NECK_END if name in NECK else y + .5
        first["p"] = lottie.combine(first["p"], lottie.to_path(f"M{x0 - out_by} {front['boot']}H{x1}V{down}H{x0 - out_by}Z"), pathops.PathOp.UNION)
    return out


def main():
    made = {"skin": [f'<path d="{parts_v2_legs.d_of(cut(lottie.to_path(SKIN), *by))}" fill="#F39F8D"/>' for by in ((SKIN_IN,), ())]}
    assets = catalog_store.active() / "assets"
    for f in sorted([*(assets / "shoes").glob("*.svg"), *(assets / "socks").glob("*.svg")]):
        slot, name, svg = f.parent.name, f.name.split(".")[0], f.read_text()
        if slot == "shoes":
            m, box = side(left(svg, BOOT_WIDE if name in BOOTS else 1))
            made[f"shoes/{name}"] = {"m": m, "tip": round(LEG - box[0], 2), "shows": 1 if name in SOME else 2 if name in WHOLE else 0}
        else:
            join = JOINS.get(name, JOIN)
            below = f"M50 {join - .2}H150V250H50Z"
            leaves, under = left(svg, SOCK_WIDE), left(svg, UNDER_WIDE)
            m, box = side(leaves)
            made[f"socks/{name}"] = {"m": m, "tip": round(LEG - box[0], 2), "join": join, "foot": side(leaves, below)[0],
                                     "under": [side(under, below, SOCK_IN)[0], side(under, below)[0]]}
    bare = [{"p": lottie.to_path(BARE_FOOT), "fill": "#F39F8D", "op": 1}]
    (m, box), foot = side(bare), side(bare, f"M50 {JOIN - .2}H150V250H50Z")[0]
    made["socks/none"] = {**{k: v.replace("/>", ' data-color="body"/>') for k, v in (("m", m), ("foot", foot))}, "tip": round(LEG - box[0], 2), "join": JOIN, "under": []}
    shoes, socks = build.shoes_v2(), build.socks_v2()
    for f in sorted((assets / "setup").glob("*.svg")):
        name = f.name.split(".")[0]
        if front := shoes.get(f"shoes/{name}"):
            m, box = side(own_shoe(name, f.read_text(), front, socks.get(f"socks/{name}")))
            made[f"shoes/{name}"] = {"m": m, "tip": round(LEG - box[0], 2), "shows": 2 if name in BARE else 0,
                                     **({"neck": NECK_X[name]} if name in NECK_X else {})}
    MADE.write_text("{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in made.items()) + "\n}\n")
    print(MADE, len(made), f"{MADE.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
