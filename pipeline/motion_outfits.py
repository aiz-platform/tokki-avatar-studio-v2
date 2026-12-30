"""의상 대응 of the motion maker (파츠 v2): a motion being made, seen in the outfits that stand for all of them (대표 점검's,
tools/pose_rig_lab/item_types.py) by 모션 점검's own code (motion_check.js), in Chromes of their own beside the studio's page.
What it looks at and what it does not: docs/parts-v2.md 「의상 대응」."""
import json
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import ai_client
from app_paths import ROOT, page_script

WORKERS = 3  # Chromes at once (six, as the whole check has, left the preview behind it little)
V2_LIST = ROOT / "catalog" / "rig_test" / "v2_items.json"  # (build.py: those the page has)


def outfits():
    """The tops, bottoms and one-piece outfits the motion is seen in."""
    sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
    try:
        import item_types
    finally:
        sys.path.pop(0)
    return item_types.representatives([i for i in json.loads(V2_LIST.read_text()) if i.split("/")[0] in ("top", "bottom", "setup")])


def check(motion, page, progress, stop):
    """`motion` (clean_motion's) in each of them -> [{"item", "fit": "skirt" | "long" | "", "found": [{"kind", "level", "frame",
    "value", "message"}]}] in their order. stop: a threading.Event; set, the Chromes end and ai_client.Stopped is raised."""
    items, got, errors = outfits(), {}, []
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / "motion.json"
        file.write_text(json.dumps(motion, ensure_ascii=False))
        procs = [subprocess.Popen([*page_script("motion_check_run.js"), str(page), json.dumps(part), "", "{}", str(file)], cwd=ROOT / "tools",
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for n in range(WORKERS) if (part := items[n::WORKERS])]

        def read(proc):
            for line in proc.stdout:
                r = json.loads(line)
                got[r["item"]] = r
                progress(len(got), len(items), r["item"])

        def fail(proc):
            errors.append(proc.stderr.read())

        threads = [threading.Thread(target=f, args=(p,), daemon=True) for p in procs for f in (read, fail)]
        try:
            for t in threads:
                t.start()
            while any(t.is_alive() for t in threads):
                if stop.wait(0.1):
                    raise ai_client.Stopped("멈췄습니다")
            if any(p.wait() for p in procs) or len(got) < len(items):
                print("[의상 대응]", *(e[-2000:] for e in errors if e), file=sys.stderr, flush=True)  # (for the developer)
                raise RuntimeError("의상을 점검하지 못했습니다")
        finally:
            for p in procs:
                if p.poll() is None:
                    p.terminate()  # (puppeteer ends its Chrome with it)
            for p in procs:
                try:
                    p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
            for t in threads:
                t.join(timeout=5)
    return [got[i] for i in items]
