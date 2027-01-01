"""모션 전후 비교: what a change did to the v2 motions, in the outfits that stand for all of them. Every motion is drawn in each
outfit by the 리깅 테스트 page as it was (a git commit's) and as it is now, and whatever differs is named, a fault or not
(모션 점검, motion_check.py, looks for the faults it knows). docs/parts-v2.md 「모션 전후 비교」.

usage: motion_compare.py [--before HEAD] [--expect hop top/top001 ...] [--items top/top001 ...] [--all-items] [--every-frame] [--motions nod ...]
  --before   a commit, or a page's file
  --expect   the motions and outfits meant to change: the others that did are told apart
  -> exit 0: nothing changed but what was meant, 1: something else did, 2: an outfit could not be looked at.
     The worst of each motion, before and after: build/motion_compare/index.html
"""
import argparse
import base64
import html
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "catalog" / "rig_test" / "index.html"
OUT = ROOT / "build" / "motion_compare"
STEP = 3  # every third frame drawn (an outfit takes 3-48 s a page with all of them); the poses are compared in all
SEEN = 0.5  # lab²: less than this changed is not seen
KINDS = {"move": "움직임이 바뀜", "draw": "그림이 바뀜", "new": "새 모션", "gone": "없어진 모션"}


def compare(before, after, items, step=STEP, chromes=8, motions=(), progress=lambda r: None):
    """Each outfit's line of motion_compare_run.js, and its shots."""
    # (the ones that take longest first: none is left alone at the end)
    p = subprocess.Popen(["node", str(Path(__file__).with_name("motion_compare_run.js")), str(before), str(after), json.dumps(sorted(items, key=lambda i: not i.startswith("setup/"))), str(step), str(chromes), json.dumps(list(motions))],
                         cwd=ROOT / "tools", stdout=subprocess.PIPE, text=True)
    got, shots = {}, {}
    for line in p.stdout:
        r = json.loads(line)
        if "shots" in r:
            shots = r["shots"]
        else:
            got[r["item"]] = r
            progress(r)
    p.wait()
    for item in items:  # (never passed by itself)
        got.setdefault(item, {"item": item, "error": "점검이 끝나지 않음"})
    return [got[i] for i in items], shots


def fold(results, expect=()):
    """A line a motion: {"motion", "label", "kind", "items", "area", "frame", "worst", "meant", "seen"}, what was not meant first."""
    by = {}
    for r in results:
        for c in r.get("changed", []):
            by.setdefault((c["motion"], r["item"] in expect or c["motion"] in expect), []).append((r["item"], c))
    out = []
    for (motion, meant), at in by.items():
        item, worst = max(at, key=lambda x: x[1].get("area", 0))
        kinds = {c["kind"] for _, c in at}
        out.append({"motion": motion, "label": worst["label"], "kind": next(k for k in KINDS if k in kinds), "items": [i for i, _ in at], "area": worst.get("area", 0),
                    "frame": worst.get("frame"), "worst": item, "meant": meant, "seen": any("area" not in c or "length" in c or c["area"] >= SEEN for _, c in at)})
    return sorted(out, key=lambda c: (c["meant"], not c["seen"], -c["area"]))


def outfits():
    """Every v2 outfit, shoes, socks and special items too."""
    return [i for i in json.loads((PAGE.parent / "v2_items.json").read_text()) if i.split("/")[0] in ("top", "bottom", "setup", "shoes", "socks", "spitem")]


def page_of(commit, folder):
    """The page as a commit has it, written in a folder."""
    page = Path(folder) / "index.html"
    page.write_bytes(subprocess.run(["git", "show", f"{commit}:{PAGE.relative_to(ROOT)}"], cwd=ROOT, check=True, stdout=subprocess.PIPE).stdout)
    return page


def commits(n=15):
    """[{"id", "at", "title"}]: the last commits the page changed in, newest first: what it can be compared with."""
    told = subprocess.run(["git", "log", f"-{n}", "--format=%h%x09%ct%x09%s", "--", str(PAGE.relative_to(ROOT))], cwd=ROOT, check=True, stdout=subprocess.PIPE, text=True).stdout
    return [{"id": i, "at": int(at), "title": title} for i, at, title in (row.split("\t", 2) for row in told.splitlines())]


