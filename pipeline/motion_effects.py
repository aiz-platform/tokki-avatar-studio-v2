"""The effects of a motion made by words (효과: a gust with leaves, a rain cloud, confetti), drawn by the AI as data. Three
kinds: "draw", one drawing moved by keys (and alive by its "bend": fire), "scatter", many small bits whose own paths the page works out
from a few numbers, and "stream", bits that keep coming out of a place (engine/core/src/v2/effects.rs, for the page too). Flat paint on the page's 200 × 280 stage; no code, no picture. Light and gas may be painted with a gradient ("shade"). motion_v2 tells the AI of them
(TEXT, schema) and holds what it answers (clean). docs/parts-v2.md 「효과」."""
import math
import re

STAGE = (200, 280)
MOST = 16          # effects of a motion
SHAPES = 6         # shapes of an effect
STOPS = 4          # colours of a gradient
POINTS = 400       # numbers of a shape's path
BITS = 60          # bits of all the scatters together
KEYS = 40          # of a channel
SEEN = 60          # bits of a stream seen at once
SEEN_ALL = 240     # of all of them
LABEL_MAX = 12
NAME = re.compile(r"[a-z][a-z0-9]{0,19}(_[0-9]{1,2})?")
COLOR = re.compile(r"#[0-9A-Fa-f]{6}")
KINDS, LAYERS, ON = ("draw", "stream", "scatter"), ("back", "body", "face", "front"), ("stage", "body", "head", "handL", "handR", "eyeL", "eyeR", "mouth")
# channel of a drawing -> (lowest, highest, at rest)
TRACKS = {"x": (-300, 300, 0), "y": (-350, 350, 0), "rotate": (-1440, 1440, 0), "scale": (0, 6, 1), "scaleX": (0, 6, 1), "scaleY": (0, 6, 1), "show": (0, 1, 1), "from": (0, 1, 0), "to": (0, 1, 1)}
# a scatter's numbers -> (lowest, highest, whole)
SCATTER = {"count": (1, 45, True), "x": (-60, 260, False), "y": (-60, 300, False), "left": (-60, 260, False), "right": (-60, 260, False),
           "top": (-60, 280, False), "bottom": (-60, 280, False), "start": (0, 240, True), "over": (0, 240, True), "gone": (1, 240, True), "rise": (0, 60, True),
           "fall": (0, 14, False), "drift": (-8, 8, False), "flutter": (0, 20, False), "spin": (0, 30, False), "small": (0.2, 3, False), "large": (0.2, 3, False),
           "front": (0, 1, False)}
# how a drawing is alive, and what keeps coming out of a place: their numbers, as SCATTER's
BEND = {"dir": (-360, 360, False), "sway": (0, 120, False), "length": (8, 400, False), "speed": (0, 12, False), "lick": (0, 2, False)}
STREAM = {"x": (-60, 260, False), "y": (-60, 300, False), "width": (0, 260, False), "dir": (-360, 360, False), "spread": (0, 180, False), "fast": (0, 40, False),
          "pull": (-2, 2, False), "drag": (0, 0.5, False), "rate": (0.2, 200, False), "puffs": (0, 20, False), "life": (4, 120, True), "born": (0, 8, False), "grown": (0, 8, False),
          "wobble": (0, 40, False), "aim": (0, 1, True), "start": (0, 240, True), "stop": (1, 240, True), "stay": (0, 1, True)}

