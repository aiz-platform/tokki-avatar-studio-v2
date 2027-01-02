"""What an avatar wears besides its clothes, for the 리깅 테스트 page (파츠 v2): avatar(...) -> its face, hair, hats, glasses,
beard, what is on its back and in its hands, moving by one studio motion, as stills the page lays on its own bones.

Each item is rigged as the studio rigs it (catalog_rig.item_rig) and drawn with the moves the page makes itself (the
body's, the head's, the arms') taken out; what is left is its own: the face's, the hair's ends, a hat's ears, wings.
docs/parts-v2.md 「편집 조합의 얼굴·헤어·액세서리」."""
import copy
import dataclasses
import re

import numpy as np

import accessories
import app_paths
import catalog_rig
import face_channels
import hair_motion
from export_svg import export_svg
from fragments import EYE_COVER_FADE
from generated import eye_circles
from motion_v2 import FEEL, GAZE, WIND
from motions import HEAD_TURN, HELD_ALL, HELD_L, HELD_LR, HELD_R
from rig_model import LINEAR, BoneMotion, Track, hex_rgb, rgb_hex
from smil_bake import bake

HEAD_SLOTS = ("faceexpression", "hair", "headwear", "headitem", "faceitem", "beard", "facedeco")
TURNING = ("faceexpression", "faceitem", "beard", "facedeco")  # go with the face as it turns; the rest with the whole head
BODY_SLOTS = ("bditem", "bddeco")
SLOTS = HEAD_SLOTS + BODY_SLOTS
BY_PAGE = {"root", "body", "neck", "head", "headitem", "upperarm_L", "forearm_L", "upperarm_R", "forearm_R",
           "thigh_L", "shin_L", "thigh_R", "shin_R"}
HELD = {HELD_L: "L", HELD_R: "R", HELD_LR: "LR", HELD_ALL: "LR"}  # whose arms' moving hides it
WORK = app_paths.data_path("build", "rig_test_avatar")  # its scenes: apart from what a generate reads


def compact(values):
    """values[i] (a text per frame) as its distinct texts and an index per frame."""
    out = []
    for per in values:
        u = list(dict.fromkeys(per))
        at = {s: j for j, s in enumerate(u)}
        out.append({"u": u, "k": [at[s] for s in per]})
    return out


