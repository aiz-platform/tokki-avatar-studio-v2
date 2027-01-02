"""What is left to see to before a Mac app or an engine package is built: the items given to every Mac (catalog/made_items) not checked or with a
place to look at, the designer motions of this Mac in the release whose 출시 점검 is to be done again, and the engine's commits docs/engine-app-guide.md does
not tell of. It only says so, and stops nothing (app/build.sh runs it first; docs/missed.md is why).

usage: .venv/bin/python tools/left_to_do.py"""
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
ENGINE = ("engine/core/src", "engine/ffi", "engine/apple/AvatarEngine/Sources", "engine/android", "engine/web", "pipeline/engine_bundle.py",
          "tools/pose_rig_lab/v2_kit.js", "tools/pose_rig_lab/made", "tools/pose_rig_lab/part_overrides.json")


def items():
    """-> (how many are given, a line for each with something left)"""
    import outfit_drafts as od
    was = os.environ.get("AVATAR_OUTFIT_DRAFTS_DIR")
    os.environ["AVATAR_OUTFIT_DRAFTS_DIR"] = str(od.GIVEN)
    try:
        got = {d["key"]: d for d in od.saved()}
        keys = sorted(p.name for p in od.GIVEN.glob("*9??"))
    finally:
        if was is None:
            del os.environ["AVATAR_OUTFIT_DRAFTS_DIR"]
        else:
            os.environ["AVATAR_OUTFIT_DRAFTS_DIR"] = was
    out = []
    for key in keys:
        d = got.get(key)
        says = "읽을 수 없음" if not d else "점검 안 함" if d["state"] != "ready" else f"볼 곳 {d['count']}개" if d["count"] else ""
        if says:
            out.append(f"{d['name'] if d else key} ({key}): {says}")
    return len(keys), out


def motions():
    import motion_v2
    import release_gate
    made = motion_v2.released()
    page = ROOT / "catalog" / "rig_test" / "index.html"
    return len(made), [f"{m['label']}: 출시 점검을 다시 해야 함" for m in made if not release_gate.told(m, page)["passed"]]


def guide():
    """The engine's commits since the last one the app's guide covers."""
    last = re.search(r"^\| `[0-9a-f]+` \(`([0-9a-f]{40})`", (ROOT / "docs" / "engine-app-guide.md").read_text(), re.M)
    if not last:
        return ["docs/engine-app-guide.md에서 「반영한 마지막 커밋」을 찾지 못함"]
    done = subprocess.run(["git", "log", "--format=%h %s", f"{last[1]}..HEAD", "--", *ENGINE], cwd=ROOT, capture_output=True, text=True)
    return [line[:140] for line in done.stdout.splitlines()] if done.returncode == 0 else [f"커밋 {last[1][:8]}을(를) 이 저장소에서 찾지 못함"]


def main():
    (n, left), (m, late), untold = items(), motions(), guide()
    for name, count, lines in ((f"만든 아이템 {n}개 중 남은 것", len(left), left), (f"출시에 넣은 모션 {m}개 중 다시 점검할 것", len(late), late),
                               ("앱 안내 문서에 아직 없는 엔진 커밋", len(untold), untold)):
        print(f"{name}: {count}개", *(f"  - {line}" for line in lines), sep="\n")


if __name__ == "__main__":
    main()