def line(c, total):
    where = "모든 옷" if len(c["items"]) == total else f"{len(c['items'])}벌: {', '.join(c['items'][:6])}{' …' if len(c['items']) > 6 else ''}"
    worst = "" if c["frame"] is None else f", 가장 큰 곳 {c['worst']} {c['frame']}프레임 넓이 {c['area']}"
    return f"{c['label']} ({c['motion']}): {KINDS[c['kind']]}{'' if c['seen'] else ' (본 프레임에서는 눈에 보이지 않음)'} ({where}{worst})"


def report(changes, shots, total):
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    rows = []
    for c in changes:
        picture = ""
        if shot := shots.get(c["motion"], {}).get("png"):
            (OUT / f"{c['motion']}.png").write_bytes(base64.b64decode(shot))
            s = shots[c["motion"]]
            picture = f'<p>{html.escape(s["item"])} {s["frame"]}프레임 (왼쪽 고치기 전 · 오른쪽 고친 뒤)</p><img src="{html.escape(c["motion"])}.png" width="800">'
        rows.append(f"<h2>{'예상한 변화' if c['meant'] else '예상하지 않은 변화'}</h2><p>{html.escape(line(c, total))}</p>{picture}")
    (OUT / "index.html").write_text(f'<!doctype html><meta charset="utf-8"><title>모션 전후 비교</title><style>body{{font:14px sans-serif;margin:24px}}h2{{font-size:16px}}img{{border:1px solid #ddd}}</style>{"".join(rows) or "바뀐 것 없음"}')


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--before", default="HEAD")
    ap.add_argument("--after", type=Path, default=PAGE)
    ap.add_argument("--expect", nargs="+", default=[])
    ap.add_argument("--items", nargs="+")
    ap.add_argument("--all-items", action="store_true", help="every v2 outfit, not those that stand for them")
    ap.add_argument("--every-frame", action="store_true", help="the drawings of every frame, looked at as pictures: slow, with --items or --motions")
    ap.add_argument("--motions", nargs="+", default=[], help="these alone: while one is worked on, not to end with")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "tools"), str(ROOT / "tools" / "pose_rig_lab")]
    import item_types
    items = args.items or (outfits() if args.all_items else item_types.representatives(outfits()))
    with tempfile.TemporaryDirectory(prefix="avatar_motion_compare_") as tmp:
        before = Path(args.before)
        if not before.is_file():
            before = page_of(args.before, tmp)
        done = []
        results, shots = compare(before.resolve(), args.after.resolve(), items, 1 if args.every_frame else STEP, args.workers, args.motions,
                                 lambda r: (done.append(r), print(f"\r{len(done)}/{len(items)}", end="", file=sys.stderr, flush=True)))
        print(file=sys.stderr)
    changes, failed = fold(results, args.expect), [r for r in results if "error" in r]
    report(changes, shots, len(items))
    for meant, title in ((False, "예상하지 않은 변화"), (True, "예상한 변화")):
        if some := [c for c in changes if c["meant"] is meant]:
            print(f"[{title}]", *(f"  {line(c, len(items))}" for c in some if c["seen"]), sep="\n")
            if unseen := [c["label"] for c in some if not c["seen"]]:
                print(f"  눈에 보이는 차이를 못 찾았지만 그리는 내용이 달라짐 (모션마다 {'모든' if args.every_frame else '최대 8'}프레임을 그림으로 봄{'' if args.every_frame else ', 모두 보려면 --every-frame'}): {', '.join(unseen)}")
    unmoved = [e for e in args.expect if not any(c["meant"] and (e == c["motion"] or e in c["items"]) for c in changes)]
    if unmoved:
        print(f"[바뀔 것이라 했지만 그대로] {', '.join(unmoved)}")
    for r in failed:
        print(f"[보지 못함] {r['item']}: {r['error']}")
    same = sum(bool(r.get("same")) for r in results)
    print(f"옷 {len(items)}벌 중 그려서 비교 {len(items) - same - len(failed)}, 코드와 데이터가 같음 {same}, 보지 못함 {len(failed)} · "
          f"예상하지 않은 변화 {sum(not c['meant'] for c in changes)}, 예상한 변화 {sum(c['meant'] for c in changes)}")
    if args.motions:
        print(f"고른 모션 {len(args.motions)}개만 봤습니다: {', '.join(args.motions)}")
    if changes:
        print(f"그림: {OUT / 'index.html'}")
    return 2 if failed else 1 if any(not c["meant"] for c in changes) else 0


if __name__ == "__main__":
    sys.exit(main())
