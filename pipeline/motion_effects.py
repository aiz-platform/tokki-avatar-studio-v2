"""The effects of a motion made by words (효과: a gust with leaves, a rain cloud, confetti), drawn by the AI as data. Two
kinds: "draw", one drawing moved by keys, and "scatter", many small bits whose own paths the page works out from a few numbers
(page.html effectsSvg, bitsAt). Flat paint on the page's 200 × 280 stage; no code, no picture. motion_v2 tells the AI of them
(TEXT, schema) and holds what it answers (clean). docs/parts-v2.md 「효과」."""
import math
import re

STAGE = (200, 280)
MOST = 16          # effects of a motion
SHAPES = 6         # shapes of an effect
POINTS = 400       # numbers of a shape's path
BITS = 60          # bits of all the scatters together
KEYS = 40          # of a channel
NAME = re.compile(r"[a-z][a-z0-9]{0,19}(_[0-9]{1,2})?")
COLOR = re.compile(r"#[0-9A-Fa-f]{6}")
LAYERS, ON = ("back", "front"), ("stage", "body", "head")
# channel of a drawing -> (lowest, highest, at rest)
TRACKS = {"x": (-300, 300, 0), "y": (-350, 350, 0), "rotate": (-1440, 1440, 0), "scale": (0, 3, 1), "show": (0, 1, 1), "from": (0, 1, 0), "to": (0, 1, 1)}
# a scatter's numbers -> (lowest, highest, whole)
SCATTER = {"count": (1, 45, True), "x": (-60, 260, False), "y": (-60, 300, False), "left": (-60, 260, False), "right": (-60, 260, False),
           "top": (-60, 280, False), "bottom": (-60, 280, False), "start": (0, 240, True), "over": (0, 240, True), "gone": (1, 240, True), "rise": (0, 60, True),
           "fall": (0, 14, False), "drift": (-8, 8, False), "flutter": (0, 20, False), "spin": (0, 30, False), "small": (0.2, 3, False), "large": (0.2, 3, False),
           "front": (0, 1, False)}

TEXT = """Effects, in "effects": what is drawn round the figure (wind, leaves, rain, confetti, hearts, a cloud, a flash), only when the request asks for one or plainly needs it; else none.
They are flat: plain shapes, one colour each (#RRGGBB), no outlines, no gradients, few and big enough to read. The stage is 200 wide, 280 tall, y down; the figure stands in \
its middle: head x 48 to 150, y 38 to 145, body x 65 to 135 down to the floor, y 238. The face stays clear.
Every effect: "name" (a to z), "layer" back (behind the figure) or front, "on" stage (still), body or head (moves with it), "shapes": each "d" (absolute M L C Q Z), "color", "width" (0: filled; else a line of that width with round ends).
All is hidden at the first and the last frame by itself. An effect starts and stops with the motion's beat.
- kind "draw": one drawing, for a few big things. "d" where it rests on the stage, "pivot" what it turns and sizes about. Its own "tracks" (never the figure's): x, y (moved by), rotate (degrees), scale (1 as drawn), \
show (0 to 1), and for a line from, to (0 to 1: the share of it drawn). Nothing pops in: it is drawn in, grows, or comes from outside the stage. A copy of one, at another time or place, is named after it ("leaf_2", "leaf_3") with "shapes" [] \
and only its own pivot and tracks: it stands where that one stands, moved from there by its x and y. Never several in step.
What goes by in front of the figure goes over the hair or under the chin, never across the face.
- kind "scatter": many small bits (confetti, petals, snow, rain, sparks), "scatter" with one object, its shapes centred on 0 0 and 4 to 9 across (more for one with parts). A bit is all the shapes together (a flower: petals and middle); another colour or form is another scatter. count bits (45 at most, 60 in all) come out from frame start on, over that many frames; all gone by \
frame gone. rise: the frames each flies out from x y to its own place in the area left right top bottom (12 to 20 for a pop; 0: they come in at the top and just fall, top -15; they need 290 / fall frames to the floor, so fall 3 to 4.5 for petals and snow, and over as long as they are to keep coming). Then they go down by fall and sideways by drift a frame, swaying by flutter, turning \
by up to spin degrees a frame (rain: flutter 0, spin 0), small to large in size (1 as drawn), front the share in front of the figure. For a celebration fill the stage: left -5, right 205, top -20, bottom 150, fall 1.6 to 2.2, flutter 5, and out from behind the head; let it fall to the end.
- Wind: three to five long lines, width 3 to 4.5, soft white-blue (#DCEBF7), at different heights, most of them behind the figure. Each is an effect of its own (wind, wind_2, ..: one line in "shapes"), started 5 to 12 frames apart and of its own length. \
A line runs from the first point of its "d" to its last: "d" begins where the wind comes from (blowing to the left: at the right) and ends in a small curl; to goes 0 to 1 in 10 to 16 frames, from follows 6 to 10 frames later. The channel wind blows the hair the same way.
- Rain: a line 10 to 14 long, width 2 to 2.5, some 40, falling 7 to 10 a frame, front 0.5, over the width of its cloud (a cloud on the head: about 100 wide, y 5 to 32, grey #8E99A8).
An attached picture an effect is asked from: draw its shape and colours again as plain shapes, as near to it as they come.
"""


