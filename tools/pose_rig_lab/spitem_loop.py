"""A special item the designer animated (spitem004, a bowl of noodles): its catalog Lotties, as they are, for the page and the
item Lottie export to draw -> spitems_v2/<id>.json: what moves, a value a frame of its own loop.

usage: .venv/bin/python tools/pose_rig_lab/spitem_loop.py spitem004      (from the catalog in use)
"""
import json
import math
import sys
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent.parent / "pipeline")]
import catalog_store  # noqa: E402
from rig_model import cubic_bezier_ease  # noqa: E402

OUT = HERE / "spitems_v2"
FPS, FOOT = 30, 226  # (foot: as the other special items have it, for the head to stand on the same)


def value(prop, t):
    """A property's value at a frame of the Lottie: a list, or a path's {"v", "i", "o", "c"}."""
    if not prop.get("a"):
        return prop["k"] if isinstance(prop["k"], (list, dict)) else [prop["k"]]
    keys = prop["k"]
    if any("to" in k or k.get("h") for k in keys):
        raise SystemExit("곡선으로 움직이거나 멈춰 있는 키는 옮길 줄 모릅니다")
    i = max((n for n, k in enumerate(keys) if k["t"] <= t), default=0)
    a, b = keys[i], keys[min(i + 1, len(keys) - 1)]
    one = lambda v: v[0] if isinstance(v, list) else v
    p = cubic_bezier_ease((one(a["o"]["x"]), one(a["o"]["y"]), one(a["i"]["x"]), one(a["i"]["y"])), (t - a["t"]) / (b["t"] - a["t"])) if b is not a else 0
    mix = lambda x, y: [mix(u, v) for u, v in zip(x, y)] if isinstance(x, list) else x + (y - x) * p
    x, y = a["s"], b["s"]
    return {**x[0], **{k: mix(x[0][k], y[0][k]) for k in "vio"}} if isinstance(x[0], dict) else mix(x, y)


def mul(a, b):
    return [a[0] * b[0] + a[2] * b[1], a[1] * b[0] + a[3] * b[1], a[0] * b[2] + a[2] * b[3], a[1] * b[2] + a[3] * b[3], a[0] * b[4] + a[2] * b[5] + a[4], a[1] * b[4] + a[3] * b[5] + a[5]]


def matrix(ks, t):
    (px, py, *_), (ax, ay, *_), (sx, sy, *_), (r, *_) = (value(ks[k], t) for k in "pasr")
    c, s = math.cos(math.radians(r)), math.sin(math.radians(r))
    return mul([c * sx / 100, s * sx / 100, -s * sy / 100, c * sy / 100, px, py], [1, 0, 0, 1, -ax, -ay])


def num(v):
    return f"{v:.3f}".rstrip("0").rstrip(".")


def path(k):
    at = lambda i, d=(0, 0): " ".join(num(p + q) for p, q in zip(k["v"][i], d))
    n = len(k["v"])
    return f"M{at(0)}" + "".join(f"C{at(i, k['o'][i])} {at((i + 1) % n, k['i'][(i + 1) % n])} {at((i + 1) % n)}" for i in range(n if k["c"] else n - 1)) + "Z" * k["c"]


def markup(shapes, t):
    """A layer's groups as paths, the first of them in front."""
    out = []
    for g in reversed(shapes):
        if g["ty"] != "gr" or any(x["ty"] not in ("sh", "fl", "st", "tr") for x in g["it"]):
            raise SystemExit("모르는 도형이 있습니다")
        if next(matrix(x, 0) + value(x["o"], 0) for x in g["it"] if x["ty"] == "tr") != [1, 0, 0, 1, 0, 0, 100]:
            raise SystemExit("움직인 도형 묶음은 옮길 줄 모릅니다")
        d = "".join(path(value(x["ks"], t)) for x in g["it"] if x["ty"] == "sh")
        paint = ""
        for x in (x for x in g["it"] if x["ty"] in ("fl", "st")):
            colour, o, of = "#" + "".join(f"{round(v * 255):02X}" for v in x["c"]["k"][:3]), value(x["o"], 0)[0] / 100, "fill" if x["ty"] == "fl" else "stroke"
            paint += f' {of}="{colour}"' + (f' {of}-opacity="{num(o)}"' if o < 1 else "")
            paint += (' fill-rule="evenodd"' if x.get("r") == 2 else "") if of == "fill" else f' fill="none" stroke-width="{num(value(x["w"], 0)[0])}" stroke-linecap="{("butt", "round", "square")[x["lc"] - 1]}" stroke-linejoin="{("miter", "round", "bevel")[x["lj"] - 1]}"'
        out.append(f'<path d="{d}"{paint}/>')
    return "".join(out)


def pieces(lottie):
    """A Lottie's layers from the back: [{"svg": markup, or one a frame, "m": a matrix a frame, "o": an opacity a frame}], what
    moves together one piece; what never moves: only "svg"."""
    layers, step = {l["ind"]: l for l in lottie["layers"]}, lottie["fr"] / FPS
    frames, out = round((lottie["op"] - lottie["ip"]) / step), []
    for l in reversed(lottie["layers"]):
        if l["ty"] == 3:
            continue
        if l["ty"] != 4 or l.get("masksProperties") or l.get("tt") or l.get("ef") or l.get("bm"):
            raise SystemExit(f"모르는 레이어입니다: {l.get('nm')}")

        def placed(t):
            m, up = [1, 0, 0, 1, 0, 0], l
            while up:
                m, up = mul(matrix(up["ks"], t), m), layers.get(up.get("parent"))
            return [round(v, 4) for v in m]
        ts = [lottie["ip"] + f * step for f in range(frames)]
        m, o, svg = [placed(t) for t in ts], [round(value(l["ks"]["o"], t)[0] / 100, 3) for t in ts], [markup(l["shapes"], t) for t in ts]
        still = lambda vs: all(v == vs[0] for v in vs)
        got = {"svg": svg[0] if still(svg) else svg, **({} if still(m) and m[0] == [1, 0, 0, 1, 0, 0] else {"m": m}), **({} if still(o) and o[0] == 1 else {"o": o})}
        if out and isinstance(got["svg"], str) and isinstance(out[-1]["svg"], str) and all(got.get(k) == out[-1].get(k) for k in "mo"):
            out[-1]["svg"] += got["svg"]
        else:
            out.append(got)
    return frames, out


def main(item):
    folder = catalog_store.active()
    found = next((i for i in json.loads((folder / "catalog.json").read_text())["slots"]["spitem"]["items"] if i["id"] == item), None) if folder else None
    if not found:
        raise SystemExit(f"지금 카탈로그에 {item}이 없습니다")
    layers = {}
    for layer in found["layers"]:
        with zipfile.ZipFile(folder / layer["assets"]["lottie"]) as z:
            layers[layer["layerKey"]] = pieces(json.loads(z.read(next(n for n in z.namelist() if n.startswith("animations/")))))
    (frames, front), (same, back) = layers["front_spitem"], layers["back_spitem"]
    if frames != same:
        raise SystemExit("앞과 뒤의 길이가 다릅니다")
    made = {"feet": "", "tail": "", "body": "", "foot": FOOT, "over": True, "pivot": None,
            "loop": {"frames": frames, "back": back, "front": front}}
    (OUT / f"{item}.json").write_text(json.dumps(made, separators=(",", ":")) + "\n")
    print(OUT / f"{item}.json", f"{(OUT / f'{item}.json').stat().st_size // 1024} KB, {frames} frames, back {len(back)}, front {len(front)}")


if __name__ == "__main__":
    main(sys.argv[1])