def with_own_moves(motion, item):
    """The motion with the item's secondary moves (accessories) added where it does not move those bones itself."""
    kinds = accessories.load().get(item, {})
    if "tailsway" in kinds:
        motion = accessories.with_tail_sway(motion)
    if not kinds:
        return motion, {}
    mine = lambda bone: any(bone == f"acc_{k}" or bone.startswith(f"acc_{k}_") for k in kinds)  # noqa: E731
    acc = accessories.accessory_motion(-(-motion.frames // accessories.PERIOD) * accessories.PERIOD)
    return (dataclasses.replace(motion, bones={**{b: m for b, m in acc.bones.items() if mine(b)}, **motion.bones}),
            {b: t for b, t in acc.opacity.items() if mine(b)})


def bone_of(rig, part):
    """The page's bone a part goes with: head, foreL, foreR or torso (what is in both hands: item_layers)."""
    chain = {b.name for b in rig.chain(rig.skins[part["name"]].base if part["name"] in rig.skins else part["bone"])}
    return "head" if "head" in chain else "foreL" if chain & {"forearm_L", "upperarm_L"} else \
        "foreR" if chain & {"forearm_R", "upperarm_R"} else "torso"


def recolour(markup, colors):
    """The fills of the paths a palette colours (data-color) set to its colour; a tint's (export_svg.apply_tints: the
    path's first child) moved by as much, as the studio does (catalog_rig.recolor_shapes)."""
    def one(m):
        path, color, tint = m.group(1), m.group(2), m.group(3)
        old, new = re.search(r'\sfill="(#[0-9a-fA-F]{6}|black|white)"', path), colors.get(color)
        if not old or not new:
            return m.group(0)
        by = hex_rgb(new) - hex_rgb({"black": "#000000", "white": "#ffffff"}.get(old.group(1), old.group(1)))
        tint = re.sub(r'(?<=values=")[^"]*', lambda v: ";".join(
            rgb_hex((hex_rgb(c) + by).clip(0, 1)) for c in v.group(0).split(";")), tint, count=1)
        return path.replace(old.group(0), f' fill="{new}"') + tint
    return re.sub(r'(<path[^>]*\sdata-color="([^"]*)"[^>]*>)((?:<animate attributeName="fill"[^>]*>)?)', one, markup)


def dimmed(slot, item, scene, motion):
    """The opacity 0..1 per frame of a face item over the eyes while the face says something (the studio's: fragments), or None."""
    if slot != "faceitem" or not motion.face_span or not catalog_rig.covers_eyes(scene, slot, item):
        return None
    (on, off), low, n = motion.face_span, EYE_COVER_FADE["opacity"] / 100, EYE_COVER_FADE["frames"]
    share = lambda f: min(1, max(0, (f - on + n) / n), max(0, (off + n - f) / n))  # noqa: E731
    return [round(1 - (1 - low) * share(f), 3) for f in range(motion.frames + 1)]


BLOWN = 3.0        # how far a full wind takes the hair's ends, in the reach it has following the head (hair_motion.REACH)
BLOWN_BEAT = 14    # frames a flutter takes


def blown(rig, owned, motion, settings, wind):
    """The motion with the hair's ends (hair_motion.with_hair's bones) taken by the wind: wind[f] -1 (to the screen's left) .. 1."""
    f, w, bones = np.arange(motion.frames + 1), np.asarray(wind, float), dict(motion.bones)
    for part, which, sp in hair_motion.chains_of(rig, owned, settings):
        reach, at = hair_motion.REACH[which] * sp["hang"] * BLOWN, {}
        for share, late in ((0.5, 0), (1.0, 4)):
            push = np.interp(f - late, f, w) * (0.78 + 0.22 * np.sin(2 * np.pi * (f - late) / BLOWN_BEAT)) * reach * share
            at[share] = np.stack([push, -0.2 * abs(push)], axis=1)
            at[share][0] = at[share][-1] = 0
        for bone, more in ((f"{part['name']}_mid", at[0.5]), (f"{part['name']}_tip", at[1.0] - at[0.5])):
            was = bones[bone]
            bones[bone] = dataclasses.replace(was, translate=Track([(int(i), [float(v) for v in was.translate.value(int(i)) + more[i]]) for i in f], [LINEAR] * motion.frames))
    return dataclasses.replace(motion, bones=bones)


def item_layers(catalog, slot, item, shown, motion, head_box, rigs, colors, wind=None, work=None):
    """The item's layers [{slot, bone, band, turn, template, values}], a run of its parts of one bone and band each.
    work: a folder of its own for its scene (a 시안's drawing under its base's name: the base's own is read again later)."""
    key = (slot, item, work) if work else (slot, item)
    if key not in rigs:
        rigs[key] = catalog_rig.item_rig(catalog, slot, item, head_box, work or WORK)
    scene, rig, canvas, owned = rigs[key]
    # (the copies of what an arm holds in front of the body are the page's to make, and an item cut by the arms' and
    # legs' regions is drawn by them)
    owned = {n: v for n, v in owned.items() if "~arm" not in n and (v[0] in shown or v[0] == "effect")}
    if slot == "base":
        owned = {n: v for n, v in owned.items() if v[0] == "face"}
    motion, blink = with_own_moves(motion, item)
    if slot == hair_motion.HAIR_SLOT:
        bare, settings = rig, hair_motion.settings_for(item)
        rig, motion = hair_motion.with_hair(rig, owned, motion, settings)
        if wind and rig is not bare:
            motion = blown(bare, owned, motion, settings, wind)
    # (held in both hands: one piece. The motion sways each hand's half by its own (prop_L, prop_R): a barbell's bar and
    # its plates came apart)
    both = any(HELD.get(rig.opacity_alias.get(n)) == "LR" for n in owned)
    # (what a hand holds: hidden by the page, whose arms move by their own tracks)
    opacity = {**motion.opacity, **{p["name"]: blink[p["bone"]] for p in rig.parts if p.get("bone") in blink}}
    motion = dataclasses.replace(motion, bones={b: m for b, m in motion.bones.items()
                                                       if b not in BY_PAGE and not (both and b.startswith("prop"))},
                                 opacity={k: t for k, t in opacity.items() if k not in HELD})
    runs = {}
    for part in rig.parts:
        if part["name"] in owned:
            runs.setdefault((bone_of(rig, part), owned[part["name"]][1]), []).append(part)
    dim, out = dimmed(slot, item, scene, motion), []
    for (bone, band), parts in reversed(runs.items()):  # (back to front, as the sort by band keeps those of one band)
        one = copy.copy(rig)
        one.parts = parts
        # (hair in the wind flutters too fast to be worked out every other frame: its ends were up to a pixel off between)
        svg = recolour(export_svg(one, motion, canvas, 1 if wind and slot == hair_motion.HAIR_SLOT else 2), colors)
        if slot == "beard":  # (its hairs carry the hair's names: an app gives them the beard's own colour)
            svg = re.sub(r'data-color="(front|core|back)_hair"', 'data-color="beard"', svg)
        template, values = bake(svg[svg.index(">") + 1:svg.rindex("</svg>")], motion.frames)
        if "<path" not in template:
            continue
        if dim:
            template = f'<g opacity="{{{{{len(values)}}}}}">{template}</g>'
            values.append([str(v) for v in dim])
        # (what a hand holds, not a glove: the page hides it while that arm moves)
        held = next((HELD[a] for p in parts if (a := rig.opacity_alias.get(p["name"])) in HELD), None)
        out.append({"slot": slot, "item": item, "bone": "both" if held == "LR" else bone, "band": band,
                    "turn": slot in TURNING, "held": held,
                    "template": template, "values": compact(values)})
    return out


def curve(keys, f):
    """A channel's value at frame f: the page's `curve` (page.html), which moves the body by the same keys."""
    if f <= keys[0][0]:
        return keys[0][1]
    if f >= keys[-1][0]:
        return keys[-1][1]
    i = next(i for i in range(len(keys) - 1) if keys[i + 1][0] >= f)

    def slope(j):
        if j <= 0 or j >= len(keys) - 1:
            return 0.0
        (fa, va), (_, vb), (fc, vc) = keys[j - 1:j + 2]
        return 0.0 if (vb - va) * (vc - vb) <= 0 else (vc - va) / (fc - fa)
    (f0, v0), (f1, v1) = keys[i], keys[i + 1]
    h = f1 - f0
    t = (f - f0) / h
    return ((2 * t ** 3 - 3 * t ** 2 + 1) * v0 + (t ** 3 - 2 * t ** 2 + t) * h * slope(i) + (3 * t ** 2 - 2 * t ** 3) * v1 +
            (t ** 3 - t ** 2) * h * slope(i + 1))


def made_face(made, motions):
    """The Motion of a face a motion made by words steers itself (motion_v2.clean_face's): its channels alone, or, over one of
    the motions' faces, that motion with its look replaced (in that motion's own frames: the page plays it stretched)."""
    tracks, worn = {ch: keys for ch, keys in made["tracks"].items() if ch != WIND}, motions[made["face"]] if made["face"] else None
    n = worn.frames if worn else made["frames"]
    poses = []
    for f in range(n + 1):
        pose = {ch: curve(keys, f * made["frames"] / n) for ch, keys in tracks.items()}
        # (an eye shut by a wink or a smile is not blinked or narrowed as well)
        shut = max(0.0, 1 - 2 * max(pose.get("wink", 0.0), pose.get("eye_smile", 0.0)))
        poses.append({(face_channels.EXPR + ch[len(FEEL):] if ch.startswith(FEEL) else ch): v * shut if ch.startswith(("blink", "squint")) else v
                      for ch, v in pose.items()})
    if worn and not tracks:
        return worn
    if worn:
        look = face_channels.GAZE
        at = [[look[0] * p.get("gaze_x", 0.0), look[1] * p.get("gaze_y", 0.0)] for p in poses]
        was = worn.bones.get("pupils") or BoneMotion()
        return dataclasses.replace(worn, bones={**worn.bones, "pupils": dataclasses.replace(was, translate=Track.sampled(lambda f: at[f], n, 1))})
    motion = face_channels.pose_motion(poses, "made")
    motion.bones = {b: m for b, m in motion.bones.items() if b not in HEAD_TURN}  # (a feeling's turn or bow of the head: the head is the page's)
    moved = [f for ch, keys in tracks.items() if ch not in GAZE for (a, v), (b, w) in zip(keys, keys[1:]) if v or w for f in (a, b)]
    motion.face_span = (min(moved), max(moved)) if moved else None  # (glasses over the eyes clear while the face says something: not for a look)
    return motion


def made_wind(made, frames):
    """How the hair is blown in each frame of the face made_face gives, or None."""
    keys = made["tracks"].get(WIND)
    return keys and [curve(keys, f * made["frames"] / frames) for f in range(frames + 1)]


def spots(catalog, selection, head_box, rigs):
    """Where the face has its eyes (the left of the picture first) and its mouth, on the studio's canvas: what an effect on them is
    put on (page.html goesWith; the engine's: worn.rs spots). None: no face of the catalog's."""
    item = selection.get("faceexpression")
    rig = rigs.get(("faceexpression", item), (None, None))[1]
    part = rig and next((p for name in ("eye", "eye_pupil") for p in rig.parts if p["name"] == name), None)
    eyes = eye_circles(part) if part else []
    if len(eyes) < 2:
        return None
    off = [float(part["x"]), float(part["y"])]
    return [[round(float(v) + o, 2) for v, o in zip(at, off)] for at in (eyes[0][0], eyes[-1][0])] + [[float(v) for v in rig.bones["mouth"].pivot]]


def avatar(catalog, selection, motion, head_box, rigs, wind=None, drafts=None):
    """{"frames", "skin": the body's colour, "spots", "layers": back to front}. rigs: kept between calls, as live_compose's.
    drafts: {slot: a name for the drawing} of the items a 시안 stands in for (outfit_drafts.worn)."""
    shown = {}
    for layer in catalog.layers(selection):
        shown.setdefault((layer.slot, layer.item), set()).add(layer.layer_key)
    colors = catalog.colors(selection)
    layers = []
    for slot, item in catalog.selected_items(selection):
        if (slot == "base" or slot in SLOTS) and (slot, item) in shown:
            layers += item_layers(catalog, slot, item, shown[slot, item], motion, head_box, rigs, colors, wind,
                                  WORK / "drafts" / drafts[slot] if slot in (drafts or {}) else None)
    layers.sort(key=lambda l: l["band"])
    return {"frames": motion.frames, "skin": colors.get("body"), "spots": spots(catalog, selection, head_box, rigs), "layers": layers}
