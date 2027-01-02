"""아이템별 Lottie of parts v2: a motion of every top, bottom and pair of shoes as Lotties of their own, which put on one
another by their bands draw the outfit the 리깅 테스트 page draws. An item is not drawn alike with every other (a top in a skirt
or over trousers, a shoe under a wide hem), so each is made once for every drawing it has, and release.json says with which
items each goes. docs/item-lottie-v2.md.

usage: item_lottie.py --motions squat st_wave --out DIR [--items top/top001 bottom/bottom001 shoes/shoes001] [--made FILE] [--check N]
       item_lottie.py --list [--made FILE]          the motions there are, JSON
"""
import argparse
import base64
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import zlib
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline"))
import numpy as np  # noqa: E402
import parts_v2_lottie as lottie  # noqa: E402
from app_paths import leave_with_parent, page_script  # noqa: E402
from catalog_scene import Catalog  # noqa: E402
from dotlottie import write_dotlottie  # noqa: E402

PAGE = Path(os.environ.get("AVATAR_RIG_PAGE") or ROOT / "catalog" / "rig_test" / "index.html")
VIEW = ROOT / "catalog" / "item_lottie"  # the page of the folder made
SLOTS = ("top", "bottom", "shoes")
SOCKS = "socks"
WHOLE = ("setup", "spitem")  # one-piece outfits: their own top, bottom, shoes and socks in one
WORN = ("base", "faceexpression", "hair", "headwear", "headitem", "faceitem", "beard", "facedeco")  # on the head, each layer of them at the catalog's own band
ONBODY = ("bditem", "bddeco")  # on the back, the body and the hands
FACE = "face001"     # the base's, one for all
MARKS = "head/marks"  # a motion's own marks over a head (stars, a vein), and what it draws round the figure (its effects)
HEAD = "head/sample"  # the page's own head, so that the folder's page shows a person
# The bands, from the back; what is drawn at one band is all one item's. Between a top's a leg goes: LEG again and again, each
# foot from a new start (LEGS on: a leg lifted in front of the body)
LEG = ("skin", "long sock", "cloth", "sock", "foot", "shoe")  # (foot: the bare foot in a shoe, in the sock's colour with one on)
UNDER = 0.5  # over a foot's band: what shows of a sock in a shoe seen from the side, with its own pattern, the sock's
BARE = "socks/none"  # a bare foot (item_frames.js): a sock worn without shoes alone
LEG_OF = ("bottom", "socks", "bottom", "socks", "shoes", "shoes")
EFFECTS_BACK, EFFECTS_FRONT = -3000, 6000  # a motion's effects: behind all there is, over it
BACK, ARMS_BEHIND, BODY, TUCK, ARMS, FRONT, ARMS_OVER, FRONT_OVER = -1, 0, 100, 100.25, 200, 300, 4000, 5000  # (the waist a top is tucked into: under what is on the body)
WORN_BACK, WORN_FRONT = -1000, 1000  # of what is on the head, + the catalog's band: behind the body, over it; what is on the back is as far again behind
ON_BODY = {"bditem": 101, "bddeco": 102}  # on the body itself; confetti: 103
LATE = 50            # over its band: the forearm drawn last, for what the other hand holds to lie under it
# what is in a hand: its arm's band + the catalog's / 1000 (what the hand closes round: as much over the band under it), a bddeco a hair over a bditem (a sack) of the same band
BEHIND = 0.25        # the arms behind the body, under the legs' 1: each upper arm drawn after its own hand is so much over it, and the other hand after that again (what is in a hand is / 4 there)
BODY_BAND = 135      # the page's: a layer of the catalog under it lies behind the body
SPITEM_BACK = 45     # the catalog's: what a special item has behind the head, over the back hair
SAMPLES = 11         # drawings of a motion two items are tried together in, and one of each order the pieces are drawn in (five missed the bottom of a squat)
OFF, WIDE = 40, 3    # 0-255: a pixel is another colour; px: a place that wide off is seen, a thinner one is an edge
SLIGHT = 20          # so many such places are let be (a hem 1-2 px lower): under it a top was split in 3.6 kinds for 2.1, over it in no fewer
WORKERS = max(2, min(8, (os.cpu_count() or 4) - 2))


# ---------------------------------------------------------------- a drawing, taken apart
def owner(leaf):
    """The slot a painted shape belongs to; None: the marks where the head goes."""
    ids, g = {k[1] for k in leaf["key"]}, leaf["g"] or ""
    if g.startswith("live"):
        return None
    if g.startswith("effect-"):
        return "effects"
    if any((i or "").startswith("own-worn~") for i in ids):
        return "worn"
    if ids & {"own-head", "own-back"}:
        return "head"
    if "own-sock" in ids and "own-foot" not in ids:
        return SOCKS
    if any(k[0] == "g" and k[3] for k in leaf["key"]):
        return "shoes"
    return "bottom" if ids & {"own-legs", "own-tuck"} or g.startswith(("thigh", "calf", "pelvis")) else "top"


def slot_at(band):
    """Whose a band is (a one-piece outfit's are the top's)."""
    if band in (BACK, FRONT, FRONT_OVER, EFFECTS_BACK, EFFECTS_FRONT):
        return "head"
    if band == TUCK:
        return "bottom"
    if band > 1 and band % 1 == UNDER:
        return SOCKS
    if band < BACK or band % 1 and band % BEHIND or BODY < band <= BODY + len(LEG) or WORN_FRONT <= band < ARMS_OVER:
        return "worn"
    return "top" if band % 100 == 0 or 0 < band < 1 or band in (ARMS + LATE, ARMS_OVER + LATE) else LEG_OF[(band - 1) % 100 % len(LEG)]