def _obj(props):
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


def schema():
    num, text, arr = {"type": "number"}, {"type": "string"}, lambda x: {"type": "array", "items": x}
    of = lambda x: {"type": "string", "enum": list(x)}  # noqa: E731
    key = _obj({"f": {"type": "integer"}, "v": num})
    return arr(_obj({"name": text, "kind": of(("draw", "scatter")), "layer": of(LAYERS), "on": of(ON), "shapes": arr(_obj({"d": text, "color": text, "width": num})),
                     "pivot": arr(num), "tracks": arr(_obj({"channel": of(TRACKS), "keys": arr(key)})), "scatter": arr(_obj({k: num for k in SCATTER}))}))


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


_ARITY = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "Q": 4, "Z": 0}


def path(d):
    """A path's data as absolute M L C Q Z of plain numbers; ValueError for anything else in it."""
    if not isinstance(d, str) or not re.fullmatch(r"[\sMmLlHhVvCcQqZz0-9eE.,+-]+", d):
        raise ValueError("path")
    tokens = re.findall(r"[MmLlHhVvCcQqZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", d)
    if not tokens or tokens[0] not in "Mm" or len(tokens) > POINTS or re.sub(r"[\s,]", "", d) != "".join(tokens):
        raise ValueError("path")
    out, cur, start, cmd, i = [], (0.0, 0.0), (0.0, 0.0), "", 0
    while i < len(tokens):
        if tokens[i].isalpha():
            cmd, i = tokens[i], i + 1
            if cmd in "Zz":
                out.append("Z")
                cur = start
                continue
        elif cmd in "Zz":
            raise ValueError("path")
        n = _ARITY[cmd.upper()]
        if len(tokens) < i + n or any(t.isalpha() for t in tokens[i:i + n]):
            raise ValueError("path")
        v, up = [float(t) for t in tokens[i:i + n]], cmd.upper()
        i += n
        ox, oy = cur if cmd.islower() else (0.0, 0.0)
        pts = [(v[0] + ox, cur[1])] if up == "H" else [(cur[0], v[0] + oy)] if up == "V" else [(v[j] + ox, v[j + 1] + oy) for j in range(0, n, 2)]
        if any(not abs(c) <= 1000 for p in pts for c in p):
            raise ValueError("path")
        out.append(("L" if up in "HV" else up) + " ".join(f"{round(c, 2):g}" for p in pts for c in p))
        cur = pts[-1]
        if up == "M":
            start, cmd = cur, "l" if cmd == "m" else "L"
    return "".join(out)


def _shapes(raw):
    out = []
    for s in raw if isinstance(raw, list) else []:
        if isinstance(s, dict) and isinstance(s.get("color"), str) and COLOR.fullmatch(s["color"]) and _number(s.get("width")):
            try:
                out.append({"d": path(s.get("d")), "color": s["color"].upper(), "width": round(max(0.0, min(20.0, s["width"])), 2)})
            except ValueError:
                pass
    return out[:SHAPES]


