"""Stage 0 of the item maker (docs/superpowers/specs/2027-01-01-item-maker-design.md, 10): can the AI draw in this style?

usage: MOTION_AI=claude-code AVATAR_CATALOG_DIR=tests/fixtures/catalog .venv/bin/python tools/item_trial.py [--only top-color] [--takes 2]

Twelve requests (a colour or a pattern, a changed outline, a new form; a top, a hair, a hat, a thing on the back), each
drawn twice, by item_make; what was answered is not asked again (each ask costs): only drawn anew from its answer. Writes build/item_trial/<request>-<take>.json
and index.html: the base, each take alone and worn, what the checks say, whether its parts hang on the same bones as the base's,
cost and seconds. The designer's own word on each is given there and copied out.
"""
import argparse
import base64
import copy
import html
import json
import os
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "tools" / "pose_rig_lab")]

OUT = ROOT / "build" / "item_trial"
os.environ["AVATAR_CATALOG_ITEMS_DIR"] = str(OUT / "work")  # (the scenes of a drawing under the base's name: not where the studio keeps the base's own)

import resvg_py  # noqa: E402

import ai_client  # noqa: E402
import catalog_rig  # noqa: E402
import item_brief  # noqa: E402
import item_make  # noqa: E402
import outfit_drafts  # noqa: E402
from catalog_model import Catalog  # noqa: E402
from svg_flatten import flatten, to_svg  # noqa: E402

AT_ONCE = 4
RIGGING = threading.Lock()  # (two drawings of one base would be rigged in one folder)
KINDS = {"color": "색 · 무늬", "shape": "모양 바꾸기", "new": "새 모양"}
TRIALS = {
    "top-color": ("top", "top003", "옷을 하늘색으로 바꾸고 가슴에 흰색 가로줄 두 개를 넣어줘"),
    "top-shape": ("top", "top001", "소매를 반팔로 줄이고 목을 브이넥으로 바꿔줘"),
    "top-new": ("top", "top003", "세일러복 상의로 만들어줘. 몸판은 흰색, 남색 큰 깃에 흰 줄 하나, 가슴에 빨간 리본"),
    "hair-color": ("hair", "hair023", "머리 끝 3분의 1만 분홍색으로 물든 투톤으로 해줘"),
    "hair-shape": ("hair", "hair020", "뒷머리를 허리까지 내려오는 긴 생머리로 바꿔줘. 앞머리는 그대로"),
    "hair-new": ("hair", "hair031", "동그란 머리 대신 어깨까지 길게 늘어진 양갈래로 해줘. 묶은 곳에 빨간 머리끈"),
    "hat-color": ("headwear", "headwear010", "빨간색과 흰색 줄무늬 비니로 바꾸고 방울은 흰색으로"),
    "hat-shape": ("headwear", "headwear009", "챙을 없애고 양쪽에 귀덮개가 내려오는 모자로 바꿔줘"),
    "hat-new": ("headwear", "headwear035", "고양이 말고 토끼로 바꿔줘. 위로 길게 선 귀 두 개, 분홍색 귓속, 볼터치"),
    "back-color": ("bditem", "backitem004", "날개 끝을 하늘색으로 물들이고 깃털 결을 몇 줄 넣어줘"),
    "back-shape": ("bditem", "backitem014", "리본 아래로 늘어진 끈을 더 길고 넓게, 끝은 둥글게 해줘"),
    "back-new": ("bditem", "backitem005", "칼 대신 통기타를 등에 비스듬히 멘 모습으로 바꿔줘"),
}
WITH = {"top": {"bottom": "bottom001"}, "bditem": {"top": "top001", "bottom": "bottom001"}}


def layers_of(catalog, slot, item):
    return [(x.layer_key, x.svg.read_text()) for x in sorted(catalog.item_layers(slot, item), key=lambda x: x.band)]


def png(svg, wide):
    return bytes(resvg_py.svg_to_bytes(svg_string=svg, width=wide))


def alone(layers, colors):
    return _painted([flatten(svg)[0] for _, svg in layers], colors)


def worn(catalog, slot, item, layers, colors, more=()):
    """The item's layers as given, on the default avatar (`more`: what else it wears)."""
    given = dict(layers)
    selection = {**WITH.get(slot, {}), **dict(more), slot: item}
    return _painted([flatten(given[x.layer_key] if (x.slot, x.item) == (slot, item) and x.layer_key in given else x.svg.read_text())[0]
                     for x in catalog.layers(selection) if (x.slot, x.item) != (slot, item) or x.layer_key in given], colors)


def _painted(groups, colors):
    paths = [p for g in groups for p in g]
    for p in paths:
        if p["color_id"] in colors:
            p["fill"] = colors[p["color_id"]]
    return to_svg(paths, 200, 280)