TEXT = """Effects, in "effects": what is drawn round the figure (fire, steam, tears, wind, leaves, rain, confetti, hearts, a cloud, a flash), only when the request asks for one or plainly needs it; else none.
They are flat: plain shapes, one colour each (#RRGGBB), no outlines, big enough to read; depth comes of two or three tones laid one over another. Only what is light, gas or a glow is painted with a gradient ("shade", below). The stage is 200 wide, 280 tall, y down; the figure at rest: \
head x 48 to 150, the crown at 99 44 (hair or a hat may stand higher and wider: what comes out of the head begins behind it, its root at y 55 to 65, in the layer back), the hairline over the brow about y 66, the eyes at 80 104 and 101 104, the mouth at 98 122, \
body x 65 to 135 down to the floor, y 238. Above the crown there are 44 px only; what the stage's edge cuts must look meant to go out of it. The eyes and the mouth stay seen.
A strong act has a strong effect: large, one mass that reads at once with smaller parts coming off it, its peak on the body's own. A calm one is small and slow.
Every effect: "name" (a to z), "label" what it is in Korean for the designer (불길, 불티, 김; at most 8 letters, the parts of one thing the same), "layer" where it lies, the place that suits it best: back (behind all), body (over what is worn on the back, a bag or wings, and behind the body: what comes out from behind the shoulders), face (over the face, under glasses and hats: tears, a blush of steam, what clings to the face) or front (over all: what falls or flies past before the figure); of all the effects together at most two of the four, "on" what it goes with: stage (still), body or head (moves and turns with it), handL or handR (the hand on the left of the picture, hanging at 71 197 at rest, the one on the right, 129 197: draw it there, it goes wherever the motion takes that hand), \
eyeL, eyeR or mouth (at 78 103, 101 103 and 98 119: draw it there, each avatar has it on its own eye); what comes out of a hand, an eye or the mouth, or is held, is on that, never on the stage or the head, and what comes out of the mouth or a hand goes away from the face, out past the cheek the face is turned to, not up over the eyes (steam or breath from the mouth: "dir" 95 to 110 or -95 to -110, "pull" -0.02 to 0, for the eyes are only 16 above it); "lit" (below), "shapes": each "d" (absolute M L C Q Z), "color", "width" (0: filled; else a line of that width with round ends). \
"shade": [] for one plain colour, or one object, a gradient in the box round the shape: "kind" linear (from the first stop to the last the way "dir" says, degrees: 0 up, 90 right, 180 down) or radial (out from the middle, dir 0), \
"stops" two to four of "at" (0 to 1, rising), "color", "opacity" (0 to 1). "color" of the shape stays its main one. For what spreads and fades: an aurora, a halo, a beam, a flash, the glow under a fire, mist, smoke, a flame paling to its tips. \
There is no blur: what is soft ends in a stop of opacity 0 (a soft spot: an ellipse, radial, its last stop 0). Never on drops, hearts, stars, confetti, leaves, signs, or a line (width over 0). Keep it to a few large shapes. \
The edge of a soft shape must not show: the gradient is at 0, or nearly, wherever the outline runs (an uneven edge: by its deepest dip, not at its highest tip), and it fades over a good part of the shape, on every side that should be soft.
"lit": true for what gives light itself (fire, sparks, magic, a halo, a beam, lightning, fireworks): where its shapes overlap they add up and grow brighter. So paint them deep and saturated, soft at the edge, opacity 0.3 to 0.6 in the middle, and let many overlap: orange over orange turns yellow, blue over blue nears white. \
Few large ones over each other are all white: check that the outer half keeps its colour. All the parts of one light are lit and next to each other in the list. false for all else (smoke, steam, mist, water, tears, paper, petals, hearts, signs).
The first in the list is drawn first, furthest back in its layer. Of the fields of the other kinds give [].
All is hidden at the first and the last frame by itself. An effect starts and stops with the motion's beat.
- kind "draw": one drawing, for a few big things. "d" where it rests on the stage, "pivot" what it turns, sizes and bends about (its root). Its own "tracks" (never the figure's): x, y (moved by), rotate (degrees), scale (1 as drawn), scaleX, scaleY (stretch and squash apart: what grows out of a root grows by these), \
show (0 to 1), and for a line from, to (0 to 1: the share of it drawn). Nothing pops in: it is drawn in, grows from its root, or comes from outside the stage. A copy of one, at another time or place, is named after it ("leaf_2", "leaf_3") with "shapes" [] \
and only its own pivot and tracks: it stands where that one stands, moved from there by its x and y. Never several in step.
  "bend", one object or [] (a hard thing: []): the drawing is alive, its outline bends every frame, nothing at the root and most at the far end. "dir": the way it streams from the root, degrees (0 up, 90 right, 180 down, -90 left). "sway": px the far end goes sideways, in waves running from the root outward. \
"length": px of one wave. "speed": waves a second (0.5 lazy, 2 quick). "lick": 0 to 1, how much its separate tips reach out and draw back, each at its own time. A soft thing sways slowly with a long wave, a violent one quickly with a short wave and much lick. \
Tones of one thing are a draw each and share dir, length and speed, so that they go together. Draw the full outline with all its tips in one "d"; do not split it up.
What goes by in front of the figure goes over the hair or under the chin, never across the face.
- kind "stream": bits that keep coming out of a place and go their own way (steam, tears, embers, smoke, sweat, a spring of hearts). "stream", one object: "x", "y": the middle of the mouth it comes from, "width": how wide that mouth is (px); "dir" (degrees, as above), "spread" (degrees either way); "fast": px a frame as it comes out; \
"pull": px a frame added each frame downward (0.2 to 0.6 falls back in an arc, 0 goes straight on, below 0 is borne up); "drag": 0 to 0.2, the speed lost a frame; "rate": bits a second; "puffs": bursts a second (0: steady); "life": frames of a bit; \
"born", "grown": its size at the start and at the end (1 as drawn; 0 at the end: it shrinks away); "wobble": px sideways; "aim": 1 the bit's top points the way it goes, 0 it stays upright; "start", "stop": frames between which bits come out; "stay": with an "on" that moves, 1: each bit goes its own way from where it came out and is left behind (a trail of stars from a waving hand, tears, sparks), 0: all go along with it (flames on a hand). \
Its shapes are centred on 0 0 and drawn as large as they are at size 1; one bit is all its shapes together. rate times life / 30 is how many are seen at once: 60 at most, too many hide the figure. A bit goes about fast x life px (with drag less: fast x (1 - (1 - drag)^life) / drag): what flies off (a heart, fire, smoke, a splash) is gone, grown 0 or faded, before it comes to the stage's edge (x 0 and 200, y 0), its own size counted, or it is seen cut there: a shorter life, or slower. \
What floats apart (bubbles, balloons) wants room: spread 40 to 70, wobble 6 to 15, rate 3 to 6, so that few lie on one another. What a storm drives across the stage (a blizzard, driving rain) is a stream as well, not a scatter: x 15 past the edge the wind comes from, y 130, width 260, dir 95 to 110 (or -95 to -110), spread 6, fast 12 to 18, life 18, rate 90, wobble 4 to 8, start 0, stop the last frame. A left and a right one are two effects, not in step.
- kind "scatter": many small bits over the stage (confetti, petals, snow, rain, sparks), "scatter" with one object, its shapes centred on 0 0 and 4 to 9 across (more for one with parts). A bit is all the shapes together (a flower: petals and middle); another colour or form is another scatter. count bits (45 at most, 60 in all) come out from frame start on, over that many frames; all gone by \
frame gone. rise: the frames each flies out from x y to its own place in the area left right top bottom (12 to 20 for a pop; 0: they come in at the top and just fall, top -15; they need 290 / fall frames to the floor, so fall 3 to 4.5 for petals and snow, and over as long as they are to keep coming). Then they go down by fall and sideways by drift a frame, swaying by flutter, turning \
by up to spin degrees a frame (rain: flutter 0, spin 0), small to large in size (1 as drawn), front the share in front of the figure. For a celebration fill the stage: left -5, right 205, top -20, bottom 150, fall 1.6 to 2.2, flutter 5, and out from behind the head; let it fall to the end.
- Wind: three to five long lines, width 3 to 4.5, soft white-blue (#DCEBF7), at different heights, most of them behind the figure. Each is an effect of its own (wind, wind_2, ..: one line in "shapes"), started 5 to 12 frames apart and of its own length. \
A line runs from the first point of its "d" to its last: "d" begins where the wind comes from (blowing to the left: at the right) and ends in a small curl; to goes 0 to 1 in 10 to 16 frames, from follows 6 to 10 frames later. The channel wind blows the hair the same way.
- Rain: a line 10 to 14 long, width 2 to 2.5, some 40, falling 7 to 10 a frame, front 0.5, over the width of its cloud (a cloud on the head: about 100 wide, y 5 to 32, grey #8E99A8).
An attached picture an effect is asked from: take its shape, colours, width and force, drawn again flat, as near to it as they come.
"""


