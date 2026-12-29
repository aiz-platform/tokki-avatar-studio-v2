"""아이템별 Lottie of parts v2: a motion of every top, bottom and pair of shoes as Lotties of their own, which put on one
another by their bands draw the outfit the 리깅 테스트 page draws. An item is not drawn alike with every other (a top in a skirt
or over trousers, a shoe under a wide hem), so each is made once for every drawing it has, and release.json says with which
items each goes. docs/item-lottie-v2.md.

usage: item_lottie.py --motions squat st_wave --out DIR [--items top/top001 bottom/bottom001 shoes/shoes001] [--made FILE] [--check N]
       item_lottie.py --list [--made FILE]          the motions there are, JSON
"""
import argparse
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
from app_paths import page_script  # noqa: E402
from catalog_scene import Catalog  # noqa: E402
from dotlottie import write_dotlottie  # noqa: E402

PAGE = Path(os.environ.get("AVATAR_RIG_PAGE") or ROOT / "catalog" / "rig_test" / "index.html")
VIEW = ROOT / "catalog" / "item_lottie"  # the page of the folder made
SLOTS = ("top", "bottom", "shoes")
HEAD = "head/sample"  # the page's own head, so that the folder's page shows a person
# the bands an item is drawn at, from the back: a sleeve or a leg behind, the body, what goes over it
BANDS = {"head": (-1, 30), "top": (0, 10, 20, 40), "bottom": (1, 3, 5, 12, 15, 16), "shoes": (2, 4, 14)}
SAMPLES = 5          # drawings of a motion two items are tried together in
OFF, WIDE = 40, 3    # 0-255: a pixel is another colour; px: a place that wide off is seen, a thinner one is an edge
SLIGHT = 20          # so many such places are let be (a hem 1-2 px lower): under it a top was split in 3.6 kinds for 2.1, over it in no fewer
WORKERS = max(2, min(8, (os.cpu_count() or 4) - 2))


# ---------------------------------------------------------------- a drawing, taken apart
def owner(leaf):
    """The slot a painted shape belongs to; None: the marks where the head goes."""
    ids, g = {k[1] for k in leaf["key"]}, leaf["g"] or ""
    if g.startswith("live"):
        return None
    if "own-head" in ids:
        return "head"
    if any(k[0] == "g" and k[3] for k in leaf["key"]):
        return "shoes"
    return "bottom" if ids & {"own-legs", "own-tuck"} or g.startswith(("thigh", "calf", "pelvis")) else "top"


def split(markup, slots, roles):
    """{band: its shapes} of these slots in a drawing of the page."""
    out, runs, body, head, last, feet = defaultdict(list), 0, False, False, None, []
    for leaf in lottie.Frame(markup, roles).leaves:
        slot = owner(leaf)
        tuck = any(k[1] == "own-tuck" for k in leaf["key"])
        raised = body and slot in ("bottom", "shoes") and not tuck  # (a leg lifted in front of the body, under the arms in front)
        if raised and (head or slot == "shoes" and 16 in out):
            raise ValueError("다리와 신발이 겹치는 순서가 달라 나누지 못했습니다")
        if raised:  # (what of the top is drawn before it lies under it)
            out[10] += out.pop(20, [])
        if slot == "head":
            head = head or body
            band = 30 if body else -1
        elif slot == "top" and head:  # (an arm in front of the head)
            band = 40
        elif slot == "top":
            body = body or leaf["g"] == "torso"
            band = 10 if leaf["g"] == "torso" else 20 if body else 10 if out.keys() - {-1, 0} else 0
        elif slot == "shoes":
            side = next(k[3] for k in leaf["key"] if k[0] == "g" and k[3])
            feet += [side] * (side not in feet)
            band = 14 if raised else (2, 4)[feet.index(side)]  # (the one behind first: legs crossed the other way swap)
        elif slot == "bottom" and (tuck or raised):
            band = 15 if tuck else 16 if 14 in out else 12  # (16: a wide hem over the shoe)
        elif slot == "bottom":
            runs += slot != last
            if runs > 3:
                raise ValueError("다리와 신발이 겹치는 순서가 달라 나누지 못했습니다")
            band = BANDS[slot][runs - 1]
        else:
            continue
        last = slot
        out[band].append(leaf)
    return {band: lottie.merged(out[band]) for slot in slots for band in BANDS[slot] if band in out}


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
def pieces(line, roles):
    """A job's drawings, each {band: groups} without the head, packed."""
    parts = [split(m, SLOTS, roles) for m in json.loads(line)]
    return zlib.compress(json.dumps([{band: groups_of([shapes, shapes], roles) for band, shapes in p.items()} for p in parts]).encode(), 1)


