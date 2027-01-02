"""What a 시안 (outfit_drafts.py) moves otherwise than the item it was begun from, its base: both put through the same code and
compared, nothing guessed and no AI asked. Written beside the version by tools/pose_rig_lab/draft.py as effect.json:

  {"same": nothing of it moves otherwise, "says": [what does, a sentence each], "notes": [what to know besides]}

A 시안 is worked out under its base's number, so what hangs on the number (catalog/fixes.json, item_types.json) is always the
same in both. Those are measured with the exceptions off (`measured`), or told as a note (a skirt: a drawing alone does not
say whether it is one).
"""
import io
import json
import re
from collections import Counter
from unittest import mock

import numpy as np

import accessories
import auto_rig
import catalog_rig
import hair_motion
import item_plan
import parts_v2_avatar
from catalog_scene import CANVAS, FRAME, SCALE
from svg_flatten import flatten, to_svg

PLACES = {"head": "머리", "torso": "몸", "foreL": "화면 왼쪽 팔", "foreR": "화면 오른쪽 팔"}
BONES = {**PLACES, "pelvis": "허리", "upperL": "화면 왼쪽 위팔", "upperR": "화면 오른쪽 위팔", "thighL": "화면 왼쪽 허벅지", "thighR": "화면 오른쪽 허벅지",
         "calfL": "화면 왼쪽 종아리", "calfR": "화면 오른쪽 종아리"}
SEEN = 1.0  # px of the drawing (200 across) a length is told from


def _mask(layers):
    import resvg_py
    from PIL import Image
    out = np.zeros(CANVAS[::-1], bool)
    for layer in layers:
        png = resvg_py.svg_to_bytes(svg_string=to_svg(flatten(layer.svg.read_text(encoding="utf-8"), SCALE, frame=FRAME)[0], *CANVAS))
        out |= np.asarray(Image.open(io.BytesIO(bytes(png))).convert("RGBA"))[..., 3] > 127
    return out


def outline(was, now):
    """(px of the drawing, [x, y]) the two's outlines are apart at most, and where."""
    import cv2
    a, b = _mask(was), _mask(now)
    if not a.any() or not b.any():
        return (0.0, None) if a.any() == b.any() else (float(FRAME[1]), None)
    far = np.maximum(*(cv2.distanceTransform((~m).astype(np.uint8), cv2.DIST_L2, 5) * n for m, n in ((a, b), (b, a))))
    y, x = np.unravel_index(far.argmax(), far.shape)
    return round(float(far.max()) / SCALE, 1), [round(float(x) / SCALE), round(float(y) / SCALE)]


def _ids(layers):
    return {i for l in layers for i in re.findall(r'\bid="([^"]*)"', l.svg.read_text(encoding="utf-8"))}


def _longer(what, by):
    return f"{what} {abs(by):.0f} {'길어졌습니다' if by > 0 else '짧아졌습니다'}"


def _rigged(catalog, slot, item, head_box, work):
    scene, rig, _, owned = catalog_rig.item_rig(catalog, slot, item, head_box, work)
    parts = [p for p in rig.parts if p["name"] in owned and "~arm" not in p["name"]]
    bones = {p["bone"] for p in parts if p.get("bone")}
    return {"scene": scene, "on": {(parts_v2_avatar.bone_of(rig, p), parts_v2_avatar.HELD.get(rig.opacity_alias.get(p["name"]))) for p in parts},
            "moves": {k for k in accessories.load().get(item, {}) if any(b == f"acc_{k}" or b.startswith(f"acc_{k}_") for b in bones)}}


def _where(on):
    return ", ".join(sorted({"손에 든 것" if held else PLACES[bone] for bone, held in on}))


def _hair(catalog, item):
    """{"front" | "back": how far down it hangs past where it starts to bend} of the parts of a hair that bend."""
    points = hair_motion.catalog_points(catalog, item)
    return {part: max(hair_motion.span(k, points[k])["hang"] for k in keys) / SCALE for part, keys in hair_motion.parts_of(points).items()}