def moves(catalog, slot, item, layers, box):
    """What the item's parts hang on, worked out under the base's name with its drawing in place (the design's 대역):
    an outfit's pieces of each bone, else each part's bone and the track that hides it."""
    here = copy.copy(catalog)
    here.raw = copy.deepcopy(catalog.raw)
    here.slots = here.raw["slots"]
    with tempfile.TemporaryDirectory() as tmp:
        record = here.item(slot, item)
        record["layers"] = [x for x in record["layers"] if x["layerKey"] in dict(layers)]
        for x in record["layers"]:
            f = Path(tmp) / f"{x['layerKey']}.svg"
            f.write_text(dict(layers)[x["layerKey"]])
            x["assets"]["svg"] = str(f)
        if slot in item_make.OUTFITS:
            import parts_v2
            bands = catalog.bands

            class Here(parts_v2.WithSetups):
                def item_layers(self, s, i):
                    if (s, i) != (slot, item):
                        return super().item_layers(s, i)
                    return [parts_v2.Layer(slot, slot, item, Path(tmp) / f"{slot}.svg", None, bands.get(slot, 0))]
            got = parts_v2.convert(Here(), box, slot, item)
            return sorted({str(p.get("bone") or p.get("part")) for p in got["pieces"]})
        _, rig, _, owned = catalog_rig.item_rig(here, slot, item, box, Path(tmp) / "work")
        return sorted(f"{p.get('bone')} {rig.opacity_alias.get(p['name'], '')}".strip() for p in rig.parts if p["name"] in owned)


def one(catalog, box, name, take, kept=None):
    slot, item, request = TRIALS[name]
    base = layers_of(catalog, slot, item)
    shapes, colors = item_make.shapes_of(base), catalog.colors({slot: item})
    k = catalog_rig.CANVAS[0] / 200
    boxes = []
    for s, p in zip(shapes, [p for _, svg in base for p in flatten(svg, k)[0]], strict=True):
        from svgpathtools import parse_path
        x0, x1, y0, y1 = parse_path(p["d"]).bbox()
        boxes.append({"n": s["n"], "box": [x0, y0, x1, y1]})
    image = lambda b: {"mediaType": "image/png", "data": base64.b64encode(b).decode()}  # noqa: E731
    began = time.monotonic()
    got = {"name": name, "take": take, "slot": slot, "item": item, "request": request, "ok": False, "why": "", "fixes": [], "layers": []}
    try:
        said = kept or item_make.ask(request, slot, shapes, image(item_brief.item_picture(catalog, slot, item, boxes)),
                                     image(png(worn(catalog, slot, item, base, colors), 600)))
        got |= {"answer": said["answer"], "usage": said["usage"]}
    except ai_client.MotionAIError as e:
        return got | {"why": str(e), "asked": False}
    got["seconds"] = kept["seconds"] if kept else round(time.monotonic() - began)
    try:
        edits, got["fixes"] = item_make.clean_edits(said["answer"], shapes)
        made = item_make.apply_edits(base, edits)
        for key, svg in made:
            if slot in item_make.OUTFITS:
                outfit_drafts._fits(key, svg)
        got |= {"layers": made, "ok": True}
    except ValueError as e:
        return got | {"why": str(e)}
    try:
        with RIGGING:
            was, now = moves(catalog, slot, item, base, box), moves(catalog, slot, item, made, box)
        got["moves"] = {"same": was == now, "was": was, "now": now}
    except Exception as e:  # noqa: BLE001 - whatever the rigging makes of a drawing it cannot take is the finding
        got["moves"] = {"error": f"{type(e).__name__}: {e}"[:200]}
    return got