def alike(slot, worn):
    """[(partner, pieces of the item worn with it)] -> [[partners the item is drawn alike with]]: with each it is tried
    as it is drawn with the first of a kind, the rest of the outfit on it: what the rest hides is no difference."""
    def picture(drawings):
        data = file_of([], len(drawings), "tried")
        for i, bands in enumerate(drawings):
            for band in sorted(bands, key=int, reverse=True):
                layer = file_of([(band, bands[band])], 1, "")["layers"][0]
                data["layers"].append({**layer, "ind": len(data["layers"]) + 1, "ip": i, "op": i + 1})
        return drawn(data, range(len(drawings)))
    kinds, mine = [], {str(band) for band in BANDS[slot]}
    for partner, packed in worn:
        now = json.loads(zlib.decompress(packed))
        true = picture(now)
        for first, partners in kinds:
            if apart(true, picture([{**{k: g for k, g in n.items() if k not in mine}, **{k: g for k, g in f.items() if k in mine}} for n, f in zip(now, first)])) <= SLIGHT:
                partners.append(partner)
                break
        else:
            kinds.append((now, [partner]))
    return [partners for _, partners in kinds]


def write_item(line, slot, stem, out, motion, roles):
    """The item's part of a whole motion, a .lottie a band and the same for the folder's page -> its parts for release.json."""
    import lottie_compat
    parts = [split(m, (slot,), roles) for m in json.loads(line)]
    made, listed = [], []
    for band in BANDS[slot]:
        if not any(p.get(band) for p in parts):
            continue
        data = file_of([(slot, groups_of([p.get(band, []) for p in parts], roles))], len(parts) - 1, f"{stem}.{band}")
        off = lottie_compat.problems(data)
        if off:
            raise ValueError(f"{stem}: iOS · Android에서 다르게 재생될 부분이 있습니다: {'; '.join(off)}")
        file = f"lottie/{motion}/{stem}.{band}.lottie"
        listed.append({"band": band, "file": file, "bytes": write_dotlottie(out / file, data)})
        made.append([band, data])
    page = out / "data" / motion / f"{stem}.js"
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(f"PARTS[{json.dumps(f'{motion}/{stem}')}]={json.dumps(made, separators=(',', ':'))}")
    return listed


def stack_off(line, files, out, roles):
    """The parts of an outfit put on one another against the outfit as the page draws it: the places off (apart)."""
    whole = lottie.build(json.loads(line), "whole", roles)
    layers = []
    for file in files:
        layers += json.loads((out / file).read_text().partition("=")[2])
    stacked = file_of([(str(band), data["layers"][0]["shapes"]) for band, data in sorted(layers, key=lambda x: -x[0])], whole["op"], "stack")
    frames = range(0, whole["op"], 6)
    return apart(drawn(whole, frames), drawn(stacked, frames))


# ---------------------------------------------------------------- the page and the processes
class PageStopped(RuntimeError):
    pass


def page_lines(made, jobs):
    """item_frames.js's lines, one a job (jobs None: one line, the motions there are)."""
    with tempfile.TemporaryDirectory() as folder:
        asked = Path(folder) / "asked.json"
        asked.write_text(json.dumps({"made": made, "jobs": jobs}))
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


def each(pool, made, jobs, work, tell):
    """[work(the drawings' line, *args)] of the jobs [(what item_frames.js draws, args)], WORKERS Chromes at once."""
    out = [None] * len(jobs)

    def some(at):
        while at:
            left = list(at)
            try:
                for line in page_lines(made, [jobs[i][0] for i in at]):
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


def items_of(page=PAGE):
    """{slot: its items}: the page's (v2_items.json beside it), the one-piece outfits' halves left out."""
    ids = json.loads((page.parent / "v2_items.json").read_text())
    return {slot: sorted(i for i in ids if re.fullmatch(rf"{slot}/{slot}\d+", i)) for slot in SLOTS}


def parts_for(items, motion, top, bottom, shoes):
    """The parts that draw an outfit in a motion, as an app picks them from release.json: {"slot/item": its parts}."""
    partner = {"top": bottom, "bottom": top, "shoes": bottom}
    goes = lambda kind, slot: (kind["with"] is None or partner[slot] in kind["with"]) and shoes in kind.get("shoes", [shoes])
    worn = {HEAD: None, top: "top", bottom: "bottom", shoes: "shoes"}
    return {key: next(kind["parts"] for kind in items[key][motion] if goes(kind, slot)) for key, slot in worn.items()}