def split(markup, slots, roles, worn=None):
    """{band: its shapes} of these slots in a drawing of the page; worn: what an avatar has on it is put there, {a name of
    worn_of: {band: its shapes}}."""
    out, body, at, foot = defaultdict(list), False, 0, None  # (at: the leg band before, foot: that foot's side)
    one = len(slots) == 1 and slots[0] in ("head", "marks", *WHOLE)  # (the rest only as under the head or, an arm or a 변기, over it)

    def leg(place, side):
        """The band of a leg's piece: the next one up with this place in LEG, the other foot's from a new start."""
        nonlocal at, foot
        place, start = LEG.index(place) + 1, at - (at % 100 - 1) % len(LEG) - 1 if at % 100 else at
        if start + place < at or side and foot and side != foot:
            start, foot = start + len(LEG), None
        at, foot = start + place, side or foot
        return at

    def behind(ids):
        """The band of an arm behind the body: the one before, or the next one up."""
        last = max((band for band in out if 0 <= band < 1), default=ARMS_BEHIND)
        return last + BEHIND if "own-upper" in ids and last % (2 * BEHIND) == 0 or "own-late" in ids and last == BEHIND else last

    leaves = [leaf for leaf in lottie.Frame(markup, roles).leaves if owner(leaf)]
    drawn_in = [i for i, leaf in enumerate(leaves) if owner(leaf) != "effects"]
    for i, leaf in enumerate(leaves):
        if owner(leaf) == "effects":
            out[EFFECTS_FRONT if drawn_in and i > drawn_in[0] else EFFECTS_BACK].append(leaf)
    leaves = [leaves[i] for i in drawn_in]
    calves, socks, before = {leaf["g"] for leaf in leaves if (leaf["g"] or "").startswith("calf")}, 0, None
    for leaf in leaves:
        slot, ids = owner(leaf), {k[1] for k in leaf["key"]}
        side = next((k[3] for k in leaf["key"] if k[0] == "g" and k[3]), None)
        legs, long = not one and slot in ("bottom", "shoes", SOCKS) and "own-tuck" not in ids, "own-legs" in ids
        place = legs and ("under" if "own-under" in ids else ("long sock" if long else "sock") if slot == SOCKS else "foot" if "own-foot" in ids else "shoe" if slot == "shoes" else "skin" if long else "cloth")
        socks += place == "sock" and before != "sock"
        before = place
        calves.discard(leaf["g"])
        if slot == "worn":
            if "own-head" in ids:
                out[FRONT]
            if worn is not None:
                _, kind, name, at_ = next(i for i in ids if (i or "").startswith("own-worn~")).split("~")
                arm = ARMS_OVER if FRONT in out else ARMS if body else BODY if at or BODY in out else behind(ids)
                arm += LATE * (arm >= ARMS and ("own-late" in ids or arm + LATE in out))
                band = (ON_BODY.get(kind, 103) if at_ == "torso" else round(arm + (float(at_[4:]) / 1000 + 1e-4 * (kind == "bddeco") - (at_[:4] == "grip")) * (BEHIND if arm < 1 else 1), 6) if at_[:4] in ("hand", "grip") else 2 * WORN_BACK + int(at_[4:]) if at_.startswith("back")
                        else int(at_) + (WORN_BACK if int(at_) < BODY_BAND else WORN_FRONT))
                worn[name][band].append(leaf)
            continue
        if slot == "head":
            band = BACK if "own-back" in ids else FRONT_OVER if ARMS_OVER in out or ARMS_OVER + LATE in out or slots[0] == "marks" else FRONT
        elif one or slot == "top":
            body = body or leaf["g"] == "torso"
            if one:  # (a setup's arms apart, for what is in the hands, and all that is drawn after them with them)
                limb = slots[0] == "setup" and slot == "top" and leaf["g"] != "torso"
                band = ARMS if ARMS in out or ARMS + LATE in out or limb and body else behind(ids) if limb and BODY not in out else BODY
            else:
                band = BODY if leaf["g"] == "torso" else ARMS if body else BODY if at else behind(ids)
            band = ARMS_OVER if FRONT in out else band
            band += LATE * (band >= ARMS and ("own-late" in ids or band + LATE in out))
        elif not legs:
            band = TUCK
        else:
            if FRONT in out:
                raise ValueError("다리와 신발이 겹치는 순서가 달라 나누지 못했습니다")
            if body and at < BODY:  # (a leg lifted in front of the body: what of the top is drawn before it lies under it)
                out[BODY] += out.pop(ARMS, []) + out.pop(ARMS + LATE, [])
                at, foot = BODY + len(LEG), None
            if place == "skin" and at % 100 and LEG[(at % 100 - 1) % len(LEG)] == "long sock":  # (a lifted leg's calf after its thigh's sock: the same leg)
                band = at - 1
            elif place == "sock" and len(calves) > 2 - socks:  # (its trousers' calf is still to come, bottom006's: under it, which lies where it does without a sock)
                band = at - (at % 100 - 1) % len(LEG) + 1 + len(LEG) * (LEG[(at % 100 - 1) % len(LEG)] not in LEG[:3])
            else:
                band = leg("foot", side) + UNDER if place == "under" else leg(place, side)
        out[band].append(leaf)
    return {band: lottie.merged(out[band]) for band in sorted(out) if (slots[0] if slots[0] in WHOLE and slot_at(band) != "head" else slot_at(band)) in (("head",) if slots[0] == "marks" else slots)}


