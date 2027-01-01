#!/usr/bin/env python3
"""출시 점검: what the 출시 tab exports, played as the app plays it and compared with the studio's own drawing. docs/release-check.md.

usage: release_check.py [engine] [fx] [lottie] [players] [--motions NAME ...] [--seed N] [--out DIR]   (no part named: all four)
  engine   the 엔진 데이터 of every motion of the 출시 tab, every outfit in each, drawn by the Rust engine
  fx       the designer's motions put in the release (출시에 넣기) that have effects: what the effects add, by the page and by the engine
  lottie   the Lottie files of a draw of the items (another each day: --seed), outfits of them put together again
  players  those outfits as one Lottie in lottie-ios (a simulator) and lottie-android (the emulator that is on), after lottie
A part that could not be run fails the check: it says so. Everything is written under build/release_check/."""
import argparse
import datetime
import json
import os
import random
import shutil
import subprocess
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LAB = ROOT / "tools" / "pose_rig_lab"
sys.path[:0] = [str(LAB), str(ROOT / "pipeline"), str(ROOT / "engine" / "fixtures")]

GROUPS = ("감정", "동작")   # the 출시 tab's (catalog/studio/package.js RELEASE_GROUPS)
SEEN = 30                   # places 3 px square off in an outfit put together again: over it is a defect (item_lottie.apart; a hem 1-2 px lower is under it)
EDGE = 150                  # px of 300x420 a player draws otherwise than rlottie, past an edge's 1 px: over it is a defect (thin lines alone reach 112)
DRAW = {"top": 5, "bottom": 5, "shoes": 3, "socks": 2, "setup": 3, "spitem": 1}
DRAW_WORN = {"base": 1, "faceexpression": 2, "hair": 3, "headwear": 3, "headitem": 1, "faceitem": 2, "beard": 1, "facedeco": 1, "bditem": 4, "bddeco": 6}
# who the designer's effects are seen on, as worn_reference.CASES and CARRIED: trousers, a skirt and a long one-piece (a motion may have other
# movements for these), four faces (the eyes and the mouth elsewhere on each), with glasses, and something on the back
FX_WORN = {"trousers": ("wind", {"top": "top/top002", "bottom": "bottom/bottom001", "shoes": "shoes/shoes001", "socks": ""}, {"bditem": "backitem019", "faceexpression": "faceexpression004-01"}),
           "skirt": ("sleeveless", {"top": "top/top001", "bottom": "bottom/bottom014", "shoes": "shoes/shoes001", "socks": ""}, {}),
           "long": ("gloves", "setup016", {}),
           "trousers_3": ("wind", {"top": "top/top001", "bottom": "bottom/bottom001", "shoes": "", "socks": ""}, {"faceexpression": "faceexpression003-01"})}
FX_FRAMES = 9               # of a motion, evenly from its first to its last
FX_OFF = 50                 # px of 545x763 an effect is otherwise in the engine: over it is a defect (16 of 18 motions 10 at most; the least effect the 모션 점검 calls seen is 74)
SDK = Path(os.environ.get("ANDROID_HOME") or Path.home() / "Library" / "Android" / "sdk")
STUDIO_JDK = Path("/Applications/Android Studio.app/Contents/jbr/Contents/Home")


def run(*cmd, **kw):
    done = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **kw)
    if done.returncode:
        raise RuntimeError(f"{Path(str(cmd[0])).name}: {(done.stderr or done.stdout).strip()[-600:]}")
    return done.stdout


def engine(motions, out, seed):
    """-> problems, of every outfit in every motion."""
    names = out / "names.json"
    names.write_text(json.dumps(motions))
    run("node", LAB / "v2_kit.js", out / "data", "", json.dumps(motions))
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(lambda k: run("node", HERE / "engine_pages.js", out / f"{k}.jsonl", names, k, 5, seed), range(5)))
    with (out / "pages.jsonl").open("wb") as whole:
        for k in range(5):
            with (out / f"{k}.jsonl").open("rb") as f:
                shutil.copyfileobj(f, whole)
            (out / f"{k}.jsonl").unlink()
    done = subprocess.run(["cargo", "test", "--release", "--lib", "the_engine_draws_what_the_page_draws", "--", "--nocapture"], cwd=ROOT / "engine", capture_output=True, text=True,
                          env={**os.environ, "AVATAR_V2_KIT": str(out / "data"), "AVATAR_V2_PAGES": str(out / "pages.jsonl")})
    said = [line for line in done.stdout.splitlines() if line.startswith("OFF ") or "outfits off" in line]
    print("\n".join(line[:200] for line in said), flush=True)
    (out / "pages.jsonl").unlink()  # (a gigabyte)
    if not any("outfits off" in line for line in said):
        return [f"엔진 시험이 돌지 않았습니다: {done.stderr[-400:]}"]
    return [line[:200] for line in said if line.startswith("OFF ")]


