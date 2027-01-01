"""Build the pose rig lab (the studio's 테스트 > 리깅 테스트 tab): solve the skeleton of the designer's base pose and
its poses (poses/), put the studio's motions on it (studio_motions.py: the face 인상 1 and the body per motion) and the
studio outfits converted to parts v2 (parts_v2.py, docs/parts-v2.md: 상의 선택), and write the page to catalog/rig_test/index.html (the studio serves it at /rig-test/; the Mac app has catalog/ in it).

    .venv/bin/python tools/pose_rig_lab/build.py                         # the page, from made/ (--page-only: the same)
    .venv/bin/python tools/pose_rig_lab/build.py --convert top/top038    # these outfits converted anew first
    .venv/bin/python tools/pose_rig_lab/build.py --convert               # every outfit
    .venv/bin/python tools/pose_rig_lab/build.py --motions               # the studio's motions anew (a few minutes)

made/ (in git) is what the outfits and the motions came out as: the pipeline's v1 code makes them, so only an asked-for
conversion changes them, and git diff names the ones changed (one a line). The studio's motions are read from the test catalog (tests/fixtures/catalog) without the designers' own motions, so
the page does not change with the catalog loaded on this Mac. The outfits are read from the catalog in use (or
AVATAR_CATALOG_DIR), which has to have them all: top035-037 are new in 0.54. The page embeds the base's parts, the skeleton (bones,
pivots), each pose's angles/offsets/draw order, and each pose file's own SVG for comparison."""
import argparse
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from solve import solve  # noqa: E402

HERE = Path(__file__).parent
ROOT = HERE.parent.parent
POSES = HERE / "poses"
BASE = "베이직"
OUT = ROOT / "catalog" / "rig_test" / "index.html"
FACE = HERE / "made" / "studio_motions.json"  # the studio's motions as last exported (--motions), one a line
PARTS_V2 = HERE / "made" / "parts_v2.json"     # the outfits converted to parts v2 (parts_v2.py --convert), one a line
COLOUR_NAMES = HERE / "colour_names.json"  # the fill of each item an app recolours, where its pieces do not carry the name (page.html: named)
HIP_WIDTHS = HERE / "hip_widths.json"  # each bottom's 엉덩이 폭 as chosen on the page (the studio's PUT /api/rig-test/hips)
INNER_V2 = HERE / "made" / "inner_v2.json"     # the inner wear converted (INNER), worn in the studio's 모션 and 리깅 tabs alone: no outfit to check or release
V2_LIST = ROOT / "catalog" / "rig_test" / "v2_items.json"  # the outfits converted, for the studio's 편집 (상의 · 하의: v1 / v2)
SHOES_FRONT = ROOT / "catalog" / "rig_test" / "shoes_front.json"  # {a shoe: its svg from the front}, for the studio's list of shoes (정면)
SPITEMS_V2 = HERE / "spitems_v2"  # each special item covering the body (body, feet, tail), its catalog drawing
SHOES_V2 = HERE / "shoes_v2"  # each shoe drawn from the front as the sample's (shoes_L, shoes_R; data-boot: its top, a boot's; data-over: over long trousers too)
FEET_SIDE = HERE / "made" / "feet_side.json"  # the shoes and socks from the side (feet_side.py)
SOCKS_V2 = HERE / "socks_v2"  # the socks drawn anew from the front (a group a foot, data-top: the height of its top)
SETUPS_V2 = HERE / "setups_v2"  # the one-piece outfits: top and bottom as drawn, in two at the waist, shoes and socks from the front (one svg each)
PART_OVERRIDES = HERE / "part_overrides.json"  # the pieces the designer replaced (the page's 조각 card, PUT /api/rig-test/parts)
PARTS_EDIT = HERE / "parts_edit.js"            # the 조각 card's script, put into the page
MOTION_CHECK = HERE / "motion_check.js"        # 모션 점검, put into the page (check_all.py runs the same: motion_check.py)
ENGINE_JS = HERE / "engine_wasm.js"            # the engine's drawing of the clothes and the effects (효과) as the page runs it, built (engine_js): in git, for a Mac without Rust
# (check.rs, check_bare.rs: the checks alone, engine_check.py; never in the page)
ENGINE_SOURCES = [*sorted(f for f in (ROOT / "engine" / "core" / "src" / "v2").glob("*.rs") if not f.name.startswith("check")), ROOT / "engine" / "ffi" / "page" / "src" / "lib.rs", ROOT / "engine" / "Cargo.lock"]
JOINT_RULES_V2 = HERE / "joint_rules_v2.json"  # the 각도 룰 saved on the page (PUT /api/rig-test/rules); none: joints free
ITEM_RULES = HERE / "item_rules.json"  # each outfit's own 다리 허용 범위 (a skirt's; PUT /api/rig-test/item-rules); none: the default
TOP_FITS = HERE / "top_fits.json"  # each top's own 길이 · 밑단 폭 · 치마와 입을 때 (의상 조정; PUT /api/rig-test/top-fits); none: length as drawn, width by itself, tucked
# the outfits worn as parts v2: every top and every bottom (bottom012, a knit of too many points, from its drawing with
# the stitches as plain rows: bottoms_v2/). A skirt is all on the pelvis, the legs under it within its 다리 허용 범위
# (item_rules.json)
V2_ITEMS = [f"top/top{i:03d}" for i in range(1, 38)] + [f"bottom/bottom{i:03d}" for i in range(1, 35)]
V2_ADDED = HERE / "v2_added.json"  # those drawn since, put in by the studio's 시안 → 반영 (studio_server.adopt_draft)
if V2_ADDED.exists():
    V2_ITEMS += json.loads(V2_ADDED.read_text())
