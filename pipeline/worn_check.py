"""What is worn on the head, the face, the back or in a hand, looked at on the avatar: a 시안's check (tools/pose_rig_lab/draft.py) for
what parts v2 does not cut. Drawn still, in the rest pose, layer by layer as the catalog wears it, on one face of each 인상 and with a few
hats or hairs; what a picture can tell is measured, whether it is pretty or right is the designer's. docs/parts-v2.md 「입는 것 점검」.
The limits were set by the catalog's own items (main: what it says of them).

usage: worn_check.py [hat/headwear slot or slot/item ...]   -> what it finds in the catalog in use, an item a line
"""
import functools
import io
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import resvg_py
from PIL import Image
from scipy import ndimage

VERSION = 1  # raised when it looks for more: a 시안 checked before is to be checked again
SCALE = 4
W, H = 200 * SCALE, 280 * SCALE
SLOTS = ("hair", "headwear", "headitem", "faceitem", "facedeco", "beard", "bditem", "bddeco")
EYES, MOUTH, HANDS = ((78, 103), (101, 103)), (98.5, 120), ((80, 200), (120, 200))
# lab² or a share; see main
HOLE = (.35, 14)  # smaller is not seen, larger is meant (a handle)
BIT = (.05, 1.5)
COVERED, TOUCH, SEEN, BARE, EDGE = .45, 1.5, .12, 20, 1


@functools.lru_cache(256)
def _pixels(svg):
    img = Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=svg, width=W, height=H)))).convert("RGBA")
    return np.asarray(img.resize((W, H)) if img.size != (W, H) else img, dtype=np.uint8)[..., 3]


def _wears(catalog, selection, over=127):
    """[(slot, layer key, where it is drawn)] back to front. over: how opaque (a lens, a blush is seen through)."""
    return [(l.slot, l.layer_key, _pixels(l.svg.read_text(encoding="utf-8")) > over) for l in catalog.layers(selection)]


def _bare(layers):
    """The hair over a hat's edge, which the hat should cover."""
    hats = [(k, m) for s, k, m in layers if s == "headwear"]
    top = np.zeros((H, W), bool)
    top[:(60 if hats and hats[0][0] == "hood" else 75) * SCALE] = bool(hats)
    return top & _any(m for s, _, m in layers if s == "hair") & ~_any(m for _, m in hats)


def _any(layers):
    return functools.reduce(np.logical_or, layers, np.zeros((H, W), bool))


def _disc(x, y, r):
    yy, xx = np.ogrid[:H, :W]
    return (xx - x * SCALE) ** 2 + (yy - y * SCALE) ** 2 <= (r * SCALE) ** 2


def _spots(mask, least, most):
    """[(its area, its middle)] of each piece of a mask between two sizes."""
    label, n = ndimage.label(mask, np.ones((3, 3)))
    area = ndimage.sum_labels(mask, label, range(1, n + 1)) / SCALE ** 2
    at = [i + 1 for i, a in enumerate(area) if least <= a <= most]
    return [(float(area[i - 1]), [round(float(v) / SCALE, 1) for v in (x, y)]) for i, (y, x) in zip(at, ndimage.center_of_mass(mask, label, at), strict=True)]


def _holes(figure):
    """Where the background shows, closed in by the figure."""
    label, _ = ndimage.label(~figure)
    return ~figure & (label != label[0, 0])


def _when(worn, tries):
    """What is on besides, said only when it is not the first tried (found in that one, it shows in any)."""
    at = {k: v for k, v in worn.items() if tries[0].get(k) != v}
    return " · ".join([f"인상 {1 + [t['faceexpression'] for t in tries].index(v)} 얼굴에서" if k == "faceexpression" else f"{v} 모자를 쓰면" if k == "headwear" else f"{v} 머리에서" for k, v in at.items()])


