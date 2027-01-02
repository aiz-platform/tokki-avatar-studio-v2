"""시안: a designer's item before the admin has it, uploaded as an SVG (the 아이템 tab's 「+ SVG 올리기」) or begun as a copy of one
of the catalog's, its 베이스 (「이걸로 새로 만들기」).

outfit_drafts/<slot>9NN/ (not in git; app_paths.data_path) keeps draft.json {"slot", "name", "confirmed"?: the version
확정 (nothing of the draft changes then), "adopted"?: the catalog's item it became (반영), "base"?: the catalog's item it was
begun from, never another later, "layers"?: that item's layer keys} and a folder a version
uploaded, v1, v2, ...: drawing.svg (as uploaded, byte for byte: what the admin is given in the end; the first of "layers",
the others drawing.<layer key>.svg), items.json (it made parts v2), effect.json (what moves otherwise than in its base:
item_effect.py) and found.json (what the checks found), all by tools/pose_rig_lab/draft.py, or error.txt when it failed;
notes.json is what the designer said of its pictures (note), parts.json the pieces they changed (set_parts), recipe.json
what Claude drew it from (말로 만들기: words_make.py; on this Mac only, not in a work zip: a version with none is changed by its drawing).
One with a base is made and worn as that item with its drawing put in place of it (stand_in): what the code and the settings
have by an item's number (a skirt, a box carried in both arms, its parts that move) is so its own too.
The drawing comes from outside: clean_svg takes only plain shapes in plain paint, and refuses the rest saying why.
"""
import copy
import hashlib
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import regions
from app_paths import data_path

ROOT = Path(__file__).resolve().parent.parent
SLOTS = {"top": "상의", "bottom": "하의", "shoes": "신발", "socks": "양말", "setup": "셋업", "hair": "헤어", "headwear": "헤드웨어", "headitem": "헤드템",
         "faceitem": "페이스템", "facedeco": "페이스데코", "beard": "수염", "bditem": "백아이템", "bddeco": "아이템"}
OUTFITS = ("top", "bottom")  # cut into pieces and bent
SETUP = ("top", "bottom", "shoes")  # a whole outfit's layers, each cut and worn as one of its own
FEET = ("shoes", "socks")  # drawn from the front, taken as they are (tools/pose_rig_lab/foot_drafts.py): no pieces to mend
BY_WORDS = (*OUTFITS, "setup", *FEET, "hair", "headwear", "headitem", "faceitem", "facedeco", "beard", "bditem", "bddeco")  # 말로 만들기 (words_make.py)
WORN_ON = tuple(s for s in SLOTS if s not in (*OUTFITS, *FEET, "setup"))  # on the head, the back, in a hand: drawn by parts_v2_avatar.py; only from a base
GIVEN = ROOT / "catalog" / "made_items"  # drafts given to every Mac with the repository (take_given)
FIRST, LAST = 901, 999  # the catalog's own numbers are far under these
KEY = re.compile(rf"({'|'.join(SLOTS)})9\d\d")
WORN_DRAFT = re.compile(rf"((?:{'|'.join(SLOTS)})9\d\d)@([1-9]\d{{0,2}})")  # a version as an avatar's selection names it
BASE = re.compile(r"[A-Za-z]+\d{3}")
LAYER = re.compile(r"[a-z_]{1,30}")
ITEM = re.compile(r"(top|bottom|setup|shoes|socks|spitem)[0-8]\d\d")  # an outfit of the catalog: looked at and given memos here as a draft is
WHOLE = {"setup": "셋업", "spitem": "스페셜"}  # worn alone, each in a list of its own
V2_LIST = ROOT / "catalog" / "rig_test" / "v2_items.json"  # (build.py: those the page has)
BOTTOMS_V2 = ROOT / "tools" / "pose_rig_lab" / "bottoms_v2"  # (the catalog's bottoms drawn again with fewer points: parts_v2.py)
ITEM_TYPES = ROOT / "tools" / "pose_rig_lab" / "item_types.json"
MAX_SVG = 1 << 20
MAX_NAME = 40
MAX_MEMO = 1000
AUTHOR = re.compile(r"[^\x00-\x1f\x7f\u2028\u2029<>]{0,64}")
# where a top or a bottom is on the canvas: the catalog's tops begin at y 131-156, its bottoms at 171-182, all round x 100
MIDDLE, OFF, WAIST, HIGHEST, LOWEST = 100, 5, 165, 125, 190
WORN = re.compile(r"(top|bottom|shoes)/[a-z]+\d{3}|")
NS = "{http://www.w3.org/2000/svg}"
SHAPES = {"path", "rect", "circle", "ellipse", "line", "polyline", "polygon"}
TAGS = SHAPES | {"svg", "g", "defs", "clipPath", "title", "desc"}
PAINT = {"fill", "stroke"}
NUMBERS = {"x", "y", "width", "height", "rx", "ry", "cx", "cy", "r", "x1", "y1", "x2", "y2", "fill-opacity",
           "stroke-opacity", "opacity", "stroke-width", "stroke-miterlimit"}
WORDS = {"fill-rule", "clip-rule", "stroke-linecap", "stroke-linejoin"}
COLOUR = re.compile(r"#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6}|none|black|white")
WHY = {"mask": "마스크", "filter": "효과(그림자 · 흐림)", "image": "이미지", "text": "글자(윤곽선으로 바꿔 주세요)",
       "linearGradient": "그라데이션", "radialGradient": "그라데이션", "style": "<style>", "use": "심볼(<use>)",
       "pattern": "패턴 채우기"}
# the findings shown (볼 곳): bigger than what the outfits looked at and kept still have (the whole check of 2026-12-25);
# one with no size, and those not named here (끊김, 무늬 빠짐, the combinations'), always
BIG = {"꺾임": ("off", 0.75), "안쪽 꺾임": ("off", 0.75), "틈": ("area", 0.5), "조각": ("area", 0.5),
       "피부 비침": ("length", 6.0), "맨다리 틈": ("length", 2.0), "턱": ("length", 99), "각진 곡선": ("corners", 99)}