def split_worn(markup, roles, whole=False):
    """{a name of worn_of: {band: its shapes}} of what an avatar has on it; whole: over a one-piece outfit."""
    out = defaultdict(lambda: defaultdict(list))
    split(markup, WHOLE[:1] if whole else SLOTS, roles, out)
    for of in out.values():  # (a glove's copy in front, coming in with its hand's: whole at once over the same glove, or the bare hand showed through)
        under, over = ([leaf for band in of if band % 1 and (band >= ARMS_OVER - 1) == front for leaf in of[band]] for front in (False, True))
        if over and max((leaf["op"] for leaf in under), default=0) >= 0.999:
            whole_op = {}
            for leaf in under:
                whole_op[leaf["fill"]] = max(leaf["op"], whole_op.get(leaf["fill"], 0))
            for leaf in over:
                leaf["op"] = whole_op.get(leaf["fill"], leaf["op"])
    return {name: {band: lottie.merged(of[band]) for band in of} for name, of in out.items()}


def place_of(line, roles, whole):
    """Where the things an avatar has on it lie in some drawings: (whose and at which bands, their corners)."""
    at = [(i, name, band, leaf["p"].bounds) for i, m in enumerate(json.loads(line)) for name, of in sorted(split_worn(m, roles, whole).items()) for band in sorted(of) for leaf in of[band]]
    return [a[:3] for a in at], [v for a in at for v in a[3]]


def file_of(layers, last, name):
    """A Lottie of (name, groups) layers, the front one first."""
    zero = {"a": 0, "k": [0, 0, 0]}
    return {"v": "5.7.0", "fr": lottie.FPS, "ip": 0, "op": last, "w": lottie.CANVAS[0], "h": lottie.CANVAS[1], "nm": name, "ddd": 0, "assets": [],
            "layers": [{"ddd": 0, "ind": i + 1, "ty": 4, "nm": nm, "sr": 1, "ks": {"o": {"a": 0, "k": 100}, "r": {"a": 0, "k": 0},
                        "p": zero, "a": zero, "s": {"a": 0, "k": [100, 100, 100]}}, "ao": 0, "shapes": groups, "ip": 0, "op": last, "st": 0, "bm": 0}
                       for i, (nm, groups) in enumerate(layers)]}


def groups_of(frames, roles):
    """The shapes of one band, a list a frame, as a layer's groups."""
    last = len(frames) - 1
    return [lottie.group_of(run, last, roles) for track in lottie.tracks_of(frames) for run in lottie.runs_of(track)][::-1]


def drawn(data, frames):
    """Frames of a Lottie on white."""
    from PIL import Image
    from rlottie_python import LottieAnimation
    made, out = LottieAnimation.from_data(json.dumps(data)), []
    for f in frames:
        im = made.render_pillow_frame(f).convert("RGBA")
        white = Image.new("RGBA", im.size, "white")
        white.alpha_composite(im)
        out.append(np.asarray(white.convert("RGB")))
    return np.stack(out)


def apart(a, b):
    """How many places WIDE px square are wholly another colour, in the frame with the most."""
    d = np.pad((np.abs(a.astype(np.int16) - b).max(3) > OFF).cumsum(1, np.int32).cumsum(2, np.int32), ((0, 0), (1, 0), (1, 0)))
    w = WIDE
    return int(((d[:, w:, w:] - d[:, :-w, w:] - d[:, w:, :-w] + d[:, :-w, :-w]) == w * w).sum((1, 2)).max())


# ---------------------------------------------------------------- in a process of its own
def pieces(line, roles, slots=(*SLOTS, SOCKS)):
    """A job's drawings, each {band: groups} of these slots, packed."""
    parts = [split(m, slots, roles) for m in json.loads(line)]
    return zlib.compress(json.dumps([{band: groups_of([shapes, shapes], roles) for band, shapes in p.items()} for p in parts]).encode(), 1)


def alike(slot, worn):
    """[(partner, pieces of the item worn with it)] -> [[partners the item is drawn alike with]]: with each it is tried
    as it is drawn with the first of a kind, the rest of the outfit on it: what the rest hides is no difference."""
    its = lambda band: slot_at(json.loads(band)) == slot
    legs = lambda now: [{band for band in n if its(band) and 1 <= float(band) < BODY} for n in now]  # (a sock and a shoe find each other by these: put alike in another leg's, the sock lay over the shoe)

    def picture(drawings):
        data = file_of([], len(drawings), "tried")
        for i, bands in enumerate(drawings):
            for band in sorted(bands, key=float, reverse=True):
                layer = file_of([(band, bands[band])], 1, "")["layers"][0]
                if slot == SOCKS and its(band):  # (a dark sock lying over dark trousers was taken for alike)
                    layer = dyed(layer, "#FF00FF")
                data["layers"].append({**layer, "ind": len(data["layers"]) + 1, "ip": i, "op": i + 1})
        return drawn(data, range(len(drawings)))
    kinds = []
    for partner, packed in worn:
        now = json.loads(zlib.decompress(packed))
        true = picture(now)
        for first, partners in kinds:
            if legs(now) == legs(first) and apart(true, picture([{**{k: g for k, g in n.items() if not its(k)}, **{k: g for k, g in f.items() if its(k)}} for n, f in zip(now, first)])) <= SLIGHT:
                partners.append(partner)
                break
        else:
            kinds.append((now, [partner]))
    return [partners for _, partners in kinds]