def _obj(props):
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


def schema():
    num, text, arr = {"type": "number"}, {"type": "string"}, lambda x: {"type": "array", "items": x}
    of = lambda x: {"type": "string", "enum": list(x)}  # noqa: E731
    key = _obj({"f": {"type": "integer"}, "v": num})
    numbers = lambda known: arr(_obj({k: num for k in known}))  # noqa: E731
    return arr(_obj({"name": text, "label": text, "kind": of(KINDS), "layer": of(LAYERS), "on": of(ON), "lit": {"type": "boolean"}, "shapes": arr(_obj({"d": text, "color": text, "width": num,
                     "shade": arr(_obj({"kind": of(("linear", "radial")), "dir": num, "stops": arr(_obj({"at": num, "color": text, "opacity": num}))}))})),
                     "pivot": arr(num), "tracks": arr(_obj({"channel": of(TRACKS), "keys": arr(key)})), "bend": numbers(BEND), "stream": numbers(STREAM), "scatter": numbers(SCATTER)}))


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


_ARITY = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "Q": 4, "Z": 0}


def path(d, most=POINTS):
    """A path's data as absolute M L C Q Z of plain numbers, `most` letters and numbers in all; ValueError for anything else in it."""
    if not isinstance(d, str) or not re.fullmatch(r"[\sMmLlHhVvCcQqZz0-9eE.,+-]+", d):
        raise ValueError("path")
    tokens = re.findall(r"[MmLlHhVvCcQqZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", d)
    if not tokens or tokens[0] not in "Mm" or len(tokens) > most or re.sub(r"[\s,]", "", d) != "".join(tokens):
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