SAYS = {"꺾임": "가장자리가 꺾여 보입니다", "안쪽 꺾임": "옷 안쪽 선이 꺾여 보입니다", "틈": "조각 사이로 배경이 보입니다",
        "조각": "작은 조각이 떨어져 보입니다", "끊김": "몸이나 팔이 끊겨 보입니다", "맨살 선": "맨살 위에 없던 선이 보입니다",
        "피부 비침": "옷 가장자리로 살이 가늘게 보입니다", "맨다리 틈": "맨다리에 가는 틈이 보입니다",
        "무늬 빠짐": "그림에 있던 무늬가 줄었습니다", "허리 틈": "상의와 하의 사이로 배경이 보입니다",
        "신발 틈": "신발과 다리 사이로 배경이 보입니다", "상의 조각": "상의가 하의 옆으로 가늘게 나옵니다",
        "하의 조각": "하의가 상의나 다리 옆으로 가늘게 나옵니다", "신발 조각": "신발이 바지 옆으로 가늘게 나옵니다",
        "살 조각": "살이 하의 옆으로 가늘게 나옵니다", "배 위 하의": "하의가 배 위로 뾰족하게 올라옵니다",
        "팔 비침": "뒤에 있는 팔이 하의 사이로 보입니다", "옆선 턱": "옆선이 계단처럼 꺾입니다(그렇게 그린 것이면 괜찮습니다)",
        "앞뒤가 튐": "움직이다가 몸의 앞뒤가 바뀌면서 조각이 갑자기 나타납니다", "숨은 손이 보임": "뒤로 숨긴 손이 옷 옆이나 아래로 보입니다",
        "발목 길이가 바뀜": "움직이다가 신발 위 발목이 길어지거나 짧아집니다",
        "모양이 튐": "움직이다가 옷의 모양이 한 프레임에 바뀝니다",
        # (worn on the head, the back or in a hand: worn_check.py, hat_check.py)
        "입은 틈": "머리나 얼굴과의 사이로 배경이 작게 보입니다", "눈을 가림": "눈을 가립니다", "입을 가림": "입을 가립니다",
        "모자 밖 머리": "머리카락이 모자 위로 나옵니다", "떨어진 조각": "아주 작은 조각이 따로 떨어져 있습니다",
        "거의 안 보임": "몸에 가려 거의 보이지 않습니다", "손에서 떨어짐": "어느 손에도 닿지 않습니다", "캔버스 밖": "그림이 화면 밖으로 잘립니다",
        "모자가 기준보다 넓음": "손을 들 때 손이 가려질 수 있습니다", "모자가 팔꿈치를 가림": "손을 들 때 팔꿈치를 가립니다"}
JUDGED = {"모자가 기준보다 넓음", "모자가 팔꿈치를 가림"}  # what may be as it is meant: for the designer to say, not for 점검하고 고치기 (it cut a wizard's brim off)
# found, and decided to be no fault (docs/release-check.md): kind, pose, where, within, no larger than, why
KNOWN = (("틈", "팔짱", (109.6, 162.5), 3, 4, "팔과 몸통 사이의 빈 곳입니다. 기본 셔츠(top001)에도 있어 고치지 않아도 됩니다"),)
_lock = threading.Lock()
_going = set()  # (key, v) queued or being made by this server


def folder():
    return Path(os.environ.get("AVATAR_OUTFIT_DRAFTS_DIR") or data_path("outfit_drafts"))


def _number(v):
    return re.fullmatch(r"[-+]?(\d+\.?\d*|\.\d+)(e[-+]?\d+)?(px)?", v.strip(), re.I) is not None


def _whole(el):
    """Whether a rect covers the whole drawing."""
    def of(k):
        v = el.get(k, "0")
        return float(v.strip().removesuffix("px")) if _number(v) else 0.0
    return of("x") <= 0 and of("y") <= 0 and of("width") >= 200 and of("height") >= 280


def clean_svg(text):
    """An uploaded drawing looked over: ValueError (Korean) when it is not plain shapes in plain paint on the 200 × 280
    canvas. Nothing in it is changed."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("SVG 파일이 비어 있습니다")
    if len(text.encode()) > MAX_SVG:
        raise ValueError("SVG 파일은 1 MB까지 올릴 수 있습니다")
    if re.search(r"<!(DOCTYPE|ENTITY)|<\?(?!xml\s)", text, re.I):
        raise ValueError("SVG에 쓸 수 없는 선언(DOCTYPE · ENTITY)이 있습니다. Figma에서 다시 내보내 주세요")
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        raise ValueError("SVG 파일을 읽을 수 없습니다. 파일이 깨졌는지 확인해 주세요") from None
    if root.tag != NS + "svg":
        raise ValueError("SVG 파일이 아닙니다")
    box = re.split(r"[\s,]+", (root.get("viewBox") or f"0 0 {root.get('width')} {root.get('height')}").strip())
    if [v.removesuffix("px") for v in box] != ["0", "0", "200", "280"]:
        raise ValueError(f"캔버스 크기는 200 × 280이어야 합니다 (지금 {' '.join(box[2:])})")
    clips, bad, shapes, points = set(), [], 0, 0
    cuts = {id(el) for clip in root.iter(NS + "clipPath") for el in clip}
    for el in root.iter():
        tag = el.tag.removeprefix(NS) if isinstance(el.tag, str) else "?"
        if tag not in TAGS:
            bad.append(WHY.get(tag, f"<{tag.split('}')[-1][:20]}>"))
            continue
        if tag == "clipPath":  # (Figma's own round a whole frame: it cuts nothing)
            inside = list(el)
            if len(inside) != 1 or inside[0].tag != NS + "rect" or not _whole(inside[0]) or inside[0].get("transform"):
                bad.append("클리핑(clipPath)")
            clips.add(el.get("id"))
        for k, v in el.attrib.items():
            if k in PAINT:
                ok = COLOUR.fullmatch(v.strip()) is not None
                if "url(" in v:
                    bad.append("그라데이션")
                    continue
            elif k in NUMBERS:
                ok = _number(v)
            elif k in WORDS:
                ok = re.fullmatch(r"[a-z-]+", v) is not None
            elif k == "d":
                ok = re.fullmatch(r"[\sMmLlHhVvCcSsQqTtAaZz0-9eE.,+-]*", v) is not None
                points += len(re.findall(r"\d+\.?\d*|\.\d+", v)) // 6  # (a curve's three points: about one to an anchor)
            elif k == "points":
                ok = re.fullmatch(r"[\s0-9eE.,+-]*", v) is not None
            elif k == "transform":
                ok = re.fullmatch(r"[\sa-zA-Z0-9.,()+-]*", v) is not None
            elif k == "clip-path":
                ok = re.fullmatch(r"url\(#[\w-]+\)", v) is not None
            elif k == "id":
                ok = not re.search(r"[<>&\"']", v)
            else:
                ok = (tag, k) in {("svg", "viewBox"), ("svg", "version"), ("svg", "preserveAspectRatio")}
            if not ok:
                bad.append(f"{k.split('}')[-1][:24]} 속성")
        if tag in SHAPES and id(el) not in cuts:
            shapes += 1
            if tag == "rect" and _whole(el) and el.get("fill", "none") != "none":
                bad.append("캔버스를 다 덮는 배경 사각형")
    used = {m for el in root.iter() for m in re.findall(r"#([\w-]+)", el.get("clip-path") or "")}
    if used - clips:
        bad.append("클리핑(clipPath)")
    if bad:
        raise ValueError("쓸 수 없는 것이 들어 있습니다: " + ", ".join(dict.fromkeys(bad)) + ". 빼고 다시 올려 주세요")
    if not shapes:
        raise ValueError("SVG에 그려진 모양이 없습니다")
    if points > regions.HEAVY_POINTS:
        raise ValueError(f"꼭짓점이 너무 많습니다(약 {points}개, 최대 {regions.HEAVY_POINTS}개). 점을 줄여 주세요")
    return text


def clean_name(name):
    name = " ".join(name.split()) if isinstance(name, str) else ""
    if not name or len(name) > MAX_NAME:
        raise ValueError(f"이름은 1~{MAX_NAME}자여야 합니다")
    return name


def _dir(key):
    """A draft's folder; ValueError when there is none (its key names a folder: only one of ours)."""
    path = folder() / key if isinstance(key, str) and KEY.fullmatch(key) else None
    if path is None or not (path / "draft.json").is_file():
        raise ValueError("그 시안이 없습니다")
    return path