def fx(motions, out):
    """-> problems, of the designer's motions put in the release that have effects."""
    import motion_v2
    import worn_reference
    made = [r for r in motion_v2.released() if r.get("effects") and (not motions or r["name"] in motions)]
    if not made:
        print("출시에 넣은 효과 모션이 없습니다", flush=True)
        return []
    frames = {r["name"]: sorted({round(k * (r["frames"] - 1) / (FX_FRAMES - 1)) for k in range(FX_FRAMES)}) for r in made}
    bare = [{**r, "name": r["name"] + "_bare", "effects": []} for r in made]
    fixtures, folder = ROOT / "engine" / "fixtures" / "out", out / "drawn"
    worn_reference.CARRIED = {c: w[2] for c, w in FX_WORN.items()}
    try:
        worn_reference.drawn(fixtures, folder, {c: (*w[:2], [r["name"] for r in made + bare]) for c, w in FX_WORN.items()}, made + bare, lambda m: frames[m.removesuffix("_bare")], "whole")
    except subprocess.CalledProcessError as e:  # (it said why itself, above)
        return [f"출시에 넣은 효과 모션을 내보내거나 그리지 못했습니다: {Path(e.cmd[1]).name}의 오류를 보세요"]
    done = subprocess.run(["cargo", "test", "--release", "--test", "worn", "a_worn_bodys_motions_are_the_pages", "--", "--nocapture"], cwd=ROOT / "engine", capture_output=True, text=True,
                          env={**os.environ, "AVATAR_WORN": str(folder)})
    if "worst " not in done.stdout:
        return [f"엔진 시험이 돌지 않았습니다: {(done.stderr + done.stdout)[-400:]}"]
    grounds = {c: tuple(round(255 * v) for v in json.loads((fixtures / "combos" / f"{w[0]}.json").read_text())["background"]) for c, w in FX_WORN.items()}
    rows = sorted(((effects_apart(folder, case, r["name"], f, grounds[case]), r, case, f) for r in made for case in FX_WORN for f in frames[r["name"]]), key=lambda x: -x[0])
    said = [f"{r['name']} 「{r['label']}」 {case} {f}프레임: {n}px 다름 ({folder}/{case}__{r['name']}__{f}.png, engine/worn__{case}__{r['name']}__{f}__live.png)" for n, r, case, f in rows]
    print(f"효과 모션 {len(made)}개, 그림 {len(rows)}장, 가장 다른 것: {said[0]}", flush=True)
    return [line for line, row in zip(said, rows) if row[0] > FX_OFF]


def effects_apart(folder, case, motion, frame, ground):
    """How many px of a picture the effects are otherwise by the engine than by the page. The same is drawn without its effects too:
    where those pictures are apart already (a tail the engine sways by its own clock) is no fault of the effects."""
    from PIL import Image

    def opened(path):
        pic = Image.open(path).convert("RGBA")
        return Image.alpha_composite(Image.new("RGBA", pic.size, ground), pic).convert("RGB")

    both, neither = (apart(opened(folder / f"{case}__{m}__{frame}.png"), opened(folder / "engine" / f"worn__{case}__{m}__{frame}__live.png")) for m in (motion, motion + "_bare"))
    return int((both & ~neither).sum())


def drawn_items(seed):
    """The items of this seed's draw, "slot/item"."""
    import item_lottie
    rand, items = random.Random(seed), item_lottie.items_of()
    worn = {slot: [i for i in items["worn"] if i.split("/")[0] == slot] for slot in DRAW_WORN}
    return [i for of, many in ((items, DRAW), (worn, DRAW_WORN)) for slot, n in many.items() for i in sorted(rand.sample(of[slot], min(n, len(of[slot]))))]


def lottie(motions, out, seed):
    items = drawn_items(seed)
    print("아이템:", *items, flush=True)
    # (one at a time: it draws in 8 Chromes itself, three at once brought the load of the machine to 400)
    text = run(sys.executable, LAB / "item_lottie.py", "--motions", *motions, "--items", *items, "--out", out / "release", "--check", 12)
    said = [line for line in text.splitlines() if line.startswith("off ")]
    said.sort(key=lambda line: -int(line.split()[1]))
    print("\n".join(said[:10]) or "다른 곳 없음", flush=True)
    return [line for line in said if int(line.split()[1]) > SEEN]