def worn_on(catalog, here, slot, base, head_box, work):
    """[what moves otherwise] of an item on the head, the back or in a hand. here: the catalog with the 시안 standing in for base."""
    says = []
    was, now = (_rigged(c, slot, base, head_box, work / n) for c, n in ((catalog, "base"), (here, "draft")))
    if was["on"] != now["on"]:
        says.append(f"붙는 곳이 달라졌습니다: 베이스는 {_where(was['on'])}, 시안은 {_where(now['on'])}")
    for kind in sorted(was["moves"] - now["moves"]):
        ids = accessories.load()[base][kind].get("ids") or []
        says.append(f"「{item_plan.kind_label(kind)}」 움직임이 없어졌습니다" + (f". 움직이는 도형의 이름({', '.join(ids)})을 그대로 두고 다시 올려 주세요" if ids else ""))
    if slot == "hair":
        a, b = _hair(catalog, base), _hair(here, base)
        for part, name in (("front", "앞머리"), ("back", "뒷머리")):
            if (part in a) != (part in b):
                says.append(f"{name} 끝이 출렁{'입' if part in b else '이지 않습'}니다(베이스는 {'출렁이지 않음' if part in b else '출렁임'})")
            elif part in a and abs(b[part] - a[part]) >= SEEN:
                says.append(_longer(f"{name}가", b[part] - a[part]) + ". 출렁이는 폭도 달라집니다")
    fixes = json.loads(catalog_rig.FIXES.read_text()) if catalog_rig.FIXES.exists() else {}
    if slot == "faceitem":
        a, b = (catalog_rig.eye_cover_ratio(g["scene"], slot, base) >= catalog_rig.EYE_COVER_RATIO for g in (was, now))
        if a != b and base not in fixes.get("coversEyes", {}):
            says.append(f"눈을 {'가려서 표정이 나올 때 흐려집니다' if b else '가리지 않아서 표정이 나올 때 흐려지지 않습니다'}(베이스는 반대)")
        elif a != b:
            says.append("눈을 가리는 정도가 달라졌는데, 흐려지는지는 베이스에 따로 정해 둔 대로입니다. 표정이 나올 때 괜찮은지 봐 주세요")
    if base in auto_rig.held_whole():
        with mock.patch.object(auto_rig, "held_whole", set):
            a, b = (_rigged(c, slot, base, head_box, work / n)["on"] for c, n in ((catalog, "base"), (here, "draft")))
        if a != b:
            says.append("베이스는 두 팔로 안는 물건이라 통째로 움직이는데, 시안은 모양이 달라 그렇게 움직이면 어색할 수 있습니다")
    return says


def outfit(base, items):
    """[what moves otherwise] of a top's or a bottom's pieces (parts_v2.convert) against its base's."""
    says, (was, now) = [], (base[0], items[0])
    piece = lambda i: Counter((p["bone"], p["d"]) for p in i["pieces"])  # noqa: E731
    gone = piece(was) - piece(now)
    a, b = ({p["bone"] for p in i["pieces"]} for i in (was, now))
    if a != b:
        names = lambda bones: ", ".join(BONES.get(x, x) for x in sorted(bones))  # noqa: E731
        says.append("옷이 덮는 곳이 달라졌습니다: " + " · ".join(t for t in (a - b and f"{names(a - b)} 빠짐", b - a and f"{names(b - a)} 더해짐") if t))
    if bool(was.get("noSkin")) != bool(now.get("noSkin")):
        says.append("맨다리가 보이는 방식이 달라졌습니다")
    if was.get("hemSide") and now.get("hemSide") and abs(now["hemSide"][0] - was["hemSide"][0]) >= SEEN:
        says.append(_longer("밑단이", now["hemSide"][0] - was["hemSide"][0]))
    for sd, name in (("L", "화면 왼쪽"), ("R", "화면 오른쪽")):
        x, y = was.get("hem", {}).get(sd), now.get("hem", {}).get(sd)
        if x and y and abs(y - x) >= SEEN:
            says.append(_longer(f"{name} 바지 밑단이", y - x))
    if gone and not says:
        says.append(f"베이스와 모양이 다른 조각이 {sum(gone.values())}개 있습니다")
    return says


def effect(catalog, here, slot, base, head_box, work, pieces=None):
    """effect.json of a 시안. pieces: (the base's converted, the 시안's) for a top or a bottom."""
    was, now = catalog.item_layers(slot, base), here.item_layers(slot, base)
    says = outfit(*pieces) if pieces else worn_on(catalog, here, slot, base, head_box, work)
    lost = (_ids(was) - _ids(now)) & set(catalog.bindings)
    notes = []
    if lost:
        notes.append(f"앱에서 색을 바꿀 수 있던 부분이 없어졌습니다. 도형의 이름({', '.join(sorted(lost))})을 그대로 두고 다시 올려 주세요")
    far, at = outline(was, now)
    if far >= SEEN:
        notes.append(f"바깥 모양이 가장 많이 달라진 거리는 {far:g}입니다" + (f"(가로 {at[0]}, 세로 {at[1]})" if at else ""))
        if slot == "bottom":
            a, b, c = ("치마", "바지", "바지를") if pieces[1][0].get("skirt") else ("바지", "치마", "치마를")
            notes.append(f"{a}로 보고 움직입니다. {b}로 바꿨다면 {c} 베이스로 새로 만들어 주세요")
    text = lambda layers: {l.layer_key: l.svg.read_text(encoding="utf-8") for l in layers}  # noqa: E731
    a, b = text(was), text(now)
    same = [k for k in a if a[k] == b.get(k)]
    if slot == "hair" and "core_hair" in same and "front_hair" not in same:
        notes.append("앞머리만 바뀌었습니다. 모자를 썼을 때 보이는 앞머리(core_hair)도 맞는지 봐 주세요")
    return {"same": not says, "says": says, "notes": notes}
