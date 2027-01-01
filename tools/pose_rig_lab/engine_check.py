"""The outline and the jumps of the clothes looked for by the engine itself (engine/core/src/v2/check.rs, check_bare.rs), in every
frame of every motion: the 점검 탭's 「옷 외곽선」 and 「모양이 튐」 where Rust is (tools/check_all.py run_engine; else outline_check.py,
motion_check.js mcShapes). docs/parts-v2.md 「Rust 점검」.

usage: engine_check.py [outfit ...] [--motions nod ...] [--against <a run's summary.json, or its folder>] [--threads 10]
  -> what it found: build/engine_check/found.json. --against: which of that run's findings it found too, and which not
"""
import argparse
import collections
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build" / "engine_check"
OUTLINE = {"kink": "꺾임", "facet": "각진 곡선", "step": "턱", "gap": "틈", "speck": "조각",
           "apart": "끊김", "seam": "맨살 선", "skin": "피부 비침", "legslit": "맨다리 틈", "inner": "안쪽 꺾임"}  # check_all.py's name of each
JUMP = {"shape": "튐", "swap": "튐"}
NEAR = 1.5  # lab: a finding this near is the same one
NEAR_JUMP = 8.0  # ... and a jump, told by the middle of a wide patch
SEEN = {"꺾임": ("off", 0.75), "틈": ("size", 0.5), "조각": ("size", 0.5), "튐": ("size", 2.5)}  # to be seen (pipeline/outfit_drafts.py BIG)


HERE = Path(__file__).resolve().parent
CODE = ROOT / "engine" / "core" / "src" / "v2"


def here():
    """Is there what it needs (Rust: a developer's Mac, not the app)?"""
    return not os.environ.get("AVATAR_APP") and bool(shutil.which("cargo")) and bool(shutil.which("node")) and CODE.exists()


def node(*args):
    subprocess.run(["node", str(HERE / "engine_check.js"), *map(str, args)], cwd=ROOT / "tools", check=True)


def asked(items=()):
    """What is to be looked through: the kit with its motions, each outfit as the page wears it, its poses (engine_check.js)."""
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"asked-{os.getpid()}.json"
    try:
        node(path, *items)
        return json.loads(path.read_text())
    finally:
        path.unlink(missing_ok=True)


def keys(what):
    """{"outfits": {id: key}, "motions": {name: key}}: all that an outfit's findings come from but the motions (the drawing's code
    and the checks', the kit, its own data and poses), and each motion. The same key: nothing to look at again."""
    sha = lambda v: hashlib.sha1(json.dumps(v, sort_keys=True, ensure_ascii=False).encode()).hexdigest()  # noqa: E731
    kit = json.loads(json.dumps(what["kit"]))
    motions = kit.pop("motions")
    code = sorted([*CODE.glob("*.rs"), HERE / "motion_check.js", HERE / "combo_check.py", HERE / "outline_check.py"])
    whole = sha([kit, what["head"], what["rules"], [hashlib.sha1(p.read_bytes()).hexdigest() for p in code]])
    return {"outfits": {**{o["id"]: sha([whole, o["items"], o["poses"]]) for o in what["outfits"]}, **{i: sha([whole, v]) for i, v in what["shoes"].items()}}, "motions": {n: sha(m) for n, m in motions.items()}}


def look(what, motions=(), threads=None, only=None, still=False, step=lambda done: None):
    """What the engine's check found in `asked`'s: {"outfits", "poses", "frames", "outlines", "found": [line of check.rs Line]}.
    only: {outfit: the motions to look at in it, its poses left out}; still: the poses alone; step: told how many outfits are begun."""
    if unknown := [m for m in motions if m not in what["names"]]:
        raise SystemExit(f"없는 모션입니다: {', '.join(unknown)}")
    OUT.mkdir(parents=True, exist_ok=True)
    path, found = OUT / f"look-{os.getpid()}.json", OUT / f"found-{os.getpid()}.json"
    try:
        path.write_text(json.dumps({**what, "outfits": [{**o, **({"only": only[o["id"]]} if o["id"] in (only or {}) else {})} for o in what["outfits"]]}))
        p = subprocess.Popen(["cargo", "run", "-q", "--release", "-p", "avatar-engine", "--features", "check", "--bin", "v2_check", "--", str(path), str(found),
                              str(threads or max(1, min(10, (os.cpu_count() or 4) - 4))), *(["-"] if still else motions)], cwd=ROOT / "engine", stderr=subprocess.PIPE, text=True)
        said = []
        for line in p.stderr:
            if line.startswith("outfit "):
                step(int(line.split()[1]))
            else:
                said.append(line)
        if p.wait():
            raise RuntimeError("".join(said[-20:]).strip() or "v2_check failed")
        return json.loads(found.read_text())
    finally:
        path.unlink(missing_ok=True)
        found.unlink(missing_ok=True)