def write_item(line, slot, stem, out, motion, roles):
    """The item's part of a whole motion, a .lottie a band and the same for the folder's page -> its parts for release.json."""
    return written([split(m, (slot,), roles) for m in json.loads(line)], slot, stem, out, motion, roles)


def write_worn(line, worn, out, motion, roles, whole=False):
    """The same of many things an avatar has on it at once ({a name of worn_of: (its slot, its stem)}): {name: its parts}."""
    frames = [split_worn(m, roles, whole) for m in json.loads(line)]
    return {name: written([f.get(name, {}) for f in frames], slot, stem, out, motion, roles) for name, (slot, stem) in worn.items()}


def loops():
    """{"spitem/<id>": its own motion} of the special items the designer animated (spitem_loop.py)."""
    return {f"spitem/{f.stem}": json.loads(f.read_text())["loop"] for f in sorted((Path(__file__).parent / "spitems_v2").glob("*.json"))}


def write_loop(key, loop, out, roles):
    """Such an item's parts, once for every motion: they play round by themselves ("loop": their frames), beside the outfit's."""
    def drawn_at(layer, f):
        of = lambda v: v[f] if isinstance(v, list) else v
        svg = "".join(f'<g id="loop-{layer}-{i}" transform="matrix({" ".join(map(str, p["m"][f] if "m" in p else (1, 0, 0, 1, 0, 0)))})" opacity="{p["o"][f] if "o" in p else 1}">{of(p["svg"])}</g>' for i, p in enumerate(loop[layer]))
        return lottie.merged(lottie.Frame(svg.replace('fill="#F39F8D"', 'fill="#F39F8D" data-color="body"'), roles).leaves)
    frames = [{WORN_BACK + SPITEM_BACK: drawn_at("back", f), ARMS_OVER: drawn_at("front", f)} for f in [*range(loop["frames"]), 0]]
    slot, name = key.split("/")
    return [{**p, "loop": loop["frames"]} for p in written(frames, slot, name, out, "loop", roles)]


def written(parts, slot, stem, out, motion, roles):
    import lottie_compat
    made, listed = [], []
    for band in sorted({band for p in parts for band in p if p[band]}):
        data = file_of([(slot, groups_of([p.get(band, []) for p in parts], roles))], len(parts) - 1, f"{stem}.{band}")
        off = lottie_compat.problems(data)
        if off:
            raise ValueError(f"{stem}: iOS · Android에서 다르게 재생될 부분이 있습니다: {'; '.join(off)}")
        file = f"lottie/{motion}/{stem}.{str(band).replace('.', '_')}.lottie"
        listed.append({"band": band, "file": file, "bytes": write_dotlottie(out / file, data)})
        made.append([band, base64.b64encode(zlib.compress(json.dumps(data, separators=(",", ":")).encode(), 9)).decode()])
    page = out / "data" / motion / f"{stem}.js"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(f"PARTS[{json.dumps(f'{motion}/{stem}')}]={json.dumps(made, separators=(',', ':'))}")
    return listed


def opened(page):
    """[band, animation] of a preview page's copy (written's; the page opens it the same way)."""
    return [(band, json.loads(zlib.decompress(base64.b64decode(packed)))) for band, packed in json.loads(page.read_text().partition("=")[2])]


def dyed(data, colour):
    """A bare foot in a shoe in the colour of the sock on it."""
    rgb = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    paint = lambda x: ({**{k: paint(v) for k, v in x.items()}, **({"c": {"a": 0, "k": [*rgb, 1]}} if x.get("ty") == "fl" else {})} if isinstance(x, dict)
                       else [paint(v) for v in x] if isinstance(x, list) else x)
    return paint(data)


def is_foot(band):
    return band % 1 == 0 and slot_at(band) == "shoes" and LEG[(band - 1) % 100 % len(LEG)] == "foot"


def stack_off(line, files, out, roles, sock=None):
    """The parts of an outfit put on one another against the outfit as the page draws it: the places off (apart)."""
    whole = lottie.build(json.loads(line), "whole", roles)
    layers = []
    for file in files:
        layers += [(band, dyed(data, sock) if sock and is_foot(band) else data) for band, data in opened(out / file)]
    stacked = file_of([(str(band), data["layers"][0]["shapes"]) for band, data in sorted(layers, key=lambda x: -x[0])], whole["op"], "stack")
    frames = range(0, whole["op"], 6)
    return apart(drawn(whole, frames), drawn(stacked, frames))


# ---------------------------------------------------------------- the page and the processes
class PageStopped(RuntimeError):
    pass