def _item(key):
    """The folder of a catalog's outfit's memos (made with its first), None when the key is not one; ValueError when it
    has no parts v2."""
    if not (isinstance(key, str) and ITEM.fullmatch(key)):
        return None
    if f"{key[:-3]}/{key}" not in json.loads(V2_LIST.read_text()):
        raise ValueError("파츠 v2로 바꾸지 않은 옷입니다")
    return folder() / "catalog" / key


def item_memos():
    """GET /api/outfit-drafts/items: {"top/top001": how many memos}, the catalog's outfits with one."""
    return {f"{p.parent.name[:-3]}/{p.parent.name}": n for p in sorted((folder() / "catalog").glob("*/notes.json"))
            if (n := len(json.loads(p.read_text())))}


def _info(path):
    return json.loads((path / "draft.json").read_text())


def base_of(key):
    return _info(_dir(key)).get("base")


def _open(path):
    """The draft may still be changed: ValueError when it is 확정."""
    if _info(path).get("confirmed"):
        raise ValueError("확정한 시안입니다. 바꾸려면 먼저 「확정 풀기」를 눌러 주세요")


def _versions(path):
    return sorted(int(p.name[1:]) for p in path.glob("v*") if re.fullmatch(r"v\d+", p.name) and (p / "drawing.svg").is_file())


def _drawn(at):
    """The version's drawings, the first layer's first."""
    return [at / "drawing.svg", *sorted(at.glob("drawing.*.svg"))]


def layer_files(path, v):
    """{layer key: its drawing} of a draft's version, in its base's order; one with no base is its slot's one layer."""
    info, at = _info(path), path / f"v{v}"
    keys = info.get("layers") or (SETUP if info["slot"] == "setup" else [info["slot"]])
    return {k: at / (f"drawing.{k}.svg" if n else "drawing.svg") for n, k in enumerate(keys)}


def base_layers(slot, item):
    """{layer key: SVG text} of a catalog's item a draft may be begun from; ValueError saying why it may not."""
    from catalog_model import Catalog
    if slot == "setup":
        raise ValueError("셋업은 베이스를 고를 수 없습니다. 「말로 만들기」로 만들어 주세요")
    if slot not in SLOTS or slot in FEET:
        raise ValueError("이 부위는 베이스를 고를 수 없습니다. SVG를 올려 주세요")
    layers = Catalog().item_layers(slot, item) if isinstance(item, str) and BASE.fullmatch(item) else []
    if not layers:
        raise ValueError("베이스로 고른 아이템이 카탈로그에 없습니다")
    if slot in OUTFITS and f"{slot}/{item}" not in json.loads(V2_LIST.read_text()):
        raise ValueError("파츠 v2로 바꾸지 않은 옷은 베이스로 쓸 수 없습니다")
    again = BOTTOMS_V2 / f"{item}.svg"
    try:
        return {l.layer_key: clean_svg((again if slot == "bottom" and again.exists() else l.svg).read_text(encoding="utf-8")) for l in layers}
    except ValueError as e:
        raise ValueError(f"{item}은(는) 베이스로 쓸 수 없습니다. {e}") from None


def stand_in(catalog, slot, base, files):
    """The catalog with that item drawn by these files ({layer key: path}) and nothing else of it changed (대역). The
    catalog given is as it was. A layer the base has not is given to it: another version of the catalog may name its layers
    otherwise (beard001: beard in 0.52.5, beard_rear in 0.54.9), and the drawing was left out."""
    here, spec = copy.copy(catalog), catalog.slots[slot]
    drawn = lambda k, was: {"layerKey": k, **was.get(k, {}), "assets": {"svg": str(files[k].resolve())}}  # noqa: E731
    here.slots = {**catalog.slots, slot: {**spec, "items": [
        i if i["id"] != base else {**i, "layers": [drawn(k, {l["layerKey"]: l for l in i["layers"]}) for k in files]} for i in spec["items"]]}}
    return here


def worn(catalog, selection):
    """An avatar's selection with a draft's version in it ({"hair": "hair901@2"}): (the catalog and the selection with its
    base standing in, {slot: a name for that drawing}). ValueError when there is no such version."""
    signs = {}
    for slot, item in selection.items():
        got = WORN_DRAFT.fullmatch(item) if isinstance(item, str) else None
        if not got:
            continue
        path, v = _dir(got[1]), int(got[2])
        info = _info(path)
        if info["slot"] != slot or slot not in WORN_ON or v not in _versions(path):
            raise ValueError("그 시안이 없습니다")
        if not catalog.item(slot, info.get("base")):
            raise ValueError(f"이 시안의 베이스 {info.get('base')}이(가) 지금 카탈로그에 없습니다")
        files = layer_files(path, v)
        catalog, selection = stand_in(catalog, slot, info["base"], files), {**selection, slot: info["base"]}
        signs[slot] = f"{got[1]}-{hashlib.sha256(b'|'.join(f.read_bytes() for f in files.values())).hexdigest()[:12]}"
    return catalog, selection, signs


def _low(svg):
    """How far down a drawing goes."""
    import splitting
    from svg_flatten import flatten
    return max(splitting._to_pathops(p["d"], None, (0, 0)).bounds[3] for p in flatten(svg)[0])


def like_skirt(svg):
    """The catalog's skirt whose hem is nearest the drawing's: the base of a skirt uploaded with none (its outline alone does
    not tell a skirt from shorts: it was cut in two legs)."""
    from catalog_model import Catalog
    cat = Catalog()
    skirts = [i for t in json.loads(ITEM_TYPES.read_text())["bottom"] if t.get("skirt") for i in t["items"] if cat.item("bottom", i)]
    low = _low(svg)
    return min(skirts, key=lambda i: abs(_low(cat.item_layers("bottom", i)[0].svg.read_text(encoding="utf-8")) - low))


def _fits(slot, svg):
    """A drawing that cannot be worn refused as it comes: ValueError saying what to do."""
    if slot in WORN_ON:
        return
    if slot in FEET:
        sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
        import foot_drafts
        foot_drafts.feet(slot, svg)
        return
    import splitting
    from svg_flatten import flatten
    boxes, both = [], False
    try:
        for p in flatten(svg)[0]:
            fill, line = (p[k] != "none" and float(p[f"{k}-opacity"]) * float(p["opacity"]) > 0 for k in ("fill", "stroke"))
            line = line and float(p["stroke-width"]) > 0
            both = both or (fill and line)
            if fill or line:
                boxes.append(splitting._to_pathops(p["d"], None, (0, 0)).bounds)
    except Exception:  # noqa: BLE001 - path data clean_svg let through (it looks at its characters alone)
        raise ValueError("SVG의 모양을 읽을 수 없습니다. Figma에서 다시 내보내 주세요") from None
    if both:  # (not cut at the arms, and its line lost: splitting.split_part, parts_v2.drawn_paths)
        raise ValueError("면에 외곽선(stroke)이 함께 있는 모양은 팔 · 다리로 나눌 수 없습니다. "
                         "Figma에서 그 외곽선을 Outline stroke로 바꾸거나 지우고 다시 올려 주세요")
    if not boxes:
        raise ValueError("SVG에 보이는 모양이 없습니다")
    left, top, right = min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes)
    if (top >= WAIST) != (slot == "bottom"):
        other = "하의" if slot == "top" else "상의"
        raise ValueError(f"{SLOTS[slot]} 자리에 그려져 있지 않습니다. {other}라면 {other} 목록에서 올리고, "
                         f"{SLOTS[slot]}라면 「기본 대기」 자세의 몸에 맞춰 다시 올려 주세요")
    if abs((left + right) / 2 - MIDDLE) > OFF or not HIGHEST <= top <= LOWEST:
        raise ValueError("옷의 자리가 몸과 어긋나 있습니다. 200 × 280 프레임에서 「기본 대기」 자세의 몸에 맞춰 놓고 다시 올려 주세요")