def _shade(raw):
    """A gradient of the answer's or of what is kept ({"kind", "dir", "stops": [[at, colour, opacity]]}), or None: the shape's plain colour."""
    raw = raw[0] if isinstance(raw, list) and raw else raw
    if not isinstance(raw, dict) or raw.get("kind") not in ("linear", "radial") or not isinstance(raw.get("stops"), list):
        return None
    stops = []
    for s in raw["stops"]:
        at, color, seen = (s.get("at"), s.get("color"), s.get("opacity")) if isinstance(s, dict) else s if isinstance(s, (list, tuple)) and len(s) == 3 else (None,) * 3
        if _number(at) and _number(seen) and isinstance(color, str) and COLOR.fullmatch(color):
            stops.append([round(max(0.0, min(1.0, at)), 3), color.upper(), round(max(0.0, min(1.0, seen)), 3)])
    stops = sorted(stops, key=lambda s: s[0])[:STOPS]
    turn = raw["dir"] if _number(raw.get("dir")) and raw["kind"] == "linear" else 0
    return {"kind": raw["kind"], "dir": round(max(-360.0, min(360.0, turn)), 1), "stops": stops} if len(stops) > 1 else None


def _shapes(raw):
    out = []
    for s in raw if isinstance(raw, list) else []:
        if isinstance(s, dict) and isinstance(s.get("color"), str) and COLOR.fullmatch(s["color"]) and _number(s.get("width")):
            try:
                got = {"d": path(s.get("d")), "color": s["color"].upper(), "width": round(max(0.0, min(20.0, s["width"])), 2)}
                shade = _shade(s.get("shade")) if not got["width"] else None  # (a line has one colour: the engine's too)
                out.append({**got, "shade": shade} if shade else got)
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


def _numbers(raw, known):
    """The numbers of the one object of `raw`, each within its range; None when one is missing."""
    raw = raw[0] if isinstance(raw, list) and raw else raw
    if not isinstance(raw, dict) or not all(_number(raw.get(k)) for k in known):
        return None
    return {k: (round if whole else lambda v: round(float(v), 2))(max(lo, min(hi, raw[k]))) for k, (lo, hi, whole) in known.items()}


