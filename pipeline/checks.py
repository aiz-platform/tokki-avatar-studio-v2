"""An animation's frames as lottie-web draws them (render, tools/render_server.js), and what must not happen between
them (frame_issues). The tests of the acting and tools/judgment_sim look with it.

  pop      something shows for a frame or two and is gone again (a flicker: a part toggled at the wrong frame)
  jump     one frame changes far more than the frames around it (a change meant to ease in, done at once)
"""
import base64
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

DIFF = 40            # channel difference that counts a pixel as changed
POP_PX = 60          # px a frame must change to be a pop
POP_BACK = 0.35      # ...and the frame after must bring back all but this share of it
JUMP_PX = 400        # px a frame must change to be a jump
JUMP_TIMES = 6.0     # ...and this many times the median change of the frames around it
JUMP_AROUND = 6      # frames each side the median is taken over
JUMP_NEXT = 3.0      # ...and this many times the frame before and the one after (a quick move over 3-4 frames is one)
SOLID = 0.3          # share of a change left after eroding it 2 px that makes it a part shown / hidden (a move leaves
                     # thin bands along the edges: a stomp, a shiver)
SHAKE = 3            # pops this many in a row, each within 3 frames of the last, are a shiver (nervous, scared)
THUMB = 200         # px a side of an issue's picture


_renderer = None  # tools/render_server.js, kept open for this process (one Chrome for every render)


def _render_server():
    global _renderer
    if _renderer is None or _renderer.poll() is not None:
        _renderer = subprocess.Popen(["node", str(ROOT / "tools" / "render_server.js")], cwd=str(ROOT / "tools"),
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     text=True)
    return _renderer


def render(lottie, frames, scale=1, on_white=True):
    """[RGBA array] of the frames (lottie-web, as the studio shows it), on white (or as drawn, over nothing)."""
    import shutil
    d = tempfile.mkdtemp()
    try:
        (Path(d) / "a.json").write_text(json.dumps(lottie))
        server = _render_server()
        server.stdin.write(json.dumps({"input": f"{d}/a.json", "outdir": d, "frames": list(frames),
                                       "scale": scale}) + "\n")
        server.stdin.flush()
        answer = json.loads(server.stdout.readline() or '{"error": "the renderer stopped"}')
        if "error" in answer:
            raise RuntimeError(f"render: {answer['error']}")
        out, grids = [], {}
        cw, ch = answer["w"] * scale, answer["h"] * scale
        for i, _ in enumerate(frames):  # frame i: grid i // GRID, cell i % GRID (render_server.js)
            k, cell = divmod(i, answer["grid"])
            if k not in grids:
                grids[k] = Image.open(f"{d}/grid_{k}.png").convert("RGBA")
            col, row = cell % answer["cols"], cell // answer["cols"]
            im = grids[k].crop((col * cw, row * ch, (col + 1) * cw, (row + 1) * ch))
            if not on_white:
                out.append(np.asarray(im))
                continue
            # on white, as seen: a faint part over nothing kept its full color in the PNG (a fading "zZ" counted
            # as shown at once)
            bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
            bg.alpha_composite(im)
            out.append(np.asarray(bg))  # (uint8: compared with cv2, changed)
        return out
    finally:
        shutil.rmtree(d, ignore_errors=True)


def changed(a, b):
    """Mask of the pixels that differ between two frames (on white: the alpha is whole, the colors are compared)."""
    import cv2
    if a.dtype != np.uint8:
        a, b = a.astype(np.uint8), b.astype(np.uint8)
    # the frames as they are (no copy of their colors: slicing the alpha off copied every frame, each time), the
    # largest of the three colors' differences plane by plane (over the last axis it was half of a check's time)
    d = cv2.absdiff(np.ascontiguousarray(a), np.ascontiguousarray(b))
    return cv2.max(cv2.max(d[..., 0], d[..., 1]), d[..., 2]) > DIFF


def _box(mask):
    ys, xs = np.nonzero(mask)
    return [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1] if len(xs) else None


