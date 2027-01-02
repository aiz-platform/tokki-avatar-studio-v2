"""점검하고 고치기: what the checks found in a 시안 told to Claude with its pictures, and whether the version it drew is better.
The studio's server asks (run_words_mend): docs/parts-v2.md 「점검하고 고치기」."""
import base64
import io
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import outfit_drafts
import resvg_py
from app_paths import page_script
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
ROUNDS = 2   # asked again at most so often, each from the best so far
PICTURES = 3
MOST = .25  # of the drawing changed at most: a hairband mended by filling it in to a cap is over it (2027-01-02)
NEAR = 3
HOW = {  # what mends each (one of the clothes', not named here, by what the check says)
    "입은 틈": "the background shows through a small gap beside it: move or bend that edge the least that lays it on the head, the hair or the face there, overlapping by 1.5 or more. A band stays a band of its own width, moved down as a whole: never fill the space within it",
    "눈을 가림": "it covers an eye: take it off the eye", "입을 가림": "it covers the mouth: take it off the mouth",
    "모자 밖 머리": "the hair under it comes out over the hat's edge: the hat must cover it", "떨어진 조각": "a tiny bit lies apart: take it away or join it",
    "거의 안 보임": "the body hides nearly all of it: bring what tells it out beside the body", "손에서 떨어짐": "no hand touches it: its handle must pass a hand, (80, 200) or (120, 200)",
    "캔버스 밖": "it is cut off at the canvas: keep it within x 10 to 190, y 8 to 260",
    "꺾임": "the cloth's edge has a corner where the joint bends: make the edge one smooth line there, with no detail that ends at the joint",
    "안쪽 꺾임": "a line inside the cloth has a corner where the joint bends: keep lines off the joint, or whole across it as a plain band",
}


def left(one):
    """The places of a version (outfit_drafts.read) still to be looked at, those for the designer alone to judge aside."""
    fine = {(n["pose"], n["with"]) for n in one["notes"] if n["ok"]}
    return [p for p in one["places"] if (p["pose"], p["with"]) not in fine and not p.get("judge")]


def _spots(places):
    return sum(len(p["at"]) for p in places)


def _kinds(places):
    return {s.split(" (")[0] for p in places for s in p["says"]}


def why_not(before, after, share):
    """What is wrong with a version drawn to mend another, told to Claude in the next round; "" when it is better: less left to look
    at, nothing of another kind, and still the same design (share: how much of the first drawing is changed)."""
    if share > MOST:
        return f"it changed {share:.0%} of the drawing, which made another design of it: mend only the ringed place, by the smallest change"
    if not _kinds(after) <= _kinds(before):
        return "it brought another fault: " + " · ".join(sorted(_kinds(after) - _kinds(before)))
    return "" if _spots(after) < _spots(before) else "the same is still found there"


def _png(img):
    out = io.BytesIO()
    img.convert("RGB").save(out, "PNG")
    return base64.b64encode(out.getvalue()).decode()