def page_lines(made, jobs, avatars=None):
    """item_frames.js's lines, one a job (jobs None: one line, the motions there are)."""
    with tempfile.TemporaryDirectory() as folder:
        asked = Path(folder) / "asked.json"
        asked.write_text(json.dumps({"made": made, "jobs": jobs, "avatars": {name: avatars[name] for name in {j[6] for j in jobs if j[6:]}} if avatars else {}}))
        p = subprocess.Popen([*page_script("item_frames.js"), str(PAGE.resolve()), str(asked)], cwd=ROOT / "tools", stdout=subprocess.PIPE, text=True)
        try:
            yield from p.stdout
            if p.wait():
                raise PageStopped(f"item_frames.js stopped ({p.returncode})")
        finally:
            if p.poll() is None:  # (what read it failed)
                p.kill()
                p.wait()


def motions_of(made=()):
    return json.loads(next(page_lines(list(made), None)))


def feet_facts():
    """({a sock: its colour}, {a shoe: how much of the foot in it shows from the side (feet_side.py)})"""
    return [json.loads(line) for line in list(page_lines([], None))[1:]]


def each(pool, made, jobs, work, tell, avatars=None):
    """[work(the drawings' line, *args)] of the jobs [(what item_frames.js draws, args)], WORKERS Chromes at once."""
    out = [None] * len(jobs)

    def some(at):
        while at:
            left = list(at)
            try:
                for line in page_lines(made, [jobs[i][0] for i in at], avatars):
                    out[left[0]] = pool.submit(work, line, *jobs[left[0]][1]).result()
                    left.pop(0)
                    tell()
            except PageStopped as e:  # (a Chrome that died on the way: the rest is asked of a new one)
                if len(left) == len(at):
                    raise
                print(f"{e}: {len(left)} left, asked again", file=sys.stderr, flush=True)
            at = left
    with ThreadPoolExecutor(WORKERS) as threads:
        list(threads.map(some, [at for n in range(WORKERS) if (at := range(n, len(jobs), WORKERS))]))
    return out


def orders(line):
    """The frames of a job's drawings by the order the pieces are drawn in."""
    drawn_in = {}
    for i, markup in enumerate(json.loads(line)[:-1]):
        drawn_in.setdefault(tuple(split(markup, ("head", *SLOTS, SOCKS), ())), []).append(i)
    return list(drawn_in.values())