def page(catalog, rows):
    say = lambda t: html.escape(item_make.cut(t))  # noqa: E731
    img = lambda svg, w, t: f'<figure><img width="{w}" src="data:image/svg+xml;base64,{base64.b64encode(svg.encode()).decode()}" alt=""><figcaption>{t}</figcaption></figure>'  # noqa: E731
    cost = sum(r.get("usage", {}).get("costUsd", 0) for r in rows)
    out = [f"<h1>AI 그림 시험</h1><p>{len(rows)}개 중 검사 통과 {sum(r['ok'] for r in rows)}개 · 모두 ${cost:.2f} · "
           "그림마다 하나를 고른 뒤 맨 아래 「결과 복사」를 눌러 주세요.</p>"]
    for name, (slot, item, request) in TRIALS.items():
        takes = [r for r in rows if r["name"] == name]
        if not takes:
            continue
        colors, base = catalog.colors({slot: item}), layers_of(catalog, slot, item)
        hat = [("headwear", "headwear010")] if slot == "hair" else []
        out.append(f"<section><h2>{say(request)}</h2><p class=k>{KINDS[name.split('-')[1]]} · 베이스 {item}</p><div class=row>"
                   f"<div class=take><b>베이스</b><div class=pics>{img(alone(base, colors), 190, '그림만')}{img(worn(catalog, slot, item, base, colors), 190, '입힌 모습')}</div></div>")
        for r in takes:
            got = f"{name}-{r['take']}"
            pics = ""
            if r["ok"]:
                pics = img(alone(r["layers"], colors), 190, "그림만") + img(worn(catalog, slot, item, r["layers"], colors), 190, "입힌 모습")
                if hat:
                    pics += img(worn(catalog, slot, item, r["layers"], colors, hat), 190, "모자를 썼을 때")
            m = r.get("moves") or {}
            notes = [say(r.get("answer", {}).get("about", ""))]
            notes += [f"안 됨: {say(r['why'])}"] if r["why"] else []
            notes += [f"맞춘 것: {say(f)}" for f in r["fixes"]]
            notes += [f"못 그린 것: {say(c.get('what'))} → {say(c.get('instead'))}" for c in r.get("answer", {}).get("cannot") or [] if isinstance(c, dict)]
            notes += ["움직임을 만들지 못함: " + say(m["error"])] if "error" in m else ["붙는 뼈가 베이스와 같음" if m["same"] else "붙는 뼈가 베이스와 다름"] if m else []
            u = r.get("usage") or {}
            notes += [f"{r.get('seconds', 0)}초 · ${u.get('costUsd', 0):.2f}"]
            picks = "".join(f'<label><input type=radio name="{got}" value="{v}">{v}</label>' for v in ("그대로 쓴다", "조금 고치면 쓴다", "못 쓴다"))
            out.append(f"<div class=take><b>{r['take']}번</b><div class=pics>{pics}</div><ul>{''.join(f'<li>{n}</li>' for n in notes if n)}</ul><div class=pick>{picks}</div></div>")
        out.append("</div></section>")
    return ("<!DOCTYPE html><html lang=ko><meta charset=utf-8><title>AI 그림 시험</title><style>"
            "body{font:14px/1.5 system-ui;margin:24px;color:#222;background:#fff}h1{font-size:20px}h2{font-size:16px;margin:0}section{border-top:1px solid #ddd;padding:16px 0}"
            ".k{margin:0 0 8px;color:#666}.row{display:flex;gap:20px;flex-wrap:wrap}.pics{display:flex;gap:6px}figure{margin:0;background:#eef1f4;border-radius:8px;text-align:center}"
            "figcaption{font-size:12px;color:#555}ul{max-width:560px;margin:8px 0;padding-left:18px}.pick label{margin-right:12px}button{font-size:14px;padding:8px 14px}</style>"
            + "".join(out) + "<button id=copy>결과 복사</button> <span id=said></span><script>"
            "const K='item-trial',kept=JSON.parse(localStorage[K]||'{}');"
            "document.querySelectorAll('input').forEach(i=>{i.checked=kept[i.name]===i.value;i.onchange=()=>{kept[i.name]=i.value;localStorage[K]=JSON.stringify(kept)}});"
            "copy.onclick=async()=>{const t=Object.entries(kept).sort().map(e=>e.join(': ')).join('\\n');await navigator.clipboard.writeText(t);said.textContent=Object.keys(kept).length+'개를 복사했습니다'}"
            "</script></html>")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", choices=list(TRIALS), default=list(TRIALS))
    ap.add_argument("--takes", type=int, default=2)
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    catalog = Catalog()
    box = catalog_rig.reference_head_box(catalog)
    wanted = [(n, t) for t in range(1, args.takes + 1) for n in args.only]

    def go(w):
        f = OUT / f"{w[0]}-{w[1]}.json"
        r = one(catalog, box, *w, json.loads(f.read_text()) if f.exists() else None)
        if r.get("asked", True):  # (one that could not be asked is asked again the next time)
            f.write_text(json.dumps(r, ensure_ascii=False, indent=1))
        print(f"{w[0]}-{w[1]}: {'통과' if r['ok'] else '안 됨 ' + r['why']} · {r.get('seconds', 0)}초 · ${r.get('usage', {}).get('costUsd', 0):.3f} · {r.get('moves')}", flush=True)
    with ThreadPoolExecutor(AT_ONCE) as pool:
        list(pool.map(go, wanted))
    rows = [json.loads(f.read_text()) for f in sorted(OUT.glob("*-[0-9].json"))]
    (OUT / "index.html").write_text(page(catalog, rows))
    print(OUT / "index.html")


if __name__ == "__main__":
    main()
