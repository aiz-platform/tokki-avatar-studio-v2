"""점검하기 and 전체 점검 of the motion maker (파츠 v2): a motion being made, seen in what is worn now and the outfits that stand
for all of them (대표 점검's, tools/pose_rig_lab/item_types.py), or in every outfit, shoe and sock, by 모션 점검's own code (motion_check.js), in Chromes of their own beside the studio's page.
What it looks at and what it does not: docs/parts-v2.md 「점검하기」."""
import json
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import ai_client
import motion_v2
from app_paths import ROOT, page_script

WORKERS = 3  # Chromes at once (six, as the whole check has, left the preview behind it little)
V2_LIST = ROOT / "catalog" / "rig_test" / "v2_items.json"  # (build.py: those the page has)


def converted():
    """Every item of 파츠 v2, as the check puts it on (a special item goes on as a one-piece outfit)."""
    return [i.replace("spitem/", "setup/") for i in json.loads(V2_LIST.read_text())]


def clean_request(body):
    """The POST's body -> {"motion", "whole": bool, "worn": "top/…+bottom/…" or ""}; ValueError (Korean) for no motion. What is
    worn is left out when the page of the check does not have it (an SVG just put up)."""
    body = body if isinstance(body, dict) else {}
    worn, known = body.get("worn"), {*converted(), "shoes/none"}
    parts = worn.split("+") if isinstance(worn, str) else []
    fits = len({p.split("/")[0] for p in parts}) == len(parts) and all(p in known for p in parts)
    return {"motion": motion_v2.clean_motion(body.get("motion"))[0], "whole": body.get("whole") is True, "worn": worn if parts and fits else ""}


def outfits(whole=False):
    """The tops, bottoms and one-piece outfits the motion is seen in; whole: every one, with the shoes and the socks."""
    if whole:
        return converted()
    sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
    try:
        import item_types
    finally:
        sys.path.pop(0)
    return item_types.representatives([i for i in json.loads(V2_LIST.read_text()) if i.split("/")[0] in ("top", "bottom", "setup")])


def check(asked, page, progress, stop):
    """The motion `asked` for (clean_request's) in what is worn and each of them, whole: 모양이 튐 looked for too -> [{"item", "fit": "skirt" | "long" | "", "found": [{"kind", "level", "frame",
    "value", "message"}]}] in their order. stop: a threading.Event; set, the Chromes end and ai_client.Stopped is raised."""
    items, got, errors = list(dict.fromkeys([*filter(None, [asked["worn"]]), *outfits(asked["whole"])])), {}, []
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp) / "motion.json"
        file.write_text(json.dumps(asked["motion"], ensure_ascii=False))
        procs = [subprocess.Popen([*page_script("motion_check_run.js"), str(page), json.dumps(part), "shapes" if asked["whole"] else "", "{}", str(file)], cwd=ROOT / "tools",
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