def reference(pack, out):
    """rlottie's drawings of the pack, 300x420 on white."""
    import numpy as np
    from PIL import Image
    from rlottie_python import LottieAnimation
    out.mkdir()
    for name, frames in json.loads((pack / "frames.json").read_text()).items():
        text = (pack / name).read_text() if name.endswith(".json") else None
        if text is None:
            with zipfile.ZipFile(pack / name) as z:
                text = z.read(next(n for n in z.namelist() if n.split("/")[0] in ("a", "animations"))).decode()
        a = LottieAnimation.from_data(text)
        w, h = a.lottie_animation_get_size()
        k = min(300 / w, 420 / h)
        for f in frames:
            v = np.asarray(a.render_pillow_frame(frame_num=f, width=w * 2, height=h * 2).convert("RGBA").resize((round(w * k), round(h * k)), Image.LANCZOS)).astype(int)
            on = Image.new("RGB", (300, 420), "white")  # (rlottie's colours are premultiplied)
            on.paste(Image.fromarray(np.minimum(255, v[..., :3] + 255 - v[..., 3:]).astype("uint8")), ((300 - v.shape[1]) // 2, (420 - v.shape[0]) // 2))
            on.save(out / f"{name}.{f}.png")


def far(a, b):
    from PIL import Image
    return int(apart(*(Image.open(p).convert("RGB") for p in (a, b))).sum())


def apart(*pics):
    """Where the one picture is over 40 of 255 from every neighbour's of the other, or the other way round."""
    import numpy as np
    from PIL import ImageFilter
    (x, lo, hi), (y, lo2, hi2) = [[np.asarray(v).astype(int) for v in (p, p.filter(ImageFilter.MinFilter(3)), p.filter(ImageFilter.MaxFilter(3)))] for p in pics]
    return np.maximum(np.maximum(lo - y, y - hi), np.maximum(lo2 - x, x - hi2)).max(2) > 40


def ios(pack, out):
    app = ROOT / "build" / "release_check" / "ios_app"
    shutil.copytree(HERE / "ios", app, dirs_exist_ok=True)
    run("xcodegen", "-q", cwd=app)
    run("xcodebuild", "-project", "LottieProbe.xcodeproj", "-scheme", "LottieProbe", "-destination", "generic/platform=iOS Simulator", "ARCHS=arm64", "-derivedDataPath", "dd", "build", cwd=app)
    phones = [d for of in json.loads(run("xcrun", "simctl", "list", "devices", "available", "-j"))["devices"].values() for d in of if d["name"].startswith("iPhone")]
    phone = next((d for d in phones if d["state"] == "Booted"), phones[-1])
    if phone["state"] != "Booted":
        run("xcrun", "simctl", "boot", phone["udid"])
    try:
        run("xcrun", "simctl", "install", phone["udid"], app / "dd/Build/Products/Debug-iphonesimulator/LottieProbe.app")
        docs = Path(run("xcrun", "simctl", "get_app_container", phone["udid"], "dev.avatar.LottieProbe", "data").strip()) / "Documents"
        for old in ("in", "out"):  # (our own app's)
            shutil.rmtree(docs / old, ignore_errors=True)
        shutil.copytree(pack, docs / "in")
        run("xcrun", "simctl", "launch", "--console-pty", phone["udid"], "dev.avatar.LottieProbe")
        shutil.copytree(docs / "out", out)
        return json.loads((docs / "report.json").read_text()), (".ca", ".main")
    finally:
        if phone["state"] != "Booted":
            run("xcrun", "simctl", "shutdown", phone["udid"])


def android(pack, out):
    app, adb, there = ROOT / "build" / "release_check" / "android_app", SDK / "platform-tools" / "adb", "/sdcard/Android/data/dev.probe/files"
    shutil.copytree(HERE / "android", app, dirs_exist_ok=True)
    for own in ("gradle", "gradlew", "gradle.properties", "build.gradle.kts", "settings.gradle.kts"):  # (the engine's example's)
        src = ROOT / "engine" / "android" / own
        shutil.copytree(src, app / own, dirs_exist_ok=True) if src.is_dir() else shutil.copy2(src, app / own)
    (app / "local.properties").write_text(f"sdk.dir={SDK}\n")
    run("./gradlew", "-q", ":app:assembleDebug", cwd=app, env={**os.environ, **({"JAVA_HOME": str(STUDIO_JDK)} if STUDIO_JDK.exists() else {})})
    phone = next((line.split()[0] for line in run(adb, "devices").splitlines()[1:] if line.startswith("emulator-") and line.endswith("device")), None)
    if not phone:
        raise RuntimeError("켜진 Android 에뮬레이터가 없습니다. 켜고 다시 돌리세요: emulator -avd <이름> -no-window")
    run(adb, "-s", phone, "install", "-r", app / "app/build/outputs/apk/debug/app-debug.apk")
    run(adb, "-s", phone, "shell", "pm", "clear", "dev.probe")  # (our own app's data)
    run(adb, "-s", phone, "shell", "am", "start", "-n", "dev.probe/.Main")

    def wait(name):
        for _ in range(300):
            if subprocess.run([adb, "-s", phone, "shell", "ls", f"{there}/{name}"], capture_output=True).returncode == 0:
                return
            time.sleep(1)
        raise RuntimeError(f"앱이 {name}을 만들지 않았습니다. adb logcat에서 dev.probe를 보세요")

    wait("in")
    run(adb, "-s", phone, "push", f"{pack}/.", f"{there}/in/")
    run(adb, "-s", phone, "shell", "touch", f"{there}/in/ready")
    wait("report.json")
    run(adb, "-s", phone, "pull", f"{there}/out", out)
    run(adb, "-s", phone, "pull", f"{there}/report.json", out / "report.json")
    return json.loads((out / "report.json").read_text()), ("",)


def players(out, seed):
    pack, found = out / "pack", []
    release = out.parent / "lottie" / "release"
    if not release.exists():
        return ["재생할 파일이 없습니다. lottie와 함께 돌리세요"]
    run("node", HERE / "outfits.js", release, pack, 2, seed)
    frames, worn = [json.loads((pack / name).read_text()) for name in ("frames.json", "worn.json")]
    reference(pack, out / "rlottie")
    for play in (ios, android):
        try:
            report, kinds = play(pack, out / play.__name__)
        except (OSError, RuntimeError, StopIteration, IndexError) as e:
            found.append(f"{play.__name__}: 돌리지 못했습니다: {e}")
            continue
        found += [f"{play.__name__} {name}: {row[k]}" for name, row in report.items() for k in ("error", "warnings", "ca_log", "main_log", "auto_log") if row.get(k)]
        worst = []
        for kind in kinds:
            for name, at in frames.items():
                for f in at:
                    p = out / play.__name__ / f"{name}{kind}.{f}.png"
                    worst.append((far(out / "rlottie" / f"{name}.{f}.png", p) if p.exists() else 10 ** 6, f"{name}{kind} {f}", worn.get(name)))
        worst.sort(key=lambda x: -x[0])
        print(f"{play.__name__}: 그림 {len(worst)}장, 가장 다른 것 {worst[0][:2]}", flush=True)
        found += [f"{play.__name__} {n} {name} {w or ''}" for n, name, w in worst if n > EDGE]
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("parts", nargs="*", metavar="part")
    ap.add_argument("--motions", nargs="+")
    ap.add_argument("--seed", type=int, default=int(datetime.date.today().strftime("%y%m%d")))
    ap.add_argument("--out", type=Path, help="an empty or new folder")
    args = ap.parse_args()
    if wrong := set(args.parts) - {"engine", "fx", "lottie", "players"}:
        ap.error(f"no such part: {', '.join(sorted(wrong))}")
    import item_lottie
    out = (args.out or ROOT / "build" / "release_check" / datetime.datetime.now().strftime("%m%d_%H%M%S")).resolve()
    motions, problems = args.motions or [m["name"] for m in item_lottie.motions_of() if m["group"] in GROUPS], {}
    print(f"출시 점검: 모션 {len(motions)}개, 고른 번호 {args.seed}, {out}", flush=True)
    for part in args.parts or ("engine", "fx", "lottie", "players"):
        (out / part).mkdir(parents=True)
        begun = time.time()
        problems[part] = players(out / part, args.seed) if part == "players" else fx(args.motions, out / part) if part == "fx" else {"engine": engine, "lottie": lottie}[part](motions, out / part, args.seed)
        print(f"[{part}] 문제 {len(problems[part])}개, {time.time() - begun:.0f}초", *(p[:400] for p in problems[part][:20]), sep="\n  ", flush=True)
    (out / "result.json").write_text(json.dumps({"seed": args.seed, "motions": motions, "problems": problems}, ensure_ascii=False, indent=1))
    return any(problems.values())


if __name__ == "__main__":
    sys.exit(main())