def _of(catalog, slot, n):
    """n of a slot's items, spread over the list."""
    items = [i["id"] for i in catalog.slots.get(slot, {}).get("items", [])]
    return [items[i * len(items) // n] for i in range(min(n, len(items)))]


def _faces(catalog):
    """One face of each 인상."""
    return list({i.get("group"): i["id"] for i in reversed(catalog.slots["faceexpression"]["items"])}.values())[::-1]


def first(catalog):
    """What each is tried on first."""
    return {"faceexpression": _faces(catalog)[0], "hair": _of(catalog, "hair", 3)[0]}


def look(catalog, slot, item):
    """[{"kind", "at": [x, y], "size", "on": what it is seen with, "when": what of that is not the usual}], a kind and place once."""
    found = []

    def add(kind, at, size, worn):
        if not any(f["kind"] == kind and np.hypot(f["at"][0] - at[0], f["at"][1] - at[1]) < 4 for f in found):
            found.append({"kind": kind, "at": at, "size": round(size, 2), "on": worn or tries[0], "when": _when(worn or tries[0], tries)})
    hair, others = _of(catalog, "hair", 3), _of(catalog, "headwear", 4) if slot == "hair" else [None]
    tries = [{"faceexpression": f, "hair": hair[0]} for f in _faces(catalog)]
    tries += [{**tries[0], "hair": h} for h in hair[1:]] if slot in ("headwear", "headitem") else [{**tries[0], "headwear": h} for h in others if h]
    never = True
    for n, worn in enumerate(tries):
        on = {**worn, slot: item}
        layers = _wears(catalog, on)
        mine = [m for s, _, m in layers if s == slot]
        if not mine:
            continue
        never = False
        drawn, figure = _any(mine), _any(m for *_, m in layers)
        seen = np.zeros((H, W), bool)  # (of it, what nothing lies over)
        for s, _, m in layers:
            seen = (seen & ~m) | m if s == slot else seen & ~m
        without = {k: v for k, v in on.items() if k != slot}
        before = _holes(_any(m for *_, m in _wears(catalog, without)))
        new = _holes(figure) & ~ndimage.binary_dilation(before, iterations=2) & ndimage.binary_dilation(drawn, iterations=3)
        for area, at in _spots(new, *HOLE) if slot not in ("bditem", "bddeco") else []:  # (theirs: between an arm and the trunk, as it should)
            add("입은 틈", at, area, worn)
        if slot in ("hair", "headwear", "headitem", "facedeco"):
            for x, y in EYES:
                share = seen[_disc(x, y, 5)].mean()
                if share > COVERED:
                    add("눈을 가림", [x, y], float(share), worn)
        if slot in ("headwear", "headitem", "facedeco"):
            share = seen[_disc(*MOUTH, 4)].mean()
            if share > COVERED:
                add("입을 가림", list(MOUTH), float(share), worn)
        if slot in ("hair", "headwear"):
            bare = _bare(layers)
            if slot == "hair":  # (a hat open at the top shows any hair: what it shows of the catalog's is not this one's fault)
                bare &= ~_bare(_wears(catalog, {**on, "hair": hair[0]}))
            if bare.sum() / SCALE ** 2 > BARE:
                y, x = ndimage.center_of_mass(bare)
                add("모자 밖 머리", [round(float(x) / SCALE, 1), round(float(y) / SCALE, 1)], float(bare.sum()) / SCALE ** 2, worn)
        if n:
            continue  # (what does not hang on the face)
        drawn = _any(m for s, _, m in _wears(catalog, on, 12) if s == slot)
        if not drawn.any():
            add("거의 안 보임", [100, 100], 0, {})
            continue
        for area, at in _spots(drawn, *BIT):
            add("떨어진 조각", at, area, {})
        if slot in ("bditem", "bddeco") and seen.sum() < SEEN * drawn.sum():  # (on the face much is seen through, and lies under it)
            y, x = ndimage.center_of_mass(drawn)
            add("거의 안 보임", [round(float(x) / SCALE, 1), round(float(y) / SCALE, 1)], float(seen.sum() / drawn.sum()), {})
        if slot == "bddeco" and np.nonzero(drawn.any(1))[0][0] > 150 * SCALE and not any((drawn & _disc(x, y, 8)).sum() / SCALE ** 2 > TOUCH for x, y in HANDS):
            add("손에서 떨어짐", list(HANDS[0]), 0, {})
        ys, xs = np.nonzero(drawn)
        for off, at in ((xs.min() < EDGE * SCALE, [5, float(ys[xs.argmin()]) / SCALE]), (xs.max() >= W - EDGE * SCALE, [195, float(ys[xs.argmax()]) / SCALE]),
                        (ys.min() < EDGE * SCALE, [float(xs[ys.argmin()]) / SCALE, 5])):
            if off:
                add("캔버스 밖", [round(v, 1) for v in at], 0, {})
    if never:  # (nothing looked at is not nothing found)
        raise RuntimeError(f"{slot}/{item} is not drawn on the avatar")
    return found


def _one(task):
    from catalog_model import Catalog
    return task, look(Catalog(), *task)


def main(asked):
    from catalog_model import Catalog
    cat = Catalog()
    tasks = [(s, i["id"]) for s in SLOTS for i in cat.slots[s]["items"] if not asked or s in asked or f"{s}/{i['id']}" in asked]
    with ProcessPoolExecutor(8) as pool:
        for (slot, item), found in pool.map(_one, tasks):
            if found:
                print(f"{slot}/{item}", " · ".join(f"{f['kind']} {f['size']} {tuple(f['at'])}" for f in found), flush=True)
    print(len(tasks), "items")


if __name__ == "__main__":
    main(sys.argv[1:])