def samples_of(pool, made, frames, outfits, tell=lambda: None):
    """The frames of a motion two items are tried in: a leg is lifted for a moment, which an even spread went past, and
    in some trousers alone it lies under its shoe then: every one of these outfits has each order of its own among them."""
    # (the first too: what a hand holds may show at the rest alone, gone while the arms move)
    some = {0} | {round(frames * (i + 1) / (SAMPLES + 1)) for i in range(SAMPLES)}
    for drawn_in in each(pool, made, [(outfit, ()) for outfit in outfits], orders, tell):
        some |= {of[len(of) // 2] for of in drawn_in if some.isdisjoint(of)}
    return sorted(some)


def worn_of(worn):
    """{a name: (its slot, its item, the selection it is drawn in, how a hat covers the hair)} of what goes on the head and the body."""
    catalog = Catalog()
    covers = {h["id"]: [t.removeprefix("covers:") for t in h.get("tags", []) if t.startswith("covers:")] for h in catalog.raw["slots"]["headwear"]["items"]}
    out = {}
    for key in worn:
        slot, item = key.split("/")
        if slot == "hair":  # (as a hat leaves it: whole, its front pressed down, none behind either)
            for i, how in enumerate(sorted({tuple(c) for c in covers.values()} | {()}, key=len)):
                hat = next((h for h, c in covers.items() if tuple(c) == how), None) if how else None
                out[f"{item}.{'abc'[i]}"] = (slot, item, {"hair": item, **({"headwear": hat} if hat else {})}, list(how))
        else:
            out[item] = (slot, item, {} if slot == "base" else {slot: item}, None)
    return out, covers


RIGS = {}  # (a process's own, with the folder of their scenes: the studio may be making the same ones in its)


def avatars_of(selections, motion):
    """{name: {the studio motion its face is of (or, JSON, the one the motion steers itself), "idle" for none: what the page lays on the head}}, of {name: (selection,
    the slot kept, None: all)}; a kept slot's layers say the name for the item."""
    import catalog_rig
    import parts_v2_avatar
    catalog, motion, out = Catalog(), motion or "idle", {}
    if not RIGS:
        RIGS.update(folder=tempfile.TemporaryDirectory(), box=catalog_rig.reference_head_box(catalog), rigs={})
        parts_v2_avatar.WORK = Path(RIGS["folder"].name)
    motions, wind = catalog_rig.all_motions(), None
    if motion in motions:
        move = motions[motion]
    else:
        import motion_v2
        steered = motion_v2.clean_face(json.loads(motion))
        move = parts_v2_avatar.made_face(steered, motions)
        wind = parts_v2_avatar.made_wind(steered, move.frames)
    for name, (selection, slot) in selections.items():
        got = parts_v2_avatar.avatar(catalog, selection, move, RIGS["box"], RIGS["rigs"], wind)
        out[name] = {motion: {**got, "layers": [layer if slot is None else {**layer, "item": name} for layer in got["layers"] if slot in (None, layer["slot"])]}}
    return out


def items_of():
    """{slot: its items}: the page's (v2_items.json: beside the repository's page, not the app's own copy of it), the one-piece outfits' halves left out."""
    ids = json.loads((ROOT / "catalog" / "rig_test" / "v2_items.json").read_text())
    raw = Catalog().raw
    return {**{slot: sorted(i for i in ids if re.fullmatch(rf"{slot}/{slot}\d+", i)) for slot in (*SLOTS, *WHOLE, SOCKS)},
            "worn": [f"base/{FACE}", *(f"{slot}/{i['id']}" for slot in (*WORN[1:], *ONBODY) for i in raw["slots"][slot]["items"])]}


def parts_for(items, motion, top, bottom="", shoes="", socks="", head=None, covered=()):
    """The parts that draw an outfit in a motion, as an app picks them from release.json: {"slot/item": its parts}.
    head: what is on the head (None: the sample's); covered: what a hat on it covers of the hair."""
    partner = {"head": bottom or top, "top": bottom, "bottom": top, "shoes": bottom, SOCKS: bottom}
    goes = lambda kind, slot: (kind["with"] is None or partner[slot] in kind["with"]) and shoes in kind.get("shoes", [shoes]) and kind.get("alone", shoes == "none") == (shoes == "none") and set(kind.get("covered", covered)) == set(covered)
    worn = {**dict.fromkeys([HEAD] if head is None else [MARKS, *head], "head"), top: "top", bottom: "bottom", shoes: "shoes", socks: SOCKS}  # (or a one-piece outfit in the top's place)
    return {key: next(kind["parts"] for kind in items[key][motion] if goes(kind, slot)) for key, slot in worn.items() if key not in ("", "none")}


def build(motions, out, made=(), items=None, check=0, tell=print):
    """Write the release into the folder `out` -> release.json's object, written last: a folder that has it is whole.
    check: this many outfits a motion are put together again and compared with the page's drawing."""
    out, made, roles = Path(out), list(made), tuple(Catalog().bindings)
    items = items or items_of()
    tops, bottoms, shoes = (items[slot] for slot in SLOTS)
    socks = [*(items.get(SOCKS) or []), BARE]
    feet = [(s, "") for s in shoes] + [("none", k) for k in socks[:1]]  # (what a hem is tried on: socks alone too)
    known = {m["name"]: m for m in motions_of(made)}
    if unknown := [m for m in motions if m not in known]:
        raise ValueError(f"없는 모션입니다: {', '.join(unknown)}")
    onhead, covers = worn_of(items.get("worn", ()))
    rounds = {key: write_loop(key, loop, out, roles) for key, loop in loops().items() if key in items.get("spitem", ())}
    listed, off, (colours, shows) = defaultdict(dict), [], feet_facts()
    with ProcessPoolExecutor(WORKERS) as pool:
        for n, motion in enumerate(motions):
            def steps(what, total):
                done = iter(range(1, total + 1))
                return lambda: tell(f"  {next(done)}/{total} 모션 {n + 1}/{len(motions)} {what}")

            def put_on(what, i, goes, on):
                """What goes on the head or the body, made on the outfit `on`, its i-th kind."""
                tried = [((*on, motion, 0, "", f"{what}{n}"), ({name: (onhead[name][0], f"{name}.{i + 1}") for name in names}, out, motion, roles, not on[1])) for n, names in enumerate(shared[what])]
                for got in each(pool, made, tried, write_worn, steps({"head": "머리 만들기", "body": "든 것 만들기"}[what], len(tried)), avatars):
                    for name, parts in got.items():
                        slot, item, _, covered = onhead[name]
                        listed[f"{slot}/{item}"].setdefault(motion, []).append({**goes, **({} if covered is None else {"covered": covered}), "parts": parts})
            # every item with each other one that can change it, in a few of the motion's drawings
            face, avatars, shared = known[motion]["face"], {}, {}
            for on, names in (("head", [n for n in onhead if onhead[n][0] in WORN]), ("body", [n for n in onhead if onhead[n][0] in ONBODY])):
                shares = defaultdict(list)
                for name in names:  # (a hair's three in one share: they are rigged once)
                    shares[onhead[name][:2]].append(name)
                shares = [[name for names in list(shares.values())[n::3 * WORKERS] for name in names] for n in range(3 * WORKERS)]
                shares = shared[on] = [names for names in shares if names]
                for share, of in enumerate(pool.map(avatars_of, [{**{name: (onhead[name][2], onhead[name][0]) for name in names}, "": ({}, "base")} for names in shares], [face] * len(shares))):
                    (moved, first), = of.pop("").items()  # (a share is drawn at once, one body and, for what is raised over it, one face under all of it)
                    avatars[f"{on}{share}"] = {moved: {**first, "layers": [layer for got in ({"": {moved: first}}, of) for g in got.values() for layer in g[moved]["layers"]]}}
            if onhead:
                avatars["marks"] = {face or "idle": {"frames": 0, "skin": None, "layers": []}}
            if shared["body"]:  # (one of each way a thing is held, to see where the outfits have their hands)
                moved, first = next(iter(avatars["body0"].items()))
                ways = {(layer["bone"], layer["held"]): layer["item"] for n in range(len(shared["body"])) for layer in avatars[f"body{n}"][moved]["layers"] if layer["item"]}
                avatars["ways"] = {moved: {**first, "layers": [layer for n in range(len(shared["body"])) for layer in avatars[f"body{n}"][moved]["layers"] if layer["item"] in ways.values() or not n and not layer["item"]]}}
            some = samples_of(pool, made, known[motion]["frames"], [(tops[0], b, shoes[0], motion, 0) for b in bottoms], steps("순서 비교", len(bottoms)))
            jobs = [((t, b, s, motion, some), (roles,)) for t in tops for b in bottoms for s in (shoes if t == tops[0] else shoes[:1])]
            jobs += [((tops[0], b, s, motion, some, k), (roles,)) for b in bottoms for s, k in feet if k]
            seen, shod = defaultdict(list), defaultdict(list)
            for ((t, b, s, *_), _), got in zip(jobs, each(pool, made, jobs, pieces, steps("모양 비교", len(jobs)))):
                if s == shoes[0]:
                    seen["top", t].append((b, got))
                    seen["bottom", b].append((t, got))
                if t == tops[0]:
                    if s != "none":
                        seen["shoes", s].append((b, got))
                    shod[b].append((s, got))
            # then each drawing it has, in the whole motion, with the first of the partners it goes with
            jobs, kinds = [], []
            wholes = [i for slot in WHOLE for i in items.get(slot, ())]
            worn = {**{b: (tops[0], b, shoes[0]) for b in bottoms}, **{w: (w, "", "") for w in wholes}}
            lean = [((*of, motion, some), (roles, ("head",))) for of in worn.values()]  # (the body leans less in a long outfit, its head with it)
            heads = alike("head", list(zip(worn, each(pool, made, lean, pieces, steps("머리 비교", len(lean))))))
            for i, partners in enumerate(heads):
                goes, on = {"with": partners if len(heads) > 1 else None}, worn[partners[0]]
                jobs.append(((*on, motion, 0), ("head", f"sample.{i + 1}", out, motion, roles)))
                kinds.append((HEAD, goes))
                if onhead:
                    jobs.append(((*on, motion, 0, "", "marks"), ("marks", f"marks.{i + 1}", out, motion, roles)))
                    kinds.append((MARKS, goes))
                put_on("head", i, goes, on)
            if shared["body"]:
                places = []  # (the hands go with the outfit: a long one's arms hang otherwise, a special item has none)
                tried = [((*of, motion, some, "", "ways"), (roles, not of[1])) for of in worn.values()]
                for partner, (whose, at) in zip(worn, each(pool, made, tried, place_of, steps("손 비교", len(tried)), avatars)):
                    same = next((p for p in places if p[0] == whose and np.allclose(p[1], at, atol=0.3)), None)
                    same[2].append(partner) if same else places.append((whose, at, [partner]))
                for i, (_, _, partners) in enumerate(places):
                    put_on("body", i, {"with": partners if len(places) > 1 else None}, worn[partners[0]])
            shod = dict(zip(shod, pool.map(alike, ["bottom"] * len(shod), shod.values())))  # (a hem lies otherwise on some shoes)
            for (slot, item), found in zip(seen, pool.map(alike, [slot for slot, _ in seen], seen.values())):
                name = item.split("/")[-1]
                hems = shod[item] if slot == "bottom" else [shoes]
                for i, (partners, on) in enumerate((p, on) for p in found for on in hems):
                    worn = {"top": (item, partners[0], shoes[0]), "bottom": (partners[0], item, on[0]), "shoes": (tops[0], partners[0], item)}[slot]
                    jobs.append(((*worn, motion, 0, *(socks[:1] if worn[2] == "none" else [])), (slot, f"{name}.{i + 1}", out, motion, roles)))
                    kinds.append((f"{slot}/{name}", {"with": partners, **({"shoes": on} if len(hems) > 1 else {})}))
            # a sock with every bottom, in shoes (left out of the picture: which pair it is changes only what they hide) and alone
            # (feet turned to the side: one of each kind of shoe that shows as much of it)
            open_ = defaultdict(list)
            for s in shoes:
                open_[shows.get(s, 0) if known[motion]["turns"] else 0].append(s)
            ways = [(k, s) for k in socks for s in ([of[0] for of in open_.values()] if k != BARE else []) + ["none"]]
            tried = [((tops[0], b, s, motion, some, k), (roles, ("top", "bottom", SOCKS))) for k, s in ways for b in bottoms]
            got, many = each(pool, made, tried, pieces, steps("양말 비교", len(tried))), len(bottoms)
            found = pool.map(alike, [SOCKS] * len(ways), [list(zip(bottoms, got[i:i + many])) for i in range(0, len(got), many)])
            for i, of in enumerate(found):
                (item, on), alone = ways[i], ways[i][1] == "none"
                only = {} if alone or len(open_) == 1 else {"shoes": next(of for of in open_.values() if on in of)}
                for j, partners in enumerate(of):
                    jobs.append(((tops[0], partners[0], on, motion, 0, item), (SOCKS, f"{item.split('/')[1]}.{'alone' if alone else 'on' if on == shoes[0] else f'in{shows[on]}_'}{j + 1}", out, motion, roles)))
                    kinds.append((item, {"with": partners, "alone": alone, **only}))
            for item, parts in rounds.items():
                listed[item][motion] = [{"with": None, "parts": parts}]
            wholes = [w for w in wholes if w not in rounds]
            for item in wholes:
                slot, name = item.split("/")
                jobs.append(((item, "", "", motion, 0), (slot, f"{name}.1", out, motion, roles)))
                kinds.append((item, {"with": None}))
            for (key, goes), parts in zip(kinds, each(pool, made, jobs, write_item, steps("만들기", len(jobs)), avatars)):
                listed[key].setdefault(motion, []).append({**goes, "parts": [{**p, "foot": True} if is_foot(p["band"]) else p for p in parts]})
            if check:
                outfits = [(t, b, s) for t in tops for b in bottoms for s in shoes]
                outfits = [o for of in (outfits, [(w, "", "") for w in wholes]) for o in random.Random(motion).sample(of, min(check, len(of)))]
                shod = [(t, b, s, k) for t in tops for b in bottoms for s in [*shoes, "none"] for k in socks if s == "none" or k != BARE]
                outfits += random.Random(motion).sample(shod, min(check, len(shod)))
                jobs = [((*o[:3], motion, 0, *o[3:]), (sorted({re.sub(r"^lottie(/.+)\.-?[\d_]+\.lottie$", r"data\1.js", p["file"]) for ps in parts_for(listed, motion, *o).values() for p in ps}), out, roles, colours.get(o[3]) if o[3:] else None)) for o in outfits]
                off += [(got, motion, *o) for o, got in zip(outfits, each(pool, made, jobs, stack_off, steps("확인", len(jobs)))) if got]
                if onhead:  # (whole heads, on some outfits)
                    has = {slot: sorted({f"{slot}/{of[1]}" for of in onhead.values() if of[0] == slot}) for slot in (*WORN, *ONBODY)}
                    rand, tried = random.Random(motion), {}
                    for i in range(check):
                        wear = [rand.choice([*has[s], *([""] if s not in ("base", "faceexpression", "hair") else [])]) for s in has if has[s]]
                        tried[f"try{i}"] = [w for w in wear if w]
                    dressed = avatars_of({n: (dict(w.split("/") for w in wear if not w.startswith("base")), None) for n, wear in tried.items()}, face)
                    outfits = [(*rand.choice([(rand.choice(tops), rand.choice(bottoms), rand.choice(shoes)), *([(rand.choice(wholes), "", "")] if wholes else [])]), n) for n in tried]
                    covered = {n: next((covers[w.split("/")[1]] for w in wear if w.startswith("headwear/")), []) for n, wear in tried.items()}
                    jobs = [((*o[:3], motion, 0, "", o[3]), (sorted({re.sub(r"^lottie(/.+)\.-?[\d_]+\.lottie$", r"data\1.js", p["file"]) for ps in parts_for(listed, motion, *o[:3], head=tried[o[3]], covered=covered[o[3]]).values() for p in ps}), out, roles)) for o in outfits]
                    off += [(got, motion, *o[:3], *tried[o[3]]) for o, got in zip(outfits, each(pool, made, jobs, stack_off, steps("머리 확인", len(jobs)), dressed)) if got]
    for one in sorted(off, reverse=True):
        tell("off " + " ".join(map(str, one)))
    release = {"format": "avatar-v2-item-lottie", "version": 2, "fps": lottie.FPS, "width": lottie.CANVAS[0], "height": lottie.CANVAS[1],
               "motions": [{k: known[m][k] for k in ("name", "label", "frames")} for m in motions],
               "items": [{"slot": key.split("/")[0], "item": key.split("/")[1], **({"colour": colours[key]} if key in colours else {}), **({"covers": covers[key.split("/")[1]]} if key.startswith("headwear/") else {}), "motions": of} for key, of in listed.items()]}
    text = json.dumps(release, ensure_ascii=False, indent=1)
    for file in VIEW.iterdir():
        shutil.copyfile(file, out / file.name)
    shutil.copyfile(ROOT / "catalog" / "vendor" / "lottie.min.js", out / "lottie.min.js")
    (out / "release.js").write_text(f"const RELEASE = {text};\n")
    (out / "release.json").write_text(text)
    return release


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--motions", nargs="+", default=[])
    ap.add_argument("--out", type=Path)
    ap.add_argument("--items", nargs="+")
    ap.add_argument("--types", action="store_true", help="only the outfits standing for the rest (item_types.py): to try a change of this tool")
    ap.add_argument("--made", type=Path, help="JSON: the designer's motions (records of pipeline/motion_v2.py)")
    ap.add_argument("--check", type=int, default=0)
    args = ap.parse_args()
    made = json.loads(args.made.read_text()) if args.made else []
    if args.list:
        return print(json.dumps(motions_of(made), ensure_ascii=False))
    if not args.motions or not args.out or (args.out / "release.json").exists():
        ap.error("--motions, --out (a folder without a release)")
    if args.made:  # (the studio's server's job)
        leave_with_parent()
    items = items_of()
    if args.items:
        items = {slot: [i for i in items[slot] if i in args.items] for slot in (*SLOTS, *WHOLE, SOCKS)}
        items["worn"] = [i for i in args.items if i.split("/")[0] in (*WORN, *ONBODY)]
        if not all(items[slot] for slot in SLOTS):
            ap.error("--items: a top, a bottom and shoes at least")
    if args.types:
        import item_types
        items = {slot: item_types.representatives(of) if slot in (*SLOTS, *WHOLE, SOCKS) else of for slot, of in items.items()}
    release = build(args.motions, args.out, made, items, args.check, lambda line: print(line, flush=True))
    print(json.dumps({"items": sum(i["item"] not in ("sample", "none") for i in release["items"]), "motions": len(release["motions"])}))


if __name__ == "__main__":
    main()