def picture(frames, mask):
    """A PNG data URL: the frames side by side around the change (marked magenta on the last), cropped to it."""
    box = _box(mask)
    H, W = frames[0].shape[:2]
    x0, y0, x1, y1 = box or (0, 0, W, H)
    cx, cy, half = (x0 + x1) // 2, (y0 + y1) // 2, max(x1 - x0, y1 - y0, 60) // 2 + 20
    crop = (max(0, cx - half), max(0, cy - half), min(W, cx + half), min(H, cy + half))
    tiles = []
    for k, f in enumerate(frames):
        im = f.copy()
        if k == len(frames) - 1:
            im[mask] = [255, 0, 255, 255]
        bg = Image.new("RGBA", (W, H), (255, 255, 255, 255))
        bg.alpha_composite(Image.fromarray(im.astype(np.uint8)))
        tile = bg.crop(crop)
        side = THUMB * tile.width // max(tile.width, tile.height)
        tiles.append(tile.resize((max(side, 1), THUMB * tile.height // max(tile.width, tile.height))))
    out = Image.new("RGB", (sum(t.width for t in tiles) + 4 * (len(tiles) - 1), max(t.height for t in tiles)), "white")
    x = 0
    for t in tiles:
        out.paste(t, (x, 0))
        x += t.width + 4
    buf = io.BytesIO()
    out.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def _solid(mask):
    """Is the change a part shown or hidden (a blob), not a part moved (thin bands along its edges)?"""
    from scipy import ndimage
    return ndimage.binary_erosion(mask, iterations=2).sum() >= SOLID * max(mask.sum(), 1)


def _shakes(issues):
    """The pops but the runs of them (a shiver on purpose)."""
    pops = sorted((i for i in issues if i["kind"] == "pop"), key=lambda i: i["frame"])
    runs, run = [], []
    for i in pops:
        if run and i["frame"] - run[-1]["frame"] > 3:
            runs.append(run)
            run = []
        run.append(i)
    runs.append(run)
    shaking = {id(i) for r in runs if len(r) >= SHAKE for i in r}
    return [i for i in issues if id(i) not in shaking]


def frame_issues(images, fps):
    """[issue] of a run of frames: pops and jumps (see the module's doc)."""
    n = len(images)
    diffs = [None] + [changed(images[f - 1], images[f]) for f in range(1, n)]
    counts = np.array([0] + [int(d.sum()) for d in diffs[1:]])
    issues, taken = [], set()
    for f in range(1, n - 1):
        for span in (1, 2):  # something shown for one or two frames and gone again
            g = f + span
            if g >= n or f in taken:
                continue
            into = counts[f]
            if into <= POP_PX or (span == 1 and counts[g] <= POP_PX) or (span == 2 and counts[g] <= 0):
                continue  # (the frame comparisons below only where something changed enough)
            out = counts[g] if span == 1 else int(changed(images[f + 1], images[g]).sum())
            if out <= POP_PX:
                continue
            again = changed(images[f - 1], images[g])
            if int(again.sum()) < POP_BACK * min(into, out):
                mask = diffs[f] & ~again
                if mask.sum() > POP_PX and _solid(mask):
                    issues.append({"kind": "pop", "frame": f, "px": int(mask.sum()), "box": _box(mask),
                                   "message": f"{f}프레임에 {'한' if span == 1 else '두'} 프레임만 보였다 사라지는 곳이 있습니다(깜빡임)",
                                   "image": picture([images[f - 1], images[f], images[g]], mask)})
                    taken.update(range(f, g + 1))
    for f in range(1, n):
        if f in taken:
            continue
        around = [counts[k] for k in range(max(1, f - JUMP_AROUND), min(n, f + JUMP_AROUND + 1)) if k != f]
        base = float(np.median(around)) if around else 0.0
        near = max(counts[f - 1] if f > 1 else 0, counts[f + 1] if f + 1 < n else 0)
        if counts[f] > JUMP_PX and counts[f] > JUMP_TIMES * max(base, 1.0) and counts[f] > JUMP_NEXT * max(near, 1):
            issues.append({"kind": "jump", "frame": f, "px": int(counts[f]), "box": _box(diffs[f]),
                           "message": f"{f}프레임에서 한 번에 크게 바뀝니다(앞뒤 프레임 변화의 {counts[f] / max(base, 1):.0f}배)",
                           "image": picture([images[f - 1], images[f]], diffs[f])})
    return _shakes(issues)


def _through_end(lottie):
    """The lottie one frame longer: a player shows frames 0 .. op-1, and a motion is back at rest on frame op."""
    out = json.loads(json.dumps(lottie))
    for layer in out["layers"]:
        if layer.get("op") == lottie["op"]:
            layer["op"] = lottie["op"] + 1
    out["op"] = lottie["op"] + 1
    return out


_RIGS = {}  # live_compose's rigs, kept for the process (rigging a combination took longer than its acting)


def _live(catalog, selection, motion, acting=False):
    import catalog_rig
    lottie, missing = catalog_rig.live_compose(catalog, selection, motion, catalog_rig.reference_head_box(catalog),
                                               _RIGS, acting=acting)
    return lottie