INNER = ["top/top_inner", "bottom/bottom_inner"]
V2_SETUPS = [f"{slot}/{f.stem}" for f in sorted(SETUPS_V2.glob("*.svg")) for slot in ("top", "bottom")]  # (each one-piece outfit in two at the waist)


def shoes_v2(files=None):
    """{"shoes/<id>": {"L", "R": its markup, "boot": the height of a boot's top, or None, "over": over long trousers too}}"""
    out = {}
    for f in files or sorted([*SHOES_V2.glob("*.svg"), *SETUPS_V2.glob("*.svg")]):
        got = {g.group(1): g for g in re.finditer(r'<g id="shoes_([LR])"([^>]*)>(.*?)</g>', f.read_text(), re.S)}
        boot = re.search(r'data-boot="([\d.]+)"', got["L"].group(2))
        out[f"shoes/{f.stem}"] = {sd: f"<g data-shoe=\"{sd}\"{re.sub(r' data-(boot|over)="[^"]*"', '', g.group(2))}>{g.group(3).strip()}</g>" for sd, g in got.items()} | \
            {"boot": float(boot.group(1)) if boot else None, "over": "data-over" in got["L"].group(2)}
    return out


def shoes_front():
    """{"shoes001": the pair from the front, one svg}: the shoes drawn anew, and the sample's, which is shoes002."""
    sample = re.findall(r'<(?:path|rect) id="(?:Intersect_[45]|Rectangle 43457(?:_2)?)"[^>]*/>', (HERE / "parts_v2_template.svg").read_text())
    assert len(sample) == 4, "the sample's shoes and soles"
    drawn = {k: v["L"] + v["R"] for k, v in shoes_v2(sorted(SHOES_V2.glob("*.svg"))).items()}
    return {k.split("/")[1]: f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="75 207 50 50" fill="none">{v}</svg>'
            for k, v in sorted({"shoes/shoes002": "".join(sample), **drawn}.items())}


def as_paths(markup):
    """A drawing's shapes as filled paths of M L C Q Z in its own space, circles, strokes and transforms worked in: the
    page moves their points (sockAt)."""
    sys.path.insert(0, str(ROOT / "pipeline"))
    import parts_v2_legs
    import parts_v2_lottie as lottie
    out = []

    def walk(e, m):
        m = lottie.mul(m, lottie.transform(e.get("transform") or ""))
        for c in e:
            walk(c, m)
        if e.tag == "g":
            return
        p, stroke = lottie.to_path(lottie.outline_d(e), m), e.get("stroke")
        paint, alpha = (stroke, e.get("stroke-opacity")) if stroke else (e.get("fill"), e.get("fill-opacity"))
        if stroke:
            p = lottie.stroked(p, float(e.get("stroke-width")))
        out.append(f'<path d="{parts_v2_legs.d_of(p)}" fill="{paint}"' + (f' fill-opacity="{alpha}"' if alpha else "") + "/>")
    walk(ET.fromstring(markup), lottie.IDENTITY)
    return "".join(out)


def socks_v2(files=None):
    """{"socks/<id>": {"L", "R": its markup, "boot": the height of its top (the page draws one as a boot; "bootR": the right one's), "fill": its colour,
    "up": [[y, colour], ...] of one reaching the knee: the bare leg from y down in the colour, each over the last;
    of the others "bend": {"L", "R": its shapes as paths, to be bent with the leg}}}"""
    out = {}
    for f in files or sorted([*SOCKS_V2.glob("*.svg"), *SETUPS_V2.glob("*.svg")]):
        got = {g.group(1): g for g in re.finditer(r'<g id="socks_([LR])" data-top="([\d.]+)"(?: data-up="([^"]*)")?([^>]*)>(.*?)</g>', f.read_text(), re.S)}
        if not got:  # (a one-piece outfit without socks)
            continue
        drawn = {sd: f'<g data-sock="{sd}"{g.group(4)}>{g.group(5).strip()}</g>' for sd, g in got.items()}
        out[f"socks/{f.stem}"] = drawn | \
            {"boot": float(got["L"].group(2)), "bootR": float(got["R"].group(2)), "fill": re.search(r'fill="(#\w+)"', got["L"].group(5)).group(1)} | \
            ({"up": [[float(y), c] for y, c in re.findall(r"(\S+) (\S+)", got["L"].group(3))]} if got["L"].group(3) else
             {"bend": {sd: as_paths(drawn[sd]) for sd in "LR"}})
    return out


NECK = (99.95, 4.65)  # the lab's neck: its middle and half its width
NECK_DOWN, SKIN_TOP = 0.35, 142.4  # px under the shoulder's crest the hole starts (along it: a sliver); the body's own shoulders, no skin over them


def necks_v2(items=None):
    """{"top/<item>": [clear, skin]}: the hole a top's neck is, on its torso: clear, it and up between the neck's sides, where
    no sleeve lies (a lifted arm's round shoulder came over the neck there: a step in a round one, half of top027's V);
    skin, the hole of one wider than the lab's neck, down a little under the cloth ("": none), painted as skin: with the
    sleeve out of it the background showed beside the neck (top015, 035)"""
    sys.path[:0] = [str(ROOT / "pipeline")]
    import pathops
    import splitting
    cut, whole, out = pathops.PathOp.DIFFERENCE, pathops.PathOp.UNION, {}
    for it in json.loads(PARTS_V2.read_text()) if items is None else items:
        cloth = pathops.Path()
        for p in it["pieces"] if it["id"].startswith("top/") else ():
            if p["bone"] == "torso" and p.get("fill") not in (None, "none") and float(p.get("fill-opacity") or 1) * float(p.get("opacity") or 1) == 1:
                cloth = pathops.op(cloth, splitting._to_pathops(p["d"], p.get("fill-rule"), (0, 0)), whole)
        tops = {}
        for k in range(-48, 49):
            x = NECK[0] + k / 4
            strip = pathops.op(cloth, splitting._polygon([(x - .05, 100), (x + .05, 100), (x + .05, 175), (x - .05, 175)]), pathops.PathOp.INTERSECTION)
            if list(strip):
                tops[x] = strip.bounds[1]
        sides = []
        for near in ([x for x in tops if x < NECK[0]][::-1], [x for x in tops if x > NECK[0]]):
            high = min((tops[x] for x in near), default=0)
            sides.append(next(((x, tops[x]) for x in near if tops[x] <= high + 0.4), None))  # (the neck's side: the first as high as the shoulder)
        if None in sides or NECK[0] not in tops or tops[NECK[0]] - max(y for _, y in sides) < 0.5:
            continue  # (no hole: a collar up round the neck, a top drawn flat across)
        (x0, y0), (x1, y1), (a, b) = *sides, (NECK[0] - NECK[1], NECK[0] + NECK[1])
        y0, y1 = y0 + NECK_DOWN, y1 + NECK_DOWN
        low = [(x1, max(y1, SKIN_TOP)), (x1, 175), (x0, 175), (x0, max(y0, SKIN_TOP))]
        up = [(max(a, x0), low[3][1]), (max(a, x0), 120), (min(b, x1), 120), (min(b, x1), low[0][1])]
        clear, skin = ("".join(splitting._d(c, (0, 0)) for c in pathops.op(splitting._polygon(p), cloth, cut).contours
                               if c.bounds[0] < NECK[0] < c.bounds[2] and c.bounds[3] < 170) for p in (up + low, low))
        out[it["id"]] = [clear, skin if x0 < a - 0.5 or x1 > b + 0.5 else ""]
    return out


def bellies_v2():
    """{"top/<setup>": markup}: a suit's round belly, wider than a body between its arms may be (the converter gave what was
    past the arm's line to the sleeves): whole on the torso, over it and the hips, under the arms"""
    return {f"top/{f.stem}": g.group(1).strip() for f in sorted(SETUPS_V2.glob("*.svg"))
            if (g := re.search(r'<g id="belly">(.*?)</g>', f.read_text(), re.S))}


def spitems_v2():
    """{"<id>": {"feet", "tail", "body": its markup ("": none), "foot": the height it stands on and leans about, "pivot": its
    tail's, "over": in front of the head}}: the special items covering the whole body, as drawn (the page: special)"""
    out = {}
    for f in sorted(SPITEMS_V2.glob("*.svg")):
        got = {g.group(1): g for g in re.finditer(r'<g id="(\w+)"([^>]*)>(.*?)</g>', f.read_text(), re.S)}
        body, tail = got["body"].group(2), got.get("tail")
        out[f.stem] = {k: got[k].group(3).strip() if k in got else "" for k in ("feet", "tail", "body")} | \
            {"foot": float(re.search(r'data-foot="([\d.]+)"', body).group(1)), "over": "data-over" in body,
             "pivot": [float(v) for v in re.search(r'data-pivot="([\d. ]+)"', tail.group(2)).group(1).split()] if tail else None}
    return out | {f.stem: json.loads(f.read_text()) for f in sorted(SPITEMS_V2.glob("*.json"))}  # (the designer's own motion: spitem_loop.py, "loop")


def studio_motions():
    with tempfile.TemporaryDirectory() as empty:
        env = {**os.environ, "AVATAR_CATALOG_DIR": str(ROOT / "tests" / "fixtures" / "catalog"),
               "AVATAR_USER_MOTIONS_DIR": empty}
        subprocess.run([sys.executable, str(HERE / "studio_motions.py"), str(FACE)], cwd=ROOT, env=env, check=True)


def outfits_v2(only=()):
    """The outfits converted, from the catalog in use. only: these alone (top/top038, bottom/setup001), the others as they are."""
    keys = [*V2_ITEMS, *V2_SETUPS, *INNER]
    if unknown := [k for k in only if k not in keys]:
        sys.exit(f"v2로 바꾸는 옷이 아닙니다: {', '.join(unknown)}. V2_ITEMS나 setups_v2/에 먼저 더하세요.")
    keys = only or keys
    sys.path.insert(0, str(ROOT / "pipeline"))
    import catalog_store
    folder = catalog_store.active()
    slots = json.loads((folder / "catalog.json").read_text())["slots"] if folder else {}
    there = {f"{slot}/{it['id']}" for slot, s in slots.items() for it in s["items"]}
    missing = [k for k in keys if (f"setup/{k.split('/')[1]}" if "/setup" in k else k) not in there]
    if missing:
        sys.exit(f"지금 카탈로그에 v2로 바꿀 옷이 없습니다: {', '.join(missing[:5])}. 0.54 이상의 카탈로그를 불러온 뒤 다시 실행하세요.")
    for made, mine in ((PARTS_V2, [k for k in keys if k not in INNER]), (INNER_V2, [k for k in keys if k in INNER])):
        if mine:
            subprocess.run([sys.executable, str(HERE / "parts_v2.py"), str(made), *(["--into"] if only else []), *mine], cwd=ROOT, check=True)


def one_line(made):
    """A file of made/ (an entry a line) as the page has it."""
    return made.read_text().replace("\n", "")


def engine_stamp():
    return "// built by build.py from " + hashlib.sha256(b"".join(f.read_bytes() for f in ENGINE_SOURCES)).hexdigest()


def engine_built(stamp, *how, env=None):
    with tempfile.TemporaryDirectory() as out:
        subprocess.run(["wasm-pack", "build", str(ROOT / "engine" / "ffi" / "page"), *how, "--target", "no-modules", "--no-typescript", "--out-dir", out], check=True, env=env)
        glue, wasm = (Path(out) / "avatar_page.js").read_text(), base64.b64encode((Path(out) / "avatar_page_bg.wasm").read_bytes()).decode()
    return f"""{stamp}
const {{ Effects: EngineEffects, Clothes: EngineClothes }} = (() => {{
{glue}
wasm_bindgen.initSync({{ module: Uint8Array.from(atob("{wasm}"), (c) => c.charCodeAt(0)) }});
return wasm_bindgen;
}})();
"""


def engine_js(quick=False):
    """ENGINE_JS, built anew when its Rust has changed (a Mac without wasm-pack: the one in git, said). quick: for a rule being
    looked at, built in some seconds and put in the page alone."""
    if quick:
        return engine_built("// built quick by build.py", "--profile", "quick", "--no-opt")
    if all(f.exists() for f in ENGINE_SOURCES) and not (ENGINE_JS.exists() and ENGINE_JS.read_text().startswith(engine_stamp() + "\n")):
        if not shutil.which("wasm-pack"):
            print("그리기의 Rust 코드가 바뀌었지만 wasm-pack이 없어 git에 있는 것을 씁니다 (cargo install wasm-pack)", file=sys.stderr)
        else:
            # (the paths of this Mac stay out of the file: it goes into git)
            ENGINE_JS.write_text(engine_built(engine_stamp(), "--release", env={**os.environ, "RUSTFLAGS": f"--remap-path-prefix={ROOT}=. --remap-path-prefix={Path.home()}=~"}))
    return ENGINE_JS.read_text()


def engine_swapped(page, js):
    """The page built before with `js` in place of its ENGINE_JS (engine_built's text, from its stamp to its end)."""
    page, n = re.subn(r"^// built (?:quick )?by build\.py.*?^return wasm_bindgen;\n\}\)\(\);\n", lambda _: js, page, flags=re.S | re.M)
    if n != 1:
        raise ValueError(f"ENGINE_JS: {n} in the page")
    return page


def only_engine_changed():
    """Whether the page was built after all it is made from but the engine was last changed (a folder: a file added or gone)."""
    made_from = [HERE, *(f for f in HERE.rglob("*") if f != ENGINE_JS and "__pycache__" not in f.parts), *(ROOT / "pipeline").glob("*.py")]
    return OUT.exists() and OUT.stat().st_mtime > max(f.stat().st_mtime for f in made_from)


def main(quick=False):
    if quick and only_engine_changed():
        OUT.write_text(engine_swapped(OUT.read_text(), engine_js(quick)))
        return print(OUT, "그리기의 Rust만 바꿈")
    base = POSES / f"{BASE}.svg"
    poses = sorted(p for p in POSES.glob("*.svg") if p != base)
    rig = solve(str(base), [str(p) for p in poses])
    rig["originals"] = {p.stem: p.read_text() for p in [base, *poses]}
    page = (HERE / "page.html").read_text()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(page.replace("/*RIG*/null", json.dumps(rig, ensure_ascii=False))
                   .replace("/*STUDIO_FACE*/null", one_line(FACE))
                   .replace("/*PARTS_V2*/null", one_line(PARTS_V2))
                   .replace("/*INNER_V2*/null", one_line(INNER_V2))
                   .replace("/*COLOUR_NAMES*/null", COLOUR_NAMES.read_text().strip())
                   .replace("/*HIP_WIDTHS*/null", HIP_WIDTHS.read_text())
                   .replace("/*PART_OVERRIDES*/null", PART_OVERRIDES.read_text() if PART_OVERRIDES.exists() else "{}")
                   .replace("/*JOINT_RULES_V2*/null", JOINT_RULES_V2.read_text() if JOINT_RULES_V2.exists() else "null")
                   .replace("/*ITEM_RULES*/null", ITEM_RULES.read_text() if ITEM_RULES.exists() else "{}")
                   .replace("/*SHOES_V2*/null", json.dumps(shoes_v2()))
                   .replace("/*SOCKS_V2*/null", json.dumps(socks_v2()))
                   .replace("/*FEET_SIDE*/null", one_line(FEET_SIDE))
                   .replace("/*NECKS_V2*/null", json.dumps({**necks_v2(), **necks_v2(json.loads(INNER_V2.read_text()))}))
                   .replace("/*BELLIES_V2*/null", json.dumps(bellies_v2()))
                   .replace("/*SPITEMS_V2*/null", json.dumps(spitems_v2()))
                   .replace("/*TOP_FITS*/null", TOP_FITS.read_text() if TOP_FITS.exists() else "{}")
                   .replace("/*ENGINE_JS*/", engine_js(quick))
                   .replace("/*PARTS_EDIT_JS*/", PARTS_EDIT.read_text())
                   .replace("/*MOTION_CHECK_JS*/", MOTION_CHECK.read_text()))
    V2_LIST.write_text(json.dumps([*V2_ITEMS, *(f"{slot}/{f.stem}" for slot, at in (("setup", SETUPS_V2), ("shoes", SHOES_V2), ("socks", SOCKS_V2), ("spitem", SPITEMS_V2)) for f in sorted(at.glob("*.svg"))), *(f"spitem/{f.stem}" for f in sorted(SPITEMS_V2.glob("*.json")))]) + "\n")
    SHOES_FRONT.write_text(json.dumps(shoes_front(), indent=0) + "\n")
    print(OUT, f"{OUT.stat().st_size // 1024} KB")
    for n, p in rig["poses"].items():
        big = {b: g for b, g in p["gaps"].items() if g > 0.5}
        if big:
            print(f"  {n}: joints off their pivot (px) {big}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--page-only", action="store_true", help="the page alone (as with nothing given)")
    ap.add_argument("--convert", nargs="*", metavar="top/top038", help="convert these outfits anew first; none named: every one")
    ap.add_argument("--motions", action="store_true", help="export the studio's motions anew first")
    ap.add_argument("--quick", action="store_true", help="the engine's Rust built in some seconds, for a drawing rule being looked at; build with --page-only before a commit")
    args = ap.parse_args()
    if args.page_only and (args.motions or args.convert is not None):
        ap.error("--page-only는 --convert, --motions와 함께 쓰지 않습니다")
    if args.motions:
        studio_motions()
    if args.convert is not None:
        outfits_v2(args.convert)
    main(args.quick)