def _tracks(raw, frames):
    """{channel: [[f, v]]} of the answer's list or of what is kept."""
    if isinstance(raw, dict):
        raw = [{"channel": k, "keys": [{"f": p[0], "v": p[1]} for p in v if isinstance(p, (list, tuple)) and len(p) == 2]} for k, v in raw.items() if isinstance(v, list)]
    out = {}
    for t in raw if isinstance(raw, list) else []:
        if not isinstance(t, dict) or t.get("channel") not in TRACKS or not isinstance(t.get("keys"), list):
            continue
        lo, hi, _ = TRACKS[t["channel"]]
        at = {max(0, min(frames, round(k["f"]))): round(max(lo, min(hi, float(k["v"]))), 3) for k in t["keys"] if isinstance(k, dict) and _number(k.get("f")) and _number(k.get("v"))}
        if at:
            out[t["channel"]] = [[f, v] for f, v in sorted(at.items())][:KEYS]
    return out


def _scatter(raw, frames):
    raw = raw[0] if isinstance(raw, list) and raw else raw
    if not isinstance(raw, dict) or not all(_number(raw.get(k)) for k in SCATTER):
        return None
    got = {k: (round if whole else lambda v: round(float(v), 2))(max(lo, min(hi, raw[k]))) for k, (lo, hi, whole) in SCATTER.items()}
    for a, b in (("left", "right"), ("top", "bottom"), ("small", "large")):
        got[a], got[b] = sorted((got[a], got[b]))
    got["start"] = min(got["start"], frames - 1)
    got["gone"] = max(got["start"] + 1, min(frames, got["gone"]))
    return got


def clean(raw, frames, fixes=None):
    """The effects of an answer, of the page's or of a file, held to their form. The answer is paid for: one that cannot be read is
    left out and said (`fixes`, Korean), never the motion with it."""
    out, lost, bits = {}, 0, 0
    if not isinstance(raw, list):
        return []
    for e in raw:
        name = e.get("name") if isinstance(e, dict) else None
        if not isinstance(name, str) or not NAME.fullmatch(name) or name in out or len(out) >= MOST or e.get("kind") not in ("draw", "scatter"):
            lost += 1
            continue
        first = out.get(name.split("_")[0], {})
        shapes = _shapes(e.get("shapes")) or first.get("shapes")
        got = {"name": name, "kind": e["kind"], "layer": e["layer"] if e.get("layer") in LAYERS else "back", "on": e["on"] if e.get("on") in ON else "stage", "shapes": shapes}
        if e["kind"] == "scatter":
            got["scatter"] = _scatter(e.get("scatter"), frames)
            if got["scatter"]:
                got["scatter"]["count"] = min(got["scatter"]["count"], BITS - bits)
                bits += got["scatter"]["count"]
        else:
            p = e.get("pivot")
            got["pivot"] = [round(max(-300.0, min(500.0, float(v))), 2) for v in p] if isinstance(p, list) and len(p) == 2 and all(map(_number, p)) else [100.0, 140.0]
            got["tracks"] = _tracks(e.get("tracks"), frames)
        if not shapes or (e["kind"] == "scatter" and (not got["scatter"] or got["scatter"]["count"] < 1)):
            lost += 1
            continue
        out[name] = got
    if lost and fixes is not None:
        fixes.append(f"읽지 못했거나 너무 많은 효과 {lost}개를 뺌")
    return list(out.values())


def stretched(effects, k):
    """The effects in a motion k times as long."""
    out = []
    for e in effects:
        if e["kind"] == "draw":
            e = {**e, "tracks": {c: [[round(f * k), v] for f, v in keys] for c, keys in e["tracks"].items()}}
        else:
            e = {**e, "scatter": {**e["scatter"], **{n: round(e["scatter"][n] * k) for n in ("start", "over", "gone")}}}
        out.append(e)
    return out


def as_picked(answered, look):
    """What was answered for a picture the designer picked in the 연출안 (`look`, cleaned): its shapes and colours as picked, the moves the
    answer's; copies of them ("leaf_2") too. What the answer left out comes as it was picked, anything else stays out."""
    given, out, picked = {}, [], {e["name"] for e in look}
    for e in answered if isinstance(answered, list) else []:
        if isinstance(e, dict) and isinstance(e.get("name"), str):
            given.setdefault(e["name"], e)
    for own in look:
        for name in [own["name"], *(n for n in given if n.startswith(own["name"] + "_") and n not in picked)]:
            e = given.get(name) or {}
            moves = {k: e[k] for k in (("scatter",) if own["kind"] == "scatter" else ("tracks", "pivot")) if e.get(k)}
            out.append({**own, **moves, "name": name})
    return out