def add(body):
    """POST /api/outfit-drafts -> (key, version), to be made by make:
    {"slot", "name", "svg"}: a new one ("skirt": true: a bottom that is a skirt, its base the catalog's nearest one)
    {"slot", "name", "base"}: a new one, a copy of that item of the catalog
    {"key", "svg", "layer"?}: its next version, that layer's drawing (the first's when none is said) in place of the one before."""
    body = body if isinstance(body, dict) else {}
    with _lock:
        if body.get("key") is not None:
            path = _dir(body["key"])
            _open(path)
            svg, had = clean_svg(body.get("svg")), _versions(path)
            drawn = {k: f.read_text(encoding="utf-8") for k, f in layer_files(path, had[-1]).items()}
            layer = body.get("layer", next(iter(drawn)))
            if layer not in drawn:
                raise ValueError("그 레이어가 없습니다")
            _fits(_of(_info(path)["slot"], layer), svg)
            drawn[layer] = svg
        else:
            slot, base = body.get("slot"), body.get("base")
            if slot not in SLOTS:
                raise ValueError("이 부위의 아이템은 만들 수 없습니다")
            name = clean_name(body.get("name"))
            if base is not None:
                drawn = base_layers(slot, base)
            elif slot in WORN_ON:
                raise ValueError("베이스로 쓸 아이템을 먼저 골라 주세요")
            elif slot == "setup":
                raise ValueError("셋업은 「말로 만들기」로 만듭니다")
            else:
                drawn = {slot: clean_svg(body.get("svg"))}
            for svg in drawn.values():
                _fits(slot, svg)
            if slot == "bottom" and base is None and body.get("skirt") is True:
                base = like_skirt(drawn[slot])
            path = _new(slot, name, base, drawn)
        v = _put(path, drawn)
    return path.name, v


def _of(slot, layer):
    """The slot a layer of a draft is worn and checked as: a whole outfit's each its own."""
    return layer if slot == "setup" else slot


def _free(slot):
    """The next number no draft has, here or in the trash: "hair901"."""
    taken = {p.name[:len(slot) + 3] for at in (folder(), folder() / ".trash") if at.is_dir() for p in at.iterdir()}
    free = next((n for n in range(FIRST, LAST + 1) if f"{slot}{n}" not in taken), None)
    if free is None:
        raise ValueError("시안이 너무 많습니다. 쓰지 않는 시안을 지워 주세요")
    return f"{slot}{free}"


def _new(slot, name, base, layers, skirt=None):
    """A new draft's folder, with no version yet."""
    path = folder() / _free(slot)
    path.mkdir(parents=True)
    info = {"slot": slot, "name": name, **({"base": base, "layers": list(layers)} if base else {}), **({"skirt": skirt} if skirt else {})}
    (path / "draft.json").write_text(json.dumps(info, ensure_ascii=False))
    return path


def _files(path):
    return {str(f.relative_to(path)): f.read_bytes() for f in path.rglob("*") if f.is_file()}


def take_given():
    """Each draft of GIVEN put among this Mac's once, as the studio starts (.given.json: those already put in), so one changed or
    thrown away here stays so. Where its number is another draft's here it gets the next free one. -> how many were put in.
    A folder of drafts given by its own variable (the tests') gets none."""
    if os.environ.get("AVATAR_OUTFIT_DRAFTS_DIR"):
        return 0
    with _lock:
        had, n = _kept(folder(), ".given.json", []), 0
        for src in sorted(GIVEN.glob("*9??")):
            key = src.name
            if not KEY.fullmatch(key) or key in had:
                continue
            to = folder() / key
            if not (to.exists() and _files(to) == _files(src)):  # (the Mac it was made on has it)
                if to.exists() or any((folder() / ".trash").glob(f"{key}-*")):
                    to = folder() / _free(key[:-3])
                tmp = folder() / f".{key}.new"
                shutil.rmtree(tmp, ignore_errors=True)  # (left by one cut off)
                shutil.copytree(src, tmp)
                for f in tmp.glob("v*/*.json") if to.name != key else ():  # (its pieces are named by its number)
                    f.write_text(f.read_text(encoding="utf-8").replace(key, to.name), encoding="utf-8")
                os.replace(tmp, to)
                n += 1
            had.append(key)
            _write(folder(), ".given.json", had)
        return n


def _put(path, drawn, recipe=None):
    """The draft's next version, to be made by make -> its number."""
    v = max(_versions(path), default=0) + 1
    (path / f"v{v}").mkdir()
    if recipe:
        _write(path / f"v{v}", "recipe.json", recipe)
    for k, f in reversed(layer_files(path, v).items()):  # (the first last: with it the version is there)
        f.write_text(drawn[k], encoding="utf-8", newline="")
    _going.add((path.name, v))
    return v


def add_drawn(hairs, key=None, name=None, base=None, slot="hair", skirt=None):
    """What Claude drew (words_make.make's "hairs") as the next versions of a draft, or as a new one's first -> (key,
    [version, ...]), to be made by make. skirt: the catalog's skirt a whole outfit's bottom is cut as. Beside each, recipe.json: what it was drawn from, and what was asked for."""
    for h in hairs:
        for k, svg in h["layers"].items():
            _fits(_of(slot if key is None else key[:-3], k), clean_svg(svg))
    with _lock:
        if key is None:
            path = _new(slot, clean_name(name), base, hairs[0]["layers"], skirt)
        else:
            path = _dir(key)
            _open(path)
        return path.name, [_put(path, h["layers"], h["recipe"]) for h in hairs]


def recipe(key, v):
    """(what a version was drawn from, or None: uploaded, a copy, or brought in by a work zip; its {layer key: SVG})."""
    path = _dir(key)
    _open(path)
    if v not in _versions(path):
        raise ValueError("그 버전이 없습니다")
    return _kept(path / f"v{v}", "recipe.json", None), {k: f.read_text(encoding="utf-8") for k, f in layer_files(path, v).items()}


def svg_zip(key, v):
    """GET /api/outfit-drafts/svgs?key=<key>&v=<version>: (name, zip) of a version's drawings, a file a layer: what the admin is given."""
    one = read(key, v)
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as z:
        for l in one["layers"]:
            z.writestr(f"{key}.{l['key']}.svg", l["svg"])
    return f"{key}_v{one['v']}_svg.zip", data.getvalue()


