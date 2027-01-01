"""The references of the engine's worn bodies (engine/core/tests/worn.rs) -> engine/fixtures/out/worn: for each case the
outfit's body as 「데이터 내보내기」 writes it (<case>.json) and frames of its motions as the 리깅 테스트 page draws the same
avatar whole (<case>__<motion>__<frame>.png). v2/: the kit and every item, for the engine to bend (tools/pose_rig_lab/v2_kit.js),
and pages.jsonl: outfits as the page's markup, for core/src/v2 to be compared with. And outfits/: the web example's, over every gesture of a chat. Run by engine/scripts/fixtures.sh, after engine_bundle.py (its combos)."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "tools" / "pose_rig_lab")]
import body_pack  # noqa: E402
import catalog_rig  # noqa: E402
import engine_bundle  # noqa: E402
import motion_v2  # noqa: E402
import parts_v2_avatar  # noqa: E402
from catalog_scene import Catalog  # noqa: E402
from motions import ALL  # noqa: E402

# case: (the avatar: a combination of engine_bundle's, its clothes of parts v2, {motion: the studio's of its face, "idle": none})
CASES = {
    "plain": ("wind", {"top": "top/top001", "bottom": "bottom/bottom001", "shoes": "", "socks": ""}, {"st_wave": "wave", "auto_think": "think"}),
    "dress": ("gloves", "setup045", {"auto_celebrate": "celebrate"}),       # (gloves in its hands, glasses, confetti)
    "animal": ("sleeveless", "setup036", {"squat": "listen", "auto_thanks": "thanks"}),  # (a hat; a face not as long as its motion)
}
# (what it carries besides, by case: a swaying tail on the back and a water gun in the left hand; a barbell in both; a see-through wand, for the engine's own test)
CARRIED = {"back": {"bditem": "backitem019", "bddeco": "item024"}, "barbell": {"bddeco": "item013"}, "wand": {"bddeco": "item005"}, "placed": {"bditem": "backitem019"}}
# (no motion whose face runs slower than it for the tail: the page sways it with the face, the engine by the app's clock)
CASES |= {c: ("wind", {"top": "top/top002", "bottom": "bottom/bottom001", "shoes": "shoes/shoes001", "socks": ""}, {"st_wave": "wave", "auto_smile": "smile"} | more)
          for c, more in (("back", {}), ("barbell", {"lunge": "listen"}))}
# a designer's motion (pipeline/motion_v2.py) with a movement of its own for a skirt and for a robe
MADE = [{"name": "m2_00000001", "label": "걷기", "frames": 60, "face": "smile", "over": "", "tracks": {
    "legR": [[0, 0], [12, 30], [30, 0], [60, 0]], "kneeR": [[0, 0], [12, -4], [30, 0], [60, 0]], "armR": [[0, 0], [12, 30], [30, 0], [60, 0]]}, "fits": {
        "skirt": {"over": "R", "tracks": {"shiftX": [[0, 0], [12, 6], [30, 0], [60, 0]], "hop": [[0, 0], [12, 4], [30, 0], [60, 0]], "elbowR": [[0, 0], [12, -110], [30, -110], [60, 0]]}},
        "long": {"over": "", "tracks": {"lean": [[0, 0], [12, 5], [30, -5], [60, 0]], "elbowL": [[0, 0], [12, 90], [30, 90], [60, 0]]}}}},
        # (and one whose feet turn to the side: both to the right, then the right one alone to the left)
        {"name": "m2_00000002", "label": "옆 걷기", "frames": 60, "face": "", "over": "", "tracks": {
            "legL": [[0, 0], [16, 24], [30, 0], [44, 20], [60, 0]], "legR": [[0, 0], [16, 30], [30, 0], [44, 12], [60, 0]], "kneeL": [[0, 0], [16, -30], [30, 0], [60, 0]],
            "liftR": [[0, 0], [30, 0], [44, 0.8], [60, 0]], "footL": [[0, 0], [16, 1], [30, 0], [60, 0]], "footR": [[0, 0], [16, 1], [30, 0], [44, -1], [60, 0]]}}]
# (faces and effects of a motion's own: every feeling over which it looks aside, blinks and winks, the hair in the wind, a line drawn along
# itself on the body, a drop on the head behind it, confetti bursting and snow falling; and one that only looks about over the smile)
_LINE = {"d": "M60 150C70 130 80 170 90 150Q100 130 110 150L120 140", "color": "#4488CC", "width": 3}
_BITS = {"count": 24, "x": 100, "y": 60, "left": -5, "right": 205, "top": -20, "bottom": 150, "start": 4, "over": 8, "gone": 56, "rise": 14, "fall": 2, "drift": 0.3, "flutter": 5, "spin": 9, "small": 0.8, "large": 1.2, "front": 0.4}
MADE += [{"name": "m2_00000003", "label": "바람", "frames": 60, "face": "", "over": "", "tracks": {
            "lean": [[0, 0], [15, 6], [45, -6], [60, 0]], "head": [[0, 0], [20, 8], [60, 0]], "armR": [[0, 0], [15, 25], [45, 25], [60, 0]],
            "wind": [[0, 0], [12, 1], [30, 1], [44, -0.8], [60, 0]], "feel_sulky": [[0, 0], [10, 1], [22, 1], [28, 0], [60, 0]], "gaze_x": [[0, 0], [12, 1], [40, -1], [60, 0]],
            "gaze_y": [[0, 0], [20, -0.6], [60, 0]], "blink": [[0, 0], [30, 0], [34, 1], [38, 0], [60, 0]], "wink": [[0, 0], [40, 0], [46, 1], [52, 1], [60, 0]]},
          "effects": [
            {"name": "line", "kind": "draw", "layer": "front", "on": "body", "shapes": [_LINE], "pivot": [90, 150], "scatter": [], "tracks": {
                "from": [[0, 0], [20, 0], [45, 0.7], [60, 1]], "to": [[0, 0], [20, 0.8], [40, 1], [60, 1]], "rotate": [[0, 0], [60, 20]]}},
            {"name": "drop", "kind": "draw", "layer": "back", "on": "head", "shapes": [{"d": "M150 40Q165 60 150 65Q135 60 150 40Z", "color": "#55AAFF", "width": 0}, {"d": "M146 55L150 60", "color": "#FFFFFF", "width": 2}],
             "pivot": [150, 55], "scatter": [], "tracks": {"scale": [[0, 0.4], [20, 1.4], [60, 1]], "y": [[0, 0], [60, 12]], "show": [[0, 1], [30, 0.5], [60, 1]]}},
            {"name": "bits", "kind": "scatter", "layer": "back", "on": "stage", "shapes": [{"d": "M-3 -2L3 -2L3 2L-3 2Z", "color": "#FF4D6D", "width": 0}], "pivot": [], "tracks": {}, "scatter": _BITS},
            {"name": "snow", "kind": "scatter", "layer": "back", "on": "body", "shapes": [{"d": "M-2 0L2 0M0 -2L0 2", "color": "#7788FF", "width": 1}], "pivot": [], "tracks": {}, "scatter": _BITS | {"count": 20, "rise": 0, "spin": 0, "fall": 3}}]},
         {"name": "m2_00000004", "label": "둘러보기", "frames": 90, "face": "smile", "over": "", "tracks": {
            "lean": [[0, 0], [45, 4], [90, 0]], "gaze_x": [[0, 0], [20, 1], [60, -1], [90, 0]], "gaze_y": [[0, 0], [40, 0.8], [90, 0]]}}]
# (what the engine draws as pictures alone, page.html fxLayers: tears springing from a head that nods, otherwise in a skirt; fire
# growing on the body, its embers, a gust drawn along itself, squashed, and snow over them, all of one motion so)
_TEARS = {"kind": "stream", "layer": "front", "on": "head", "shapes": [{"d": "M0 -7C3 -3 5 1 5 3C5 7 -5 7 -5 3C-5 1 -3 -3 0 -7Z", "color": "#6EC6F0", "width": 0}, {"d": "M-2 1C-2 -1 -1 -2 0 -3C0 -1 0 1 -2 1Z", "color": "#E6F6FF", "width": 0}]}
_SPRING = {"x": 109, "y": 102, "width": 4, "dir": 30, "spread": 10, "fast": 5.5, "pull": 0.35, "drag": 0.01, "rate": 28, "puffs": 0, "life": 30, "born": 0.9, "grown": 0.5, "wobble": 1, "aim": 1, "start": 2, "stop": 52}
_FLAME, _EMBERS = motion_v2.FAKE_FIRE
MADE += [{"name": "m2_00000005", "label": "눈물", "frames": 60, "face": "", "over": "", "tracks": {"head": [[0, 0], [20, 12], [40, -12], [60, 0]], "lean": [[0, 0], [30, 5], [60, 0]], "gaze_x": [[0, 0], [30, 0.6], [60, 0]]},
          "fits": {"skirt": {"over": "", "tracks": {"head": [[0, 0], [20, -10], [40, 6], [60, 0]]}}},
          "effects": [{**_TEARS, "name": "b", "stream": _SPRING}, {**_TEARS, "name": "a", "stream": _SPRING | {"x": 67, "dir": -30, "start": 0}}]},
         {"name": "m2_00000006", "label": "불길", "frames": 60, "face": "", "over": "", "tracks": {"lean": [[0, 0], [30, 6], [60, 0]], "gaze_x": [[0, 0], [30, 0.6], [60, 0]]},
          "effects": [_FLAME | {"on": "body"}, _EMBERS,
                      {"name": "gust", "kind": "draw", "layer": "front", "on": "stage", "shapes": [_LINE], "pivot": [90, 150], "tracks": {"from": [[0, 0], [20, 0], [45, 0.7], [60, 1]], "to": [[0, 0], [20, 0.8], [40, 1], [60, 1]], "rotate": [[0, 0], [60, 20]]}},
                      {"name": "puddle", "kind": "draw", "layer": "back", "on": "stage", "shapes": [{"d": "M60 230Q100 215 140 230Q100 250 60 230Z", "color": "#55AAFF", "width": 0}], "pivot": [100, 232], "tracks": {"scaleX": [[0, 0.2], [30, 1.6], [60, 1.2]], "show": [[0, 1], [30, 0.6], [60, 1]]}},
                      {"name": "snow", "kind": "scatter", "layer": "back", "on": "stage", "shapes": [{"d": "M-2 0L2 0M0 -2L0 2", "color": "#7788FF", "width": 1}], "scatter": _BITS | {"count": 20, "rise": 0, "spin": 0, "fall": 3}}]}]
# (between the figure's own layers: over what is on the back and behind the body, over the face and under glasses)
_BAND = {"kind": "draw", "on": "stage", "pivot": [100, 100], "tracks": {}}
MADE += [{"name": "m2_00000007", "label": "사이", "frames": 60, "face": "", "over": "", "tracks": {"lean": [[0, 0], [30, 5], [60, 0]], "gaze_x": [[0, 0], [30, 0.6], [60, 0]]},
          "effects": [{**_BAND, "name": "behind", "layer": "body", "shapes": [{"d": "M20 150L180 150L180 190L20 190Z", "color": "#FFB300", "width": 0}]},
                      {**_BAND, "name": "over", "layer": "face", "shapes": [{"d": "M30 96L170 96L170 106L30 106Z", "color": "#FF4D6D", "width": 0}]}]}]
# (gradients: a curtain that bends, leans and lies aslant, a glow that grows on the body, puffs of mist, one slanting)
_MIST = {"d": "M0 -9C6 -9 11 -4 11 0C11 5 6 9 0 9C-6 9 -11 5 -11 0C-11 -4 -6 -9 0 -9Z", "color": "#C9D6E8", "width": 0}
MADE += [{"name": "m2_00000008", "label": "오로라", "frames": 60, "face": "", "over": "", "tracks": {"lean": [[0, 0], [30, 5], [60, 0]], "gaze_x": [[0, 0], [30, 0.6], [60, 0]]},
          "effects": [*motion_v2.FAKE_AURORA, {"name": "mist", "kind": "stream", "layer": "front", "on": "stage", "stream": _EMBERS["stream"][0] | {"y": 230, "width": 160, "born": 1.5, "grown": 2.5, "aim": 1},
                      "shapes": [_MIST | {"shade": {"kind": "radial", "dir": 0, "stops": [[0, "#FFFFFF", 0.8], [1, "#C9D6E8", 0]]}}, _MIST | {"d": "M-4 -3L4 -3L4 3L-4 3Z", "shade": {"kind": "linear", "dir": 60, "stops": [[0, "#FF4D6D", 1], [1, "#3355FF", 0.4]]}}]}]}]
# (light, on what the avatar has of its own: flames on a hand that go along with it and stars it leaves behind, both adding up; flames on
# the eyes and a breath from the mouth, wherever the face has them; a glow that turns with the other hand)
_soft = lambda a, b, seen: {"shade": {"kind": "radial", "dir": 0, "stops": [[0, a, seen], [0.35, b, seen / 2], [1, b, 0]]}}  # noqa: E731
_STAR = {"d": "M0 -5L1.2 -1.2L5 0L1.2 1.2L0 5L-1.2 1.2L-5 0L-1.2 -1.2Z", "color": "#66CCFF", "width": 0}
_OUT = _SPRING | {"spread": 14, "fast": 1.6, "pull": -0.03, "width": 6, "rate": 20, "life": 14, "born": 1, "grown": 0.4, "aim": 0, "dir": 0, "start": 0, "stop": 58}
_LIT = {"kind": "stream", "layer": "front", "lit": True, "shapes": [_MIST | {"color": "#FF4A08"} | _soft("#FF8A2A", "#FF4A08", 0.9)]}
MADE += [{"name": "m2_00000009", "label": "빛", "frames": 60, "face": "", "over": "", "tracks": {
            "armR": [[0, 0], [15, 60], [45, 20], [60, 0]], "elbowR": [[0, 0], [15, -40], [30, -90], [60, 0]], "armL": [[0, 0], [30, 40], [60, 0]], "lean": [[0, 0], [30, 6], [60, 0]],
            "head": [[0, 0], [20, 10], [40, -8], [60, 0]], "gaze_x": [[0, 0], [30, 0.6], [60, 0]]},
          "effects": [{**_LIT, "name": "flame", "on": "handR", "stream": _OUT | {"x": 129, "y": 197}},
                      {**_LIT, "name": "trail", "on": "handR", "shapes": [_STAR], "stream": _OUT | {"x": 129, "y": 197, "pull": 0.12, "life": 24, "stay": 1}},
                      {**_LIT, "name": "eye", "on": "eyeL", "stream": _OUT | {"x": 78, "y": 100, "width": 3}}, {**_LIT, "name": "eye_2", "on": "eyeR", "stream": _OUT | {"x": 101, "y": 100, "width": 3}},
                      {"name": "breath", "kind": "stream", "layer": "front", "on": "mouth", "shapes": [_MIST | _soft("#FFFFFF", "#DFE9FF", 0.8)], "stream": _OUT | {"x": 98, "y": 119, "dir": -80, "fast": 2.5, "grown": 2, "rate": 10, "stay": 1}},
                      {"name": "glow", "kind": "draw", "layer": "back", "on": "handL", "lit": True, "shapes": [_BAND_GLOW := {"d": "M41 197C41 180 101 180 101 197C101 214 41 214 41 197Z", "color": "#3366FF", "width": 0} | _soft("#66CCFF", "#3366FF", 0.9), _BAND_GLOW],
                       "pivot": [71, 197], "tracks": {"scale": [[0, 0.5], [30, 1.3], [60, 1]]}}]}]
# (what the studio and the engine once drew apart, with a face of the studio's own: steam a shaking head leaves behind; a ring drawn on, corners where it bends)
MADE += [{"name": "m2_0000000a", "label": "김", "frames": 60, "face": "angry", "over": "", "tracks": {"head": [[0, 0], *[[f, 6 if f % 8 else -6] for f in range(4, 56, 4)], [60, 0]], "shiftX": [[0, 0], [10, 4], [20, -4], [30, 4], [60, 0]]},
          "effects": [{"name": "steam", "kind": "stream", "layer": "front", "on": "head", "shapes": [_MIST | _soft("#FFFFFF", "#8899AA", 0.9)], "stream": _OUT | {"x": 46, "y": 106, "dir": -70, "fast": 3, "grown": 1, "stay": 1}},
                      {"name": "ring", "kind": "draw", "layer": "back", "on": "stage", "lit": True, "shapes": [{"d": "M30 236C30 227 61 221 100 221C139 221 170 227 170 236C170 245 139 251 100 251C61 251 30 245 30 236Z", "color": "#3366FF", "width": 3}],
                       "pivot": [100, 236], "tracks": {"to": [[0, 0], [30, 1], [60, 1]]}}]}]
# (motions with such: the engine bends their bodies itself, 데이터 내보내기 leaves them to it)
CASES |= {"steered": ("wind", {"top": "top/top002", "bottom": "bottom/bottom001", "shoes": "shoes/shoes001", "socks": ""}, ["walk_left", "walk_right", "m2_00000003", "m2_00000004", "m2_00000005", "m2_00000006", "m2_00000008", "m2_00000009"]),
          "steered_skirt": ("wind", {"top": "top/top001", "bottom": "bottom/bottom014", "shoes": "shoes/shoes001", "socks": ""}, ["walk_left", "m2_00000005", "m2_00000009", "m2_0000000a"]),
          "eyes": ("sleeveless", {"top": "top/top002", "bottom": "bottom/bottom001", "shoes": "shoes/shoes001", "socks": ""}, ["m2_00000009"]),  # (another face; the two whose eyes are none but dots, or tall)
          "eyes_3": ("wind", {"top": "top/top002", "bottom": "bottom/bottom001", "shoes": "shoes/shoes001", "socks": ""}, ["m2_00000009"]),
          "eyes_4": ("wind", {"top": "top/top002", "bottom": "bottom/bottom001", "shoes": "shoes/shoes001", "socks": ""}, ["m2_00000009"]),
          "placed": ("gloves", {"top": "top/top002", "bottom": "bottom/bottom001", "shoes": "shoes/shoes001", "socks": ""}, ["m2_00000007"]),
          "steered_long": ("gloves", "setup016", ["walk_right", "m2_00000003"])}
CARRIED |= {f"eyes_{n}": {"faceexpression": f"faceexpression00{n}-01"} for n in (3, 4)}
FRAMES = (0, 3, 11, 23, 34, 47)  # (3: an arm on its way up, what it holds half gone)
OUTFITS = {"shirt": ("긴팔 티셔츠와 바지", '{"top": "top/top001", "bottom": "bottom/bottom001", "shoes": "", "socks": ""}'),
           "sport": ("운동복 (setup045)", "setup045"), "animal": ("동물 옷 (setup036)", "setup036")}


def drawn(out, folder, cases, made, frames, *more):
    """The pictures of these cases (as CASES) by the page -> folder, with the kit that has the motions `made` and picks.json, what the
    engine is asked to draw the same of. frames: a motion's, by its name. `out`: where the combos are. -> the catalog"""
    catalog, rigs = Catalog(), {}
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "made.json").write_text(json.dumps(made))
    subprocess.run(["node", str(ROOT / "tools" / "pose_rig_lab" / "v2_kit.js"), str(folder / "v2"), str(folder / "made.json")], check=True)
    kit = json.loads((folder / "v2" / "kit.json").read_text())["motions"]
    box, told = catalog_rig.reference_head_box(catalog), {}
    studio = {m.name: m for m in (make() for make in ALL)}


    def face(selection, name, studio_name):
        """What the page lays on the head in a motion: of the studio's motion, or as it steers its own."""
        if not kit.get(name, {}).get("look"):
            return parts_v2_avatar.avatar(catalog, selection, studio[studio_name or (kit[name]["face"] or ["idle"])[0]], box, rigs)
        made = motion_v2.clean_face({"face": (kit[name]["face"] or [""])[0], "frames": kit[name]["frames"], "tracks": kit[name]["look"]})
        motion = parts_v2_avatar.made_face(made, studio)
        return parts_v2_avatar.avatar(catalog, selection, motion, box, rigs, parts_v2_avatar.made_wind(made, motion.frames))

    for case, (combo, outfit, motions) in cases.items():
        faces = motions if isinstance(motions, dict) else dict.fromkeys(motions)
        selection = json.loads((out / "combos" / f"{combo}.json").read_text())["selection"] | CARRIED.get(case, {})
        told[case] = {"outfit": outfit, "selection": selection, "motions": list(motions), "frames": {m: frames(m) for m in motions},
                      "baked": isinstance(motions, dict),
                      "avatars": {m: face(selection, m, of) for m, of in {"idle": "idle", **faces}.items()}}
    (folder / "told.json").write_text(json.dumps(told))
    subprocess.run(["node", str(Path(__file__).with_suffix(".js")), str(folder), *more], check=True)
    (folder / "picks.json").write_text(json.dumps([{"case": c, "combo": combo, "carried": CARRIED.get(c, {}), "motion": m, "frame": f, "baked": told[c]["baked"],
                                                    "items": [outfit] if isinstance(outfit, str) else [v for v in outfit.values() if v]}
                                                   for c, (combo, outfit, motions) in cases.items() for m in motions for f in frames(m)]))
    return catalog


def main(out):
    folder = out / "worn"
    catalog = drawn(out, folder, CASES, [motion_v2.record_of(m, m["name"]) for m in MADE], lambda motion: FRAMES)
    for case in (c for c, (_, _, motions) in CASES.items() if isinstance(motions, dict)):
        body = json.loads((folder / f"{case}.told.json").read_text())
        (folder / f"{case}.json").write_text(json.dumps(body_pack.packed(body), separators=(",", ":")))
    engine_bundle.write_bundle(catalog, {f"{slot}/{item}" for c in CARRIED.values() for slot, item in c.items()}, folder / "carried", hair=False)
    (folder / "outfits").mkdir(exist_ok=True)
    made = [subprocess.Popen([sys.executable, body_pack.__file__, str(folder / "outfits" / f"{name}.json"), outfit])
            for name, (_, outfit) in OUTFITS.items()]
    if any([p.wait() for p in made]):
        raise SystemExit("worn_reference: an outfit was not made")
    (folder / "outfits" / "index.json").write_text(json.dumps([{"file": f"{n}.json", "label": l} for n, (l, _) in OUTFITS.items()], ensure_ascii=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
