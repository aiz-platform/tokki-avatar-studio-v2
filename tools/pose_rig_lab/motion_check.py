"""모션 점검 of the v2 motions from the terminal and check_all.py: motion_check.js, the check the page's 「모션 점검」 button
runs (the studio and the Mac app), over many outfits. What it looks for and the limits: that file; docs/parts-v2.md.

usage: motion_check.py [--items top/top001 setup/setup016] [--shapes] [--page FILE]   (all the v2 outfits without --items)
"""
import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGE = Path(os.environ.get("AVATAR_RIG_PAGE") or ROOT / "catalog" / "rig_test" / "index.html")
LEVELS = {"fix": "꼭 고칠 것", "look": "눈으로 볼 것"}


def check(items, page=PAGE, shapes=False, motions=None):
    """Each outfit in every motion: yields (outfit, its findings); shapes: 모양이 튐 too, half a minute an outfit. One as it was
    when last checked (the key motion_check_run.js makes) is told from then; AVATAR_CHECK_CACHE=off keeps nothing.
    motions: these alone, and nothing kept."""
    sys.path.insert(0, str(ROOT / "pipeline"))
    from app_paths import data_path, page_script
    off, kept = bool(motions) or os.environ.get("AVATAR_CHECK_CACHE") == "off", {}
    file = lambda item: data_path("build", "motion_cache", f"{item.replace('/', '-')}{'-shapes' if shapes else ''}.json")  # noqa: E731
    for item in [] if off else items:
        try:
            kept[item] = json.loads(file(item).read_text())
        except (OSError, ValueError):
            pass
    p = subprocess.Popen([*page_script("motion_check_run.js"), str(page), json.dumps(items), "shapes" if shapes else "", json.dumps({i: k["key"] for i, k in kept.items()}), "", json.dumps(motions) if motions else ""], cwd=ROOT / "tools", stdout=subprocess.PIPE, text=True)
    for line in p.stdout:
        r = json.loads(line)
        if "found" in r and not off:
            path = file(r["item"])
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps(r, ensure_ascii=False))
            tmp.replace(path)
        yield r["item"], r["found"] if "found" in r else kept[r["item"]]["found"]
    if p.wait():
        raise RuntimeError("motion_check_run.js failed")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--items", nargs="+")
    ap.add_argument("--shapes", action="store_true")
    ap.add_argument("--page", type=Path, default=PAGE)
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    sys.path.insert(0, str(ROOT / "tools"))
    import check_all
    items, same = args.items or check_all.v2_outfits() + check_all.v2_setups(), {}
    with ThreadPoolExecutor(args.workers) as pool:
        for found in pool.map(lambda part: list(check(part, args.page.resolve(), args.shapes)), [p for i in range(args.workers) if (p := items[i::args.workers])]):
            for item, fs in found:
                for f in fs:
                    same.setdefault((f["level"], f["label"], f["kind"]), []).append((f["value"], item, f))
    for (level, label, _), at in sorted(same.items()):
        at.sort(key=lambda x: -x[0])  # (the worst first)
        print(f"[{LEVELS[level]}] {label} {at[0][2]['frame']}프레임: {at[0][2]['message']} ({len(at)}벌: {', '.join(x[1] for x in at[:6])}{' …' if len(at) > 6 else ''})")
    print(f"옷 {len(items)}벌, 꼭 고칠 것 {sum(k[0] == 'fix' for k in same)}, 눈으로 볼 것 {sum(k[0] == 'look' for k in same)}")


if __name__ == "__main__":
    main()