def drawn(places):
    """The figure's markup at each place ({"id", "pose"} or {"id", "motion", "frame"})."""
    if not places:
        return []
    OUT.mkdir(parents=True, exist_ok=True)
    path, out = OUT / f"places-{os.getpid()}.json", OUT / f"shots-{os.getpid()}.json"
    try:
        path.write_text(json.dumps(places))
        node("--shots", path, out)
        with out.open() as lines:
            return [json.loads(line) for line in lines]
    finally:
        path.unlink(missing_ok=True)
        out.unlink(missing_ok=True)


def told_by(summary):
    """The outline's and the jumps' findings of a run of check_all.py, each outfit's and pose's apart."""
    for issue in summary["issues"]:
        for one in [issue, *(issue.get("also") or [])]:
            one = {**issue, **one}
            kind = OUTLINE.get(one["kind"]) if one["group"] == "outline" else JUMP.get(one["kind"]) if one["group"] == "move" else None
            if kind:
                yield {"id": one["target"], "kind": kind, "where": one.get("pose") if one["group"] == "outline" else one["motion"],
                       "at": one["at"], "frame": one.get("frame"), "message": one["message"]}


def against(found, theirs, items=None):
    """(findings of theirs found too, not found, found in the poses here alone)."""
    mine = collections.defaultdict(list)
    for f in found:
        mine[f["id"], f["kind"], f.get("pose") or f["motion"]].append(f)
    both, lost, used = [], [], set()
    for t in theirs:
        if items and t["id"] not in items:
            continue
        near = [f for f in mine[t["id"], t["kind"], t["where"]] if math.dist(f["at"], t["at"]) < (NEAR_JUMP if t["kind"] == "튐" else NEAR)]
        (both if near else lost).append(t)
        used.update(id(f) for f in near)
    return both, lost, [f for f in found if f.get("pose") and id(f) not in used]


def seen(f):
    key, least = SEEN.get(f["kind"], (None, 0))
    return bool(key) and (f.get(key) or 0) >= least


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("items", nargs="*")
    ap.add_argument("--motions", nargs="+", default=[])
    ap.add_argument("--against", type=Path)
    ap.add_argument("--threads", type=int)
    args = ap.parse_args()
    began = time.time()
    what = asked(args.items)
    told, names = look(what, args.motions, args.threads), what["names"]
    found = told["found"]
    (OUT / "found.json").write_text(json.dumps(told, ensure_ascii=False))
    print(f"{told['outfits']}벌 · 포즈 {told['poses']}장 · 모션 {told['frames']:,}프레임(외곽선은 서로 다른 자세 {told['outlines']:,}장) · {time.time() - began:.0f}초")
    for kind, n in collections.Counter(("포즈" if f.get("pose") else "모션", f["kind"]) for f in found).most_common():
        print(f"  {' '.join(kind)} {n}")
    jumps = [f for f in found if f["kind"] == "튐"]
    for f in sorted((f for f in jumps if not f.get("kept")), key=lambda f: -f["size"]):
        print(f"튐 {f['id']} · {names[f['motion']]} {f['frame']}프레임 · 폭 {f['size']:.1f} · {f['times']}번")
    if kept := [f for f in jumps if f.get("kept")]:
        most = {}
        for f in sorted(kept, key=lambda f: f["size"]):
            most[f["id"], f["kept"]] = f["size"]
        for why in sorted({why for _, why in most}):
            print(f"그대로 두기로 한 튐({why}): " + ", ".join(f"{i} 폭 {size:.1f}" for (i, w), size in reversed(most.items()) if w == why))
    if args.against:
        path = args.against / "summary.json" if args.against.is_dir() else args.against
        checked = {f"{i}" for i in args.items} or None
        both, lost, more = against(found, told_by(json.loads(path.read_text())), checked)
        by = lambda all_: ", ".join(f"{k} {n}" for k, n in collections.Counter(f["kind"] for f in all_).most_common()) or "없음"
        print(f"지금 점검과 같은 것 {len(both)}: {by(both)}\n지금 점검에만 있는 것 {len(lost)}: {by(lost)}\n포즈에서 새로 나온 것 {len(more)}: {by(more)} (눈에 보일 크기 {sum(map(seen, more))})")
        (OUT / "against.json").write_text(json.dumps({"lost": lost, "more": more}, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