def _worn_shots(key, v, places):
    """Each place on the avatar it was found on, whole and near."""
    import worn_check
    from catalog_model import Catalog
    slot, k, out = key[:-3], 8, []
    catalog, _, _ = outfit_drafts.worn(Catalog(), {slot: f"{key}@{v}"})
    base = outfit_drafts.base_of(key)
    for p in places:
        img = Image.new("RGBA", (200 * k, 280 * k), "#EEF1FA")
        for layer in catalog.layers({**(p.get("on") or worn_check.first(catalog)), slot: base}):
            one = Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=layer.svg.read_text(encoding="utf-8"), width=200 * k, height=280 * k)))).convert("RGBA")
            img.alpha_composite(one if one.size == img.size else one.resize(img.size))
        pen = ImageDraw.Draw(img)
        for x, y in p["at"]:
            pen.ellipse([(x - 5) * k, (y - 5) * k, (x + 5) * k, (y + 5) * k], outline="#ff00c8", width=k // 2)
        x, y = p["at"][0]
        pair = Image.new("RGB", (1200, 600))
        pair.paste(img.crop((0, 0, 200 * k, 200 * k) if y < 160 else (0, 60 * k, 200 * k, 260 * k)).resize((600, 600)).convert("RGB"), (0, 0))
        pair.paste(img.crop(tuple(int(n * k) for n in (x - 20, y - 20, x + 20, y + 20))).resize((600, 600)).convert("RGB"), (600, 0))
        out.append(_png(pair))
    return out


def _posed_shots(key, v, places):
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "page.html").write_text(outfit_drafts.page(key, v), encoding="utf-8")
        (Path(tmp) / "places.json").write_text(json.dumps([{k: p[k] for k in ("pose", "with", "at")} for p in places]))
        done = subprocess.run([*page_script("draft_shots.js"), f"{tmp}/page.html", f"{tmp}/places.json"], cwd=ROOT / "tools", capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(done.stderr[-300:] or "draft_shots.js failed")
    return json.loads(done.stdout)


def told(key, v, places):
    """(the request as the designer reads it, what Claude is told besides, its pictures [{"mediaType", "data"}])."""
    found, worn = outfit_drafts.found(key, v), key[:-3] in outfit_drafts.WORN_ON
    at = {(p["pose"], p["with"]) for p in places}
    found = [f for f in found if (f["pose"], f.get("with") or f.get("bottom") or "") in at and f["at"] in [a for p in places for a in p["at"]]]
    lines = []
    for f in found[:12]:
        size = next((f"{k} {f[k]}" for k in ("size", "area", "off", "length") if f.get(k)), "")
        lines.append(f"- pose {f['pose']}, about ({f['at'][0]:.0f}, {f['at'][1]:.0f}){', ' + size if size else ''}: {HOW.get(f['kind'], outfit_drafts.SAYS.get(f['kind'], f['kind']))}"
                     + (f" [{f['when']}]" if f.get("when") else ""))
    shown = places[:PICTURES]
    for p in shown:
        p["on"] = next((f["on"] for f in found if f["pose"] == p["pose"] and f.get("on")), None)
    pictures = (_worn_shots if worn else _posed_shots)(key, v, shown)
    note = ("It was worn and checked by machine, and only what was found is to be mended. The reference pictures show it: the whole figure, and the ringed place near. Found:\n" + "\n".join(lines) +
            ("" if worn else "\nA place is where it is seen in that pose, not where the recipe draws it: find the step that makes it. ") +
            "\nKeep the design, the colours and every step that has no part in it number for number.")
    ask = f"점검에서 나온 볼 곳 {len(places)}개 고치기: " + " · ".join(sorted(_kinds(places)))
    return ask, note, [{"mediaType": "image/png", "data": d} for d in pictures]


def changed(was, now):
    """How much of a drawing is another colour or shape than before, 0 to 1 ({layer key: SVG} both). What only moved by up to
    NEAR is the same: a thin band laid 2 lower was half changed, pixel on pixel."""
    def other(a, b):  # (nothing like it in the other, near)
        least = np.full(a.shape[:2], 255)
        for dy in range(-NEAR, NEAR + 1):
            for dx in range(-NEAR, NEAR + 1):
                least = np.minimum(least, np.abs(a - np.roll(b, (dy, dx), (0, 1))).max(2))
        return (least > 25) & (a[..., 3] > 25)
    diff = all_ = 0
    for k in was.keys() | now.keys():
        a, b = (np.asarray(Image.open(io.BytesIO(bytes(resvg_py.svg_to_bytes(svg_string=x[k], width=200, height=280)))).convert("RGBA"), dtype=int) if k in x else np.zeros((280, 200, 4), int) for x in (was, now))
        diff += (other(a, b) | other(b, a)).sum()
        all_ += ((a[..., 3] > 25) | (b[..., 3] > 25)).sum()
    return float(diff / max(all_, 1))