def build(motions, out, made=(), items=None, check=0, tell=print):
    """Write the release into the folder `out` -> release.json's object, written last: a folder that has it is whole.
    check: this many outfits a motion are put together again and compared with the page's drawing."""
    out, made, roles = Path(out), list(made), tuple(Catalog().bindings)
    items = items or items_of()
    tops, bottoms, shoes = (items[slot] for slot in SLOTS)
    known = {m["name"]: m for m in motions_of(made)}
    if unknown := [m for m in motions if m not in known]:
        raise ValueError(f"없는 모션입니다: {', '.join(unknown)}")
    listed, off = defaultdict(dict), []
    with ProcessPoolExecutor(WORKERS) as pool:
        for n, motion in enumerate(motions):
            def steps(what, total):
                done = iter(range(1, total + 1))
                return lambda: tell(f"  {next(done)}/{total} 모션 {n + 1}/{len(motions)} {what}")
            # every item with each other one that can change it, in a few of the motion's drawings
            jobs = [((t, b, s, motion, SAMPLES), (roles,)) for t in tops for b in bottoms for s in (shoes if t == tops[0] else shoes[:1])]
            seen, shod = defaultdict(list), defaultdict(list)
            for ((t, b, s, *_), _), got in zip(jobs, each(pool, made, jobs, pieces, steps("모양 비교", len(jobs)))):
                if s == shoes[0]:
                    seen["top", t].append((b, got))
                    seen["bottom", b].append((t, got))
                if t == tops[0]:
                    seen["shoes", s].append((b, got))
                    shod[b].append((s, got))
            # then each drawing it has, in the whole motion, with the first of the partners it goes with
            jobs, kinds = [((tops[0], bottoms[0], shoes[0], motion, 0), ("head", "sample", out, motion, roles))], [(HEAD, {"with": None})]
            shod = dict(zip(shod, pool.map(alike, ["bottom"] * len(shod), shod.values())))  # (a hem lies otherwise on some shoes)
            for (slot, item), found in zip(seen, pool.map(alike, [slot for slot, _ in seen], seen.values())):
                name = item.split("/")[-1]
                feet = shod[item] if slot == "bottom" else [shoes]
                for i, (partners, on) in enumerate((p, on) for p in found for on in feet):
                    worn = {"top": (item, partners[0], shoes[0]), "bottom": (partners[0], item, on[0]), "shoes": (tops[0], partners[0], item)}[slot]
                    jobs.append(((*worn, motion, 0), (slot, f"{name}.{i + 1}", out, motion, roles)))
                    kinds.append((f"{slot}/{name}", {"with": partners, **({"shoes": on} if len(feet) > 1 else {})}))
            for (key, goes), parts in zip(kinds, each(pool, made, jobs, write_item, steps("만들기", len(jobs)))):
                listed[key].setdefault(motion, []).append({**goes, "parts": parts})
            if check:
                outfits = [(t, b, s) for t in tops for b in bottoms for s in shoes]
                outfits = random.Random(motion).sample(outfits, min(check, len(outfits)))
                jobs = [((*o, motion, 0), (sorted({re.sub(r"^lottie(/.+)\.-?\d+\.lottie$", r"data\1.js", p["file"]) for ps in parts_for(listed, motion, *o).values() for p in ps}), out, roles)) for o in outfits]
                off += [(got, motion, *o) for o, got in zip(outfits, each(pool, made, jobs, stack_off, steps("확인", len(jobs)))) if got]
    for one in sorted(off, reverse=True):
        tell("off " + " ".join(map(str, one)))
    release = {"format": "avatar-v2-item-lottie", "version": 1, "fps": lottie.FPS, "width": lottie.CANVAS[0], "height": lottie.CANVAS[1],
               "motions": [{k: known[m][k] for k in ("name", "label", "frames")} for m in motions],
               "items": [{"slot": key.split("/")[0], "item": key.split("/")[1], "motions": of} for key, of in listed.items()]}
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
    ap.add_argument("--made", type=Path, help="JSON: the designer's motions (records of pipeline/motion_v2.py)")
    ap.add_argument("--check", type=int, default=0)
    args = ap.parse_args()
    made = json.loads(args.made.read_text()) if args.made else []
    if args.list:
        return print(json.dumps(motions_of(made), ensure_ascii=False))
    if not args.motions or not args.out or (args.out / "release.json").exists():
        ap.error("--motions, --out (a folder without a release)")
    items = items_of()
    if args.items:
        items = {slot: [i for i in items[slot] if i in args.items] for slot in SLOTS}
        if not all(items.values()):
            ap.error("--items: a top, a bottom and shoes at least")
    release = build(args.motions, args.out, made, items, args.check, lambda line: print(line, flush=True))
    print(json.dumps({"items": len(release["items"]) - 1, "motions": len(release["motions"])}))


if __name__ == "__main__":
    main()