def _stream(raw, frames, room):
    raw = raw[0] if isinstance(raw, list) and raw else raw
    got = _numbers({"stay": 0, **raw}, STREAM) if isinstance(raw, dict) else None  # (none said: from before there was one)
    if got:
        got["start"] = min(got["start"], frames - 1)
        got["stop"] = max(got["start"] + 1, min(frames, got["stop"]))
        got["rate"] = round(min(got["rate"], 30 * min(SEEN, room) / got["life"]), 2)
    return got


def _scatter(raw, frames):
    got = _numbers(raw, SCATTER)
    if not got:
        return None
    for a, b in (("left", "right"), ("top", "bottom"), ("small", "large")):
        got[a], got[b] = sorted((got[a], got[b]))
    got["start"] = min(got["start"], frames - 1)
    got["gone"] = max(got["start"] + 1, min(frames, got["gone"]))
    return got


def clean(raw, frames, fixes=None):
    """The effects of an answer, of the page's or of a file, held to their form. The answer is paid for: one that cannot be read is
    left out and said (`fixes`, Korean), never the motion with it."""
    out, lost, bits, seen = {}, 0, 0, 0
    if not isinstance(raw, list):
        return []
    for e in raw:
        name = e.get("name") if isinstance(e, dict) else None
        if not isinstance(name, str) or not NAME.fullmatch(name) or name in out or len(out) >= MOST or e.get("kind") not in KINDS:
            lost += 1
            continue
        first = out.get(name.split("_")[0], {})
        shapes = _shapes(e.get("shapes")) or first.get("shapes")
        label = " ".join(e["label"].split())[:LABEL_MAX] if isinstance(e.get("label"), str) else ""
        got = {"name": name, **({"label": label} if label else {}), "kind": e["kind"], "layer": e["layer"] if e.get("layer") in LAYERS else "back", "on": e["on"] if e.get("on") in ON else "stage", **({"lit": True} if e.get("lit") is True else {}), "shapes": shapes}
        if e["kind"] == "scatter":
            got["scatter"] = _scatter(e.get("scatter"), frames)
            if got["scatter"]:
                got["scatter"]["count"] = min(got["scatter"]["count"], BITS - bits)
                bits += got["scatter"]["count"]
        elif e["kind"] == "stream":
            got["stream"] = _stream(e.get("stream"), frames, SEEN_ALL - seen) if seen < SEEN_ALL else None
            if got["stream"]:
                seen += got["stream"]["rate"] * got["stream"]["life"] / 30
        else:
            p = e.get("pivot")
            got["pivot"] = [round(max(-300.0, min(500.0, float(v))), 2) for v in p] if isinstance(p, list) and len(p) == 2 and all(map(_number, p)) else [100.0, 140.0]
            got["tracks"] = _tracks(e.get("tracks"), frames)
            bend = _numbers(e.get("bend"), BEND)
            if bend:
                got["bend"] = bend
        if not shapes or (e["kind"] == "scatter" and (not got["scatter"] or got["scatter"]["count"] < 1)) or (e["kind"] == "stream" and not got["stream"]):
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
            times = ("start", "over", "gone") if e["kind"] == "scatter" else ("start", "stop")
            e = {**e, e["kind"]: {**e[e["kind"]], **{n: round(e[e["kind"]][n] * k) for n in times}}}
        out.append(e)
    return out


def ahead(effects):
    """Whether some of them no Lottie can hold (bend, scaleX, scaleY, stream, a gradient, light, a hand, an eye or the mouth, a place between the figure's own layers): the engine gets the effects of such a motion as
    pictures (page.html fxAhead, fxLayers)."""
    return any(e["kind"] == "stream" or e.get("lit") or e.get("on") in ON[3:] or any(s.get("shade") for s in e.get("shapes") or []) or e.get("layer") in ("body", "face") or e.get("bend") or any(c in e.get("tracks", {}) for c in ("scaleX", "scaleY")) for e in effects or [])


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
            moves = {k: e[k] for k in (("tracks", "pivot", "bend") if own["kind"] == "draw" else (own["kind"],)) if e.get(k)}
            out.append({**own, **moves, "name": name})
    return out