def again(body):
    """POST /api/outfit-drafts/again {"key", "v"}: a version whose making failed or was cut off -> (key, version)."""
    body = body if isinstance(body, dict) else {}
    path, v = _dir(body.get("key")), body.get("v")
    with _lock:
        _open(path)
        if v not in _versions(path):
            raise ValueError("그 버전이 없습니다")
        if (path.name, v) in _going:
            raise ValueError("이미 점검하고 있습니다")
        at = path / f"v{v}"
        if (at / "error.txt").is_file():  # (made anew; else its pieces stay, so those changed still fit them)
            (at / "items.json").unlink(missing_ok=True)
            (at / "error.txt").unlink()
        for name in ("found.json", "checked.json", "effect.json"):
            (at / name).unlink(missing_ok=True)
        _going.add((path.name, v))
    return path.name, v


def clothes_rules():
    """What the clothes are drawn and checked by, hashed: a version checked by others is checked again before it is 확정."""
    lab = ROOT / "tools" / "pose_rig_lab"
    return hashlib.sha256(b"".join((lab / f).read_bytes() for f in ("engine_wasm.js", "outline_check.py", "outline_poses.js"))).hexdigest()


def make(key, v, progress, popen=subprocess.Popen):
    """A version made parts v2 and checked, by tools/pose_rig_lab/draft.py in a process of its own. What went wrong is
    kept beside it (error.txt), and raised."""
    at = _dir(key) / f"v{v}"
    slot, base = key[:-3], _info(at.parent).get("base")
    try:
        if base:
            from catalog_model import Catalog
            if not Catalog().item(slot, base):
                raise RuntimeError(f"베이스 {base}이(가) 지금 카탈로그에 없어 만들지 못했습니다. 베이스가 있는 카탈로그로 바꾼 뒤 다시 점검해 주세요")
        progress(0, 2, "움직이는 조각으로 바꾸는 중")
        proc = popen([sys.executable, str(ROOT / "tools" / "pose_rig_lab" / "draft.py"),
                      f"{slot}/{key}", str(at / "drawing.svg"), str(at)],
                     cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace")
        for line in proc.stdout:
            if line.strip() == "converted":
                progress(1, 2, "입혀 보고 점검하는 중" if slot in WORN_ON else "모든 포즈에서 점검하는 중")
        err = proc.stderr.read()
        if proc.wait():
            print(f"[시안] {key} v{v}: exit {proc.returncode}\n{err[-4000:]}", file=sys.stderr, flush=True)  # (for the developer)
            raise RuntimeError(f"이 그림을 {SLOTS[slot]}{'으로' if SLOTS[slot][-1] in '템염' else '로'} 입히지 못했습니다. 「기본 대기」 자세의 몸에 맞춰 그렸는지 확인하고 다시 올려 주세요")
        if slot not in WORN_ON:
            _write(at, "checked.json", {"rules": clothes_rules()})
        progress(2, 2, "점검 완료")
    except Exception as e:
        if at.is_dir():
            (at / "error.txt").write_text(str(e))
        raise
    finally:
        with _lock:
            _going.discard((key, v))


def places(found):
    """The findings shown, one a pose and what is worn with it: [{"pose", "with", "at": [[x, y], ...], "says": [...],
    "also": the other poses it shows in}]. A step in the side is there in most poses, drawn so or not: once."""
    out, step = {}, None
    for f in found:
        size, least = BIG.get(f["kind"], (None, 0))
        if size and (f.get(size) or 0) < least:
            continue
        other = f.get("with") or f.get("bottom")
        if f["kind"] == "옆선 턱":
            step = step or (f["pose"], other or "")
            if step[0] != f["pose"]:
                also = out[step].setdefault("also", [])
                if f["pose"] not in also:
                    also.append(f["pose"])
                continue
        spot = out.setdefault((f["pose"], other or ""), {"pose": f["pose"], "with": other or "", "at": [], "says": []})
        spot["at"].append(f["at"])
        spot["judge"] = spot.get("judge", True) and f["kind"] in JUDGED
        why = next((w for kind, pose, (x, y), near, most, w in KNOWN if (kind, pose) == (f["kind"], f["pose"]) and f["area"] <= most
                    and math.dist((x, y), f["at"]) <= near), "")
        spot["known"] = why if spot.get("known", why) else ""  # (no longer, with another fault there)
        says = SAYS.get(f["kind"], f["kind"]) + (f" ({f['when']})" if f.get("when") else "")
        if says not in spot["says"]:
            spot["says"].append(says)
    return [{k: x for k, x in spot.items() if k not in ("known", "judge") or x} for spot in out.values()]


def _kept(at, name, none):
    return json.loads((at / name).read_text()) if (at / name).is_file() else none


def _write(at, name, data):
    (at / f"{name}.new").write_text(json.dumps(data, ensure_ascii=False))
    os.replace(at / f"{name}.new", at / name)


def _notes(at, spots):
    """The version's notes; one said fine is so only for what the checks said there then (a piece changed since may have
    brought something else)."""
    says = {(p["pose"], p["with"]): set(p["says"]) for p in spots}
    known = {(p["pose"], p["with"]): {"ok": True, "says": p["says"], "known": p["known"]} for p in spots if p.get("known")}
    notes = [{**n, "ok": n["ok"] and says.get((n["pose"], n["with"]), set()) <= set(n["says"]), **known.pop((n["pose"], n["with"]), {})}
             for n in _kept(at, "notes.json", [])]
    return notes + [{"pose": pose, "with": other, **why} for (pose, other), why in known.items()]


def _piece_of(key, item):
    """Whether an item of the page (top/top901, top/setup901, bottom/setup901#half) is that draft's, its pieces to be mended."""
    slot = key[:-3]
    return slot in (*OUTFITS, "setup") and re.fullmatch(rf"{'(top|bottom)' if slot == 'setup' else slot}/{key}(#half|#orig)?", item) is not None


def set_parts(key, v, item, pieces):
    """POST /api/outfit-drafts/parts {"key", "v", "item", "pieces"}: the pieces of a version the designer changed ({index:
    override}, checked by studio_server.clean_part_override; {}: as converted), to be checked again -> all of them."""
    path = _dir(key)
    if not isinstance(item, str) or not _piece_of(key, item):
        raise ValueError("이 시안의 조각이 아닙니다")
    with _lock:
        _open(path)
        if v not in _versions(path):
            raise ValueError("그 버전이 없습니다")
        if (key, v) in _going:
            raise ValueError("점검이 끝난 뒤에 저장할 수 있습니다")
        parts = {**_kept(path / f"v{v}", "parts.json", {}), item: pieces}
        parts = {k: p for k, p in parts.items() if p}
        _write(path / f"v{v}", "parts.json", parts)
    return parts


def author():
    """Who writes a memo: the id of the account signed in to the app (app/main.js), "" with no sign-in."""
    who = os.environ.get("AVATAR_USER", "")
    return who if AUTHOR.fullmatch(who) else ""


def note(body, by=None):
    """POST /api/outfit-drafts/note {"key", "v", "pose", "with", "ok"?: bool, "memo"?: text ("" takes it away), "worn"?}: what
    the designer says of one picture (a pose and what its finding was worn with, "" for none): that it is fine as it is, a
    memo for the developer (worn: the bottom or top on in the picture then) -> {"notes": the version's}. by: a zip's memo's
    own author; else who is signed in."""
    body = body if isinstance(body, dict) else {}
    of_item = _item(body.get("key"))
    path, v, pose, other, worn = of_item or _dir(body.get("key")), body.get("v"), body.get("pose"), body.get("with"), body.get("worn", "")
    if not of_item and v not in _versions(path):
        raise ValueError("그 버전이 없습니다")
    if not (isinstance(pose, str) and re.fullmatch(r"[^\x00-\x1f<>]{1,60}", pose)):
        raise ValueError("그 포즈가 없습니다")
    if not all(isinstance(x, str) and WORN.fullmatch(x) for x in (other, worn)):
        raise ValueError("같이 입은 옷을 알 수 없습니다")
    ok, memo = body.get("ok"), body.get("memo")
    if ok not in (None, True, False) or (of_item and ok is not None) or not (memo is None or isinstance(memo, str)):
        raise ValueError("저장할 내용이 없습니다")
    if memo and len(memo.strip()) > MAX_MEMO:
        raise ValueError(f"메모는 {MAX_MEMO}자까지 쓸 수 있습니다")
    at = of_item or path / f"v{v}"
    with _lock:
        at.mkdir(parents=True, exist_ok=True)
        if ok is not None:
            _open(path)
        notes = _kept(at, "notes.json", [])
        one = next((n for n in notes if (n["pose"], n["with"]) == (pose, other)), None)
        if one is None:
            one = {"pose": pose, "with": other, "ok": False, "says": [], "memo": "", "worn": ""}
            notes.append(one)
        if ok is not None:
            one.update(ok=ok, says=[s for p in _spots(at) if (p["pose"], p["with"]) == (pose, other) for s in p["says"]])
        if memo is not None:
            one.update(memo=memo.strip(), worn=worn, done=False, author=author() if by is None else by)  # (done: no longer used, kept in the form of a work zip)
        notes = [n for n in notes if n["ok"] or n["memo"]]
        if len(notes) > 200:
            raise ValueError("메모가 너무 많습니다")
        _write(at, "notes.json", notes)
    return {"notes": _notes(at, _spots(at))}


def _memos(path):
    """[(version, note)] of the draft's memos, the newest version first."""
    return [(v, n) for v in reversed(_versions(path)) for n in _kept(path / f"v{v}", "notes.json", []) if n["memo"]]


def memo_file(key):
    """GET /api/outfit-drafts/memos?key=<key>: (name, zip) for a developer: 메모.md (each memo with its picture, what the
    checks said there and where) and the drawings of the versions it is about; a catalog's outfit's: 메모.md alone."""
    of_item = _item(key)
    if of_item:
        import catalog_store
        notes = _kept(of_item, "notes.json", [])
        if not notes:
            raise ValueError("내보낼 메모가 없습니다")
        out = [f"# 카탈로그 옷 메모: {key} (카탈로그 {catalog_store.active_name()})", "",
               "디자이너가 파츠 v2 옷을 포즈에 입혀 보고 남긴 메모다.",
               f"같은 그림을 보려면 스튜디오의 아이템 → {WHOLE.get(key[:-3], '의상')}에서 {key}을(를) 고르고 「포즈별로 보기」를 누른다.",
               "고친 조각은 `tools/pose_rig_lab/part_overrides.json`에 있다. 설명은 `docs/parts-v2.md`의 「조각 고치기」에 있다."]
        for n in notes:
            out += ["", f"## {n['pose']}", "", f"- 같이 입은 것: {n['with'] or n['worn'] or ('한 벌' if key[:-3] in WHOLE else '샘플')}",
                    "- 메모:", "", *(f"  > {line}" for line in n["memo"].splitlines())]
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("메모.md", "\n".join(out) + "\n")
        return f"memo_{key}.zip", data.getvalue()
    path = _dir(key)
    info, memos = _info(path), _memos(path)
    if not memos:
        raise ValueError("내보낼 메모가 없습니다")
    out = [f"# 시안 메모: {info['name']} ({SLOTS[info['slot']]})", "",
           "디자이너가 올린 SVG를 포즈에 입혀 보고 남긴 메모다. 좌표는 200 × 280 캔버스 기준이다.",
           f"같은 그림을 보려면 스튜디오의 아이템 → {SLOTS[info['slot']]}에서 " + (f"{info['base']}을(를) 고르고 「이걸로 새로 만들기」를 누른 뒤 " if info.get("base") else "") +
           "아래 SVG를 올린다. 설명은 `docs/parts-v2.md`의 「시안」에 있다."]
    for v, n in memos:
        spot = next((p for p in _spots(path / f"v{v}") if (p["pose"], p["with"]) == (n["pose"], n["with"])), None)
        out += ["", f"## v{v} · {n['pose']}", "", f"- 그림: `v{v}.svg`", f"- 같이 입은 것: {n['with'] or n['worn'] or '샘플'}"]
        if _kept(path / f"v{v}", "parts.json", {}):
            out.append(f"- 디자이너가 고친 조각: `v{v}_parts.json` (`part_overrides.json`과 같은 모양)")
        if spot:
            out.append(f"- 점검: {', '.join(spot['says'])} (위치 {', '.join(f'({x:g}, {y:g})' for x, y in spot['at'])})")
        out += ["- 메모:", "", *(f"  > {line}" for line in n["memo"].splitlines())]
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("메모.md", "\n".join(out) + "\n")
        for v in {v for v, _ in memos}:
            for f in _drawn(path / f"v{v}"):
                z.write(f, f.name.replace("drawing", f"v{v}"))
            if _kept(path / f"v{v}", "parts.json", {}):
                z.write(path / f"v{v}" / "parts.json", f"v{v}_parts.json")
    return f"memo_{path.name}.zip", data.getvalue()


def found(key, v):
    """What the checks of a version found, as they said it."""
    return _kept(_dir(key) / f"v{v}", "found.json", [])


def begin(key, v, like):
    """A version just drawn about to be made here and now; what was said fine in the one it was drawn from stays so (while the
    checks say no more there: _notes)."""
    at = _dir(key)
    with _lock:
        _going.add((key, v))
        fine = [{**n, "memo": "", "worn": ""} for n in _kept(at / f"v{like}", "notes.json", []) if n["ok"]]
        if fine:
            _write(at / f"v{v}", "notes.json", fine)


def drop(key, v):
    """The newest version taken away again: one drawn to mend another that did not."""
    path = _dir(key)
    with _lock:
        _open(path)
        if v != _versions(path)[-1] or v == 1 or (key, v) in _going:
            raise ValueError("그 버전은 지울 수 없습니다")
        shutil.rmtree(path / f"v{v}")


def _spots(at):
    return places(_kept(at, "found.json", []))


def _state(key, at, v):
    """making (this server is at it), failed (why), ready, or stopped (not checked: the server was turned off meanwhile, or the
    check of its kind looks for more since)."""
    if (key, v) in _going:
        return "making", ""
    if (at / "error.txt").is_file():
        return "failed", (at / "error.txt").read_text()
    if key[:-3] in WORN_ON:
        import worn_check
        if _kept(at, "checked.json", {}).get("worn") != worn_check.VERSION:
            return "stopped", ""
    return ("ready", "") if (at / "found.json").is_file() else ("stopped", "")


def read(key, v=None):
    """GET /api/outfit-drafts/<key>?v=<version>: one version (the newest when none is said), with its pieces;
    a catalog's outfit ("catalog": its pieces are the page's own): its memos."""
    of_item = _item(key)
    if of_item:
        notes = _kept(of_item, "notes.json", [])
        return {"key": key, "id": f"{key[:-3]}/{key}", "slot": key[:-3], "name": key, "v": 1, "versions": [1], "state": "ready",
                "catalog": True, "items": [], "parts": {}, "places": [], "notes": notes, "memos": len(notes)}
    path = _dir(key)
    versions = _versions(path)
    v = versions[-1] if v is None else v
    if v not in versions:
        raise ValueError("그 버전이 없습니다")
    info, at = _info(path), path / f"v{v}"
    state, why = _state(key, at, v)
    spots = _spots(at) if state == "ready" else []
    layers, notes = {k: f.read_text(encoding="utf-8") for k, f in layer_files(path, v).items()}, _notes(at, spots)
    fine = {(n["pose"], n["with"]) for n in notes if n["ok"]}
    confirmed, adopted = info.get("confirmed"), info.get("adopted")
    said = _kept(at, "recipe.json", {})
    return {"key": key, "id": f"{info['slot']}/{key}", "slot": info["slot"], "name": info["name"], "v": v,
            "versions": versions, "state": state, "error": why, "svg": next(iter(layers.values())),
            "base": info.get("base"), "layers": [{"key": k, "svg": svg} for k, svg in layers.items()], "effect": _kept(at, "effect.json", None),
            "items": _kept(at, "items.json", []), "places": spots, "parts": _kept(at, "parts.json", {}),
            "old": state == "ready" and info["slot"] not in WORN_ON and _kept(at, "checked.json", {}).get("rules") != clothes_rules(),
            "count": sum((p["pose"], p["with"]) not in fine for p in spots), "confirmed": confirmed, "adopted": adopted,
            "mend": sum((p["pose"], p["with"]) not in fine and not p.get("judge") for p in spots),
            "match": in_catalog(info["slot"], layers, info.get("base")) if confirmed == v and not adopted else [],
            "notes": notes, "memos": len(_memos(path)),
            "said": {k: said[k] for k in ("request", "about", "fixes", "cannot", "from") if k in said},  # (drawn by words: what was asked, what Claude says of it)
            "looks": [{"v": n, "about": _kept(path / f"v{n}", "recipe.json", {}).get("about", ""), "svg": (path / f"v{n}" / "drawing.svg").read_text(encoding="utf-8"),
                       "back": next((f.read_text(encoding="utf-8") for f in (path / f"v{n}").glob("drawing.back_*.svg")), ""),
                       "under": [f.read_text(encoding="utf-8") for f in reversed(list(layer_files(path, n).values())[1:])] if info["slot"] == "setup" else []} for n in versions] if info["slot"] in BY_WORDS else [],
            "created": time.strftime("%Y-%m-%d %H:%M", time.localtime((at / "drawing.svg").stat().st_mtime))}


def saved():
    """GET /api/outfit-drafts: each draft's version 확정, else its newest, without its pieces; the newest draft first."""
    out = []
    for path in folder().glob("*9??"):
        try:
            one = read(path.name, _info(path).get("confirmed"))
            out.append({k: x for k, x in one.items() if k not in ("items", "places", "notes", "parts", "looks", "said")})
        except (ValueError, OSError, KeyError, IndexError):
            continue  # (not one of ours, or half written)
    return sorted(out, key=lambda d: d["created"], reverse=True)


def _same(svg):
    """A drawing's text to be compared: a mark at its start, line ends and space round it aside."""
    return svg.lstrip("\ufeff").replace("\r\n", "\n").strip()


def in_catalog(slot, drawn, base=None):
    """The items of the catalog in use drawn by the very same SVGs, {layer key: text} (the admin keeps a file as it was
    given); not the base, which a copy of it is the same as."""
    import catalog_store
    from catalog_model import Catalog
    if catalog_store.active() is None:
        return []
    cat, out = Catalog(), []
    for item in cat.slots.get(slot, {}).get("items", []):
        layers = {l.layer_key: l.svg for l in cat.item_layers(slot, item["id"])}
        if item["id"] != base and layers.keys() == drawn.keys() and all(
                f.is_file() and _same(f.read_text(encoding="utf-8")) == _same(drawn[k]) for k, f in layers.items()):
            out.append(item["id"])
    return out


def _set_info(path, **what):
    _write(path, "draft.json", {k: x for k, x in {**_info(path), **what}.items() if x is not None})


def confirm(body):
    """POST /api/outfit-drafts/confirm {"key", "v", "on"}: the version 확정 (checked, nothing left to look at), or taken back
    -> read's {"confirmed"}."""
    body = body if isinstance(body, dict) else {}
    path, v, on = _dir(body.get("key")), body.get("v"), body.get("on")
    if not isinstance(on, bool):
        raise ValueError("on: true나 false")
    with _lock:
        if _info(path).get("adopted"):
            raise ValueError("이미 카탈로그 옷에 반영한 시안입니다")
        if on:
            _open(path)
            one = read(path.name, v)
            if one["state"] != "ready" or any(k == path.name for k, _ in _going):
                raise ValueError("점검이 끝난 뒤에 확정할 수 있습니다")
            if one["old"]:
                raise ValueError("점검한 뒤 옷을 그리거나 점검하는 규칙이 바뀌었습니다. 「다시 점검」을 누른 뒤 확정해 주세요")
            if one["count"]:
                raise ValueError(f"볼 곳 {one['count']}개를 고치거나 괜찮다고 표시한 뒤에 확정할 수 있습니다")
        _set_info(path, confirmed=one["v"] if on else None)
    return {"confirmed": one["v"] if on else None}


def adoptable(key):
    """What 반영 puts in for a draft 확정 whose drawing the catalog now has: (the item, "top/top038"; its pieces and the
    designer's changes to them, under its name). ValueError when it is not so."""
    path = _dir(key)
    if key[:-3] == "setup":
        raise ValueError("셋업은 여기서 반영하지 못합니다. 개발자에게 SVG를 전해 주세요")
    if key[:-3] in WORN_ON:
        raise ValueError("헤어와 액세서리는 카탈로그에 들어온 뒤 아이템 화면의 「모션 추가」로 움직임을 정합니다")
    v = _info(path).get("confirmed")
    if not v:
        raise ValueError("확정한 시안만 반영할 수 있습니다")
    one = read(key, v)
    if one["adopted"]:
        raise ValueError("이미 반영했습니다")
    if not one["match"]:
        raise ValueError("지금 카탈로그에 이 시안과 같은 SVG가 없습니다")
    item = f"{one['slot']}/{one['match'][0]}"

    def named(k):
        return k.replace(one["id"], item, 1)
    return item, [{**i, "id": named(i["id"])} for i in one["items"]], {named(k): p for k, p in one["parts"].items()}


def adopted(key, item):
    with _lock:
        _set_info(_dir(key), adopted=item)


def _to_trash(path):
    to = folder() / ".trash" / f"{path.name}-{time.strftime('%Y%m%dT%H%M%S')}"
    to.parent.mkdir(exist_ok=True)
    os.replace(path, to)


def trash(body):
    """POST /api/outfit-drafts/trash {"key"}: moved to outfit_drafts/.trash (nothing is deleted) -> saved()."""
    path = _dir(body.get("key") if isinstance(body, dict) else None)
    with _lock:
        if any(k == path.name for k, _ in _going):
            raise ValueError("점검이 끝난 뒤에 지울 수 있습니다")
        if not _info(path).get("adopted"):
            _open(path)
        _to_trash(path)
    return saved()


def page(key, v):
    """The 리깅 테스트 page with the draft in it (GET rig_test/index.html?draft=<key>&v=<version>)."""
    sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
    import draft
    return draft.page_with({k: x for k, x in read(key, v).items() if k not in ("svg", "layers", "looks", "said")})


# ---------------------------------------------------------------- 작업 내보내기 · 불러오기: the drafts in the work file, as
# drafts/<key>/draft.json and v<n>/{drawing.svg, drawing.<layer key>.svg, parts.json, notes.json}. What the making gives (items.json, effect.json, found.json) stays
# out: it is made again where the file is taken in, so none of the page's markup comes from a file
WORK_FILE = re.compile(rf"drafts/((?:{'|'.join(SLOTS)})9\d\d)/(draft\.json|v[1-9]\d{{0,2}}/(?:drawing(?:\.{LAYER.pattern})?\.svg|parts\.json|notes\.json))")
ADOPTED = re.compile(r"(?:top|bottom|shoes|socks)/[a-z]+\d{3}")


def for_zip():
    """{name in the work file: bytes} of every draft (the trash's stay out)."""
    out = {}
    for path in sorted(folder().glob("*9??")):
        if KEY.fullmatch(path.name) and (path / "draft.json").is_file():
            files = [path / "draft.json", *(f for v in _versions(path) for f in (*_drawn(path / f"v{v}"), path / f"v{v}" / "parts.json", path / f"v{v}" / "notes.json"))]
            out.update({f"drafts/{path.name}/{f.relative_to(path)}": f.read_bytes() for f in files if f.is_file() and not f.is_symlink()})
    return out


def _clean_note(n):
    ok = isinstance(n, dict) and isinstance(n.get("pose"), str) and re.fullmatch(r"[^\x00-\x1f<>]{1,60}", n["pose"]) \
        and all(isinstance(n.get(k, ""), str) and WORN.fullmatch(n.get(k, "")) for k in ("with", "worn")) and isinstance(n.get("ok"), bool) \
        and isinstance(n.get("memo"), str) and len(n["memo"]) <= MAX_MEMO and isinstance(n.get("says"), list) and all(isinstance(x, str) and len(x) <= 200 for x in n["says"]) \
        and isinstance(n.get("done", False), bool) and isinstance(n.get("author", ""), str) and AUTHOR.fullmatch(n.get("author", ""))
    if not ok:
        raise ValueError("메모를 읽을 수 없습니다")
    return {k: n[k] for k in ("pose", "with", "ok", "says", "memo", "worn", "done", "author") if k in n}


def clean_files(key, files, clean_pieces):
    """A draft of a work file ({"draft.json": value, "v1/drawing.svg": text, ...}) looked over as an upload is; ValueError
    (Korean) otherwise. clean_pieces: studio_server.clean_part_pieces."""
    info, slot = files.get("draft.json"), key[:-3]
    versions = sorted(int(n[1:].split("/")[0]) for n in files if n.endswith("/drawing.svg"))
    if not isinstance(info, dict) or info.get("slot") != slot or not versions:
        raise ValueError("시안을 읽을 수 없습니다")
    draft = {"slot": slot, "name": clean_name(info.get("name"))}
    if info.get("confirmed") in versions:
        draft["confirmed"] = int(info["confirmed"])
    if isinstance(info.get("adopted"), str) and ADOPTED.fullmatch(info["adopted"]):
        draft["adopted"] = info["adopted"]
    base, layers = info.get("base"), info.get("layers")
    if base is not None:
        if slot in FEET or not (isinstance(base, str) and BASE.fullmatch(base) and isinstance(layers, list) and 0 < len(layers) <= 4
                                and all(isinstance(k, str) and LAYER.fullmatch(k) for k in layers) and len(set(layers)) == len(layers)):
            raise ValueError("베이스를 읽을 수 없습니다")
        draft.update(base=base, layers=layers)
    elif slot in WORN_ON:
        raise ValueError("베이스가 없습니다")
    if slot == "setup" and isinstance(info.get("skirt"), str) and re.fullmatch(r"bottom\d{3}", info["skirt"]):
        draft["skirt"] = info["skirt"]
    layers = draft.get("layers") or (SETUP if slot == "setup" else [slot])
    names = ["drawing.svg", *(f"drawing.{k}.svg" for k in layers[1:])]
    out = {"draft.json": draft}
    for v in versions:
        for name, layer in zip(names, layers, strict=True):
            if f"v{v}/{name}" not in files:
                raise ValueError(f"버전 {v}의 그림이 모자랍니다")
            svg = clean_svg(files[f"v{v}/{name}"])
            _fits(_of(slot, layer), svg)
            out[f"v{v}/{name}"] = svg
        parts, notes = files.get(f"v{v}/parts.json"), files.get(f"v{v}/notes.json")
        if parts is not None:
            if not isinstance(parts, dict) or not all(_piece_of(key, k) for k in parts):
                raise ValueError("고친 조각을 읽을 수 없습니다")
            out[f"v{v}/parts.json"] = {k: clean_pieces(p) for k, p in parts.items()}
        if notes is not None:
            if not isinstance(notes, list) or len(notes) > 200:
                raise ValueError("메모를 읽을 수 없습니다")
            out[f"v{v}/notes.json"] = [_clean_note(n) for n in notes]
    return out


def against(key, files):
    """clean_files' draft against this studio's: "new", "same", "differs", or "busy" (being made here now)."""
    if any(k == key for k, _ in _going):
        return "busy"
    path = folder() / key
    if not path.exists():
        return "new"
    prefix = f"drafts/{key}/"
    mine = {n[len(prefix):]: d.decode("utf-8") for n, d in for_zip().items() if n.startswith(prefix)}
    return "same" if {n: d if n.endswith(".svg") else json.loads(d) for n, d in mine.items()} == files else "differs"


def take_in(key, files):
    """clean_files' draft written, mine of that key to the trash -> (key, the version to be made: 확정, else the newest)."""
    path, tmp = folder() / key, folder() / f".{key}.new"
    shown = files["draft.json"].get("confirmed") or max(int(n[1:].split("/")[0]) for n in files if n.endswith("/drawing.svg"))
    with _lock:
        if any(k == key for k, _ in _going):
            raise ValueError("점검이 끝난 뒤에 불러올 수 있습니다")
        shutil.rmtree(tmp, ignore_errors=True)  # (left by one cut off)
        for name, data in files.items():
            (tmp / name).parent.mkdir(parents=True, exist_ok=True)
            (tmp / name).write_text(data if name.endswith(".svg") else json.dumps(data, ensure_ascii=False), encoding="utf-8", newline="")
        if path.exists():
            _to_trash(path)
        os.replace(tmp, path)
        _going.add((key, shown))
    return key, shown
