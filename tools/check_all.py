"""The studio's 점검 tab: every check at once, kept as a run to look through and compare with the last.

usage: .venv/bin/python tools/check_all.py [--groups move outline combo same diff] [--before HEAD] [--changed | --types | --quick] [--workers 4] [--progress-json]
  -> build/check_runs/<run id>/summary.json (+ images/): the issues found, each marked new (not in the last run
     that checked its group) or ignored (catalog/check_ignores.json: dismissed in the studio as no problem), and
     against the checklist (mark): the same case hidden in an earlier run, or once fixed (catalog/check_fixed.json)
     The same problem found again on other targets is listed once (fold): the others under it ("also").
     A run picked in the 점검 tab (보관) is copied to check_kept/<run id>/ (keep), to load after build/ is cleared.
       .venv/bin/python tools/check_all.py --checklist   # docs/check-checklist.md from the two, nothing checked

groups (of the outfits converted to parts v2, as the 리깅 테스트 page draws them)
  move     every motion of v2 in each outfit (tools/pose_rig_lab/motion_check.py: the 모션 tab's 모션 점검)
  outline  the outfits worn as parts v2 x the 리깅 테스트 poses (tools/pose_rig_lab/outline_check.py: kinks,
           steps, gaps, specks and curves drawn as polygons in the outline, as a person tracing it with a pen finds
           them; and at rest a paint of the asset the outfit lost much of, 무늬 빠짐)
  combo    (조합) every top and every pair of shoes worn with every bottom in those poses, where the two meet, and
           every one-piece outfit worn whole
           (tools/pose_rig_lab/combo_check.py: the backdrop through the waist or over a shoe, slivers of a garment past the other)
  same     (확인된 그림) the same outfits (and the one-piece ones) and poses against the pictures of them looked at and kept (check_base/, git
           ignores it; approve): whatever changed since, in any way. One with none kept is listed too, never passed by itself
  diff     (모션 전후 비교; only when asked for) the v2 motions as the page drew them in a commit (--before) and as it does now: each that
           differs, a fault or not, with its worst frame before and after (tools/pose_rig_lab/motion_compare.py)
--quick: a few outfits of the outlines and combinations (QUICK_*); every outfit's motions but 모양이 튐.
--changed (바뀐 것만 점검): a motion made or changed since it was last looked at, on every outfit, and an outfit made or changed, in every
           motion (looked; the drawing's rules changed: everything). What is new and still open is looked at again the next time.
Where Rust is (a developer's Mac: engine_check.here), the outlines and 모양이 튐 are looked for by the engine in every frame of every
motion (run_engine) instead of in the poses alone.
"""
import argparse
import base64
import hashlib
import json
import math
import os
import re
import shutil
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for _p in (ROOT / "pipeline", ROOT / "tools"):  # (the workers import this file again: they need them too)
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))
import catalog_store  # noqa: E402
from app_paths import data_path, in_app_data, leave_with_parent  # noqa: E402

# env: a separate folder (tests); else the version in use keeps its own (a plain folder: where they were before)
RUNS = Path(os.environ.get("AVATAR_CHECK_RUNS") or catalog_store.work_path("check_runs", data_path("build", "check_runs")))
KEPT = Path(os.environ.get("AVATAR_CHECK_KEPT")  # the runs picked to keep (the 점검 tab's 보관)
            or catalog_store.work_path("check_kept", data_path("check_kept")))
BASE = Path(os.environ.get("AVATAR_CHECK_BASE") or data_path("check_base"))  # the v2 outfits' pictures kept as right (approve)
KEYS = RUNS.parent / f"{RUNS.name}_keys.json"  # what each group last looked at (looked)
IGNORES = Path(os.environ.get("AVATAR_CHECK_IGNORES") or data_path("catalog", "check_ignores.json"))
FIXED = Path(os.environ.get("AVATAR_CHECK_FIXED") or ROOT / "catalog" / "check_fixed.json")  # written as they are fixed
CHECKLIST = Path(os.environ.get("AVATAR_CHECKLIST") or ROOT / "docs" / "check-checklist.md")  # made from the two
GROUPS = {"move": "모션 v2", "outline": "외곽선", "combo": "조합", "same": "확인된 그림", "diff": "모션 전후 비교"}  # (run in this order)
USUAL = [g for g in GROUPS if g != "diff"]  # (diff: what a change did, no fault: asked for)
OUTLINE_KINDS = {"꺾임": "kink", "턱": "step", "틈": "gap", "조각": "speck", "각진 곡선": "facet", "끊김": "apart", "맨살 선": "seam", "안쪽 꺾임": "inner", "무늬 빠짐": "lost", "없던 띠": "added", "피부 비침": "skin", "맨다리 틈": "legslit"}  # (outline_check's)
ALL_KINDS = {"pop": "깜빡임", "jump": "급변", "rest": "시작·끝 자세",
             "waist_gap": "허리 틈", "shoe_gap": "신발 틈", "top_out": "상의 조각", "bottom_out": "하의 조각", "shoe_out": "신발 조각", "skin_out": "살 조각", "belly_out": "배 위 하의", "arm_out": "팔 비침", "side_step": "옆선 턱",
             "speed": "관절이 튐", "swap": "앞뒤가 튐", "hand": "숨은 손이 보임", "foot": "발이 들뜸", "ankle": "발목 길이가 바뀜", "shape": "모양이 튐", "clasp": "두 손이 겹침", "hat": "손이 모자 뒤로 감", "fxmany": "효과를 앱에서 못 그림", "fxhid": "효과가 안 보임",  # (motion_check.js's; its "rest" as above)
             "hat_wide": "모자가 기준보다 넓음", "hat_low": "모자가 팔꿈치를 가림",  # (hat_check.py's)
             "changed": "기준과 다름", "nobase": "기준 없음", "redrawn": "전과 다름", **{k: v for v, k in OUTLINE_KINDS.items()}}  # (as the 점검 tab names them)
OUTLINE_SAME = 2.0  # lab units (the asset's 200 x 280): an outfit's finding this near another pose's is the same one
OUTLINE_CELL = 2.0  # lab: where an outline finding is, in cells this big (a fix may move it a little)
GROWN = 1.5  # an outline's finding in a motion this much bigger than it was is new again
OUTLINE_SHOT = 10.0  # lab each way of a finding: its picture
QUICK_OUTLINE = ["top/top001", "bottom/bottom001"]
QUICK_COMBO = ["top/top009", "top/top028", "shoes/shoes003"]  # a wide top, a short one, a boot: what the rules were made on
COMBO_SAME = 5.0  # lab: a combination's finding this near another's in the same pose is the same one
SAME_SCALE = 8  # px per lab unit the kept pictures are drawn at
SAME_DIFF = 8  # how far (0-255, any channel) a pixel changed is (a line 15% black on dark cloth: 11)
SAME_THIN = 2  # px: a change thinner than this (0.25 lab) is an edge's soft pixels, a shift nobody sees


def fingerprint(issue):
    """What makes an issue the same one in the next run (its frame in steps of 5, an outline's place in cells of
    OUTLINE_CELL: a fix may move it a little)."""
    frame, at = issue.get("frame"), issue.get("at")
    place = "" if frame is None else frame // 5
    if at is not None and not _in_motion(issue):  # (an outline's in a motion: that motion's, wherever it is worst)
        place = f"{int(at[0] // OUTLINE_CELL)},{int(at[1] // OUTLINE_CELL)}"
    elif at is not None:
        place = ""
    return "|".join(str(x) for x in (issue["group"], issue["target"], _motion(issue), issue["kind"], place))


def _in_motion(issue):
    """Is it an outline's finding in a motion (run_engine)?"""
    return issue["group"] == "outline" and issue.get("mode") == "move"


def _motion(issue):
    """The motion an issue is in, or the pose (the outline's)."""
    return issue.get("motion") or issue.get("pose") or ""


def case_of(issue):
    """The case an issue is, whatever its frame: the same group, target, motion (or pose) and kind (a hidden or fixed
    case coming back is the same one even when a later change moved its frame)."""
    return "|".join(str(x) for x in (issue["group"], issue["target"], _motion(issue), issue["kind"]))


def _same(a, b):
    """Is b the problem a is, found on another target?"""
    if (a["group"], a["kind"]) != (b["group"], b["kind"]):
        return False
    if a["group"] == "move":  # one motion's, whatever is worn
        return a["motion"] == b["motion"] and (a["kind"] != "shape" or math.dist(a["at"], b["at"]) <= COMBO_SAME)  # (shape: the outfit's)
    if a["group"] == "same":  # one outfit's, in all its poses: looked at and kept together
        return a["target"] == b["target"]
    if a["group"] == "combo":  # one place of a pose, whatever is worn: a rule of the page's draws them all
        return a["pose"] == b["pose"] and a["target"][:3] == b["target"][:3] and math.dist(a["at"], b["at"]) <= COMBO_SAME
    if _in_motion(a) or _in_motion(b):  # one outfit's in all its motions; a new one apart from those known
        return _in_motion(a) and _in_motion(b) and a["target"] == b["target"] and a.get("new") == b.get("new")
    if a["group"] == "outline":  # one outfit's, at the same place in other poses
        return a["target"] == b["target"] and math.dist(a["at"], b["at"]) <= OUTLINE_SAME
    return False  # (a kept run's of parts v1)


# a finding's measure in its words (outline_message, combo_check's), and what of it is 1: what shows at a glance, to put the
# big ones first. Below 1 the kinds of SMALL are 「작은 것」
MEASURE = {"kink": (r"([\d.]+) 벗어", 0.3), "inner": (r"([\d.]+) 벗어", 0.3), "gap": (r"넓이 ([\d.]+)", 0.1), "speck": (r"넓이 ([\d.]+)", 0.1),
           "step": (r"둘이 ([\d.]+)", 0.8), "facet": (r"점 (\d+)개", 5), "skin": (r"길이 ([\d.]+)", 5), "added": (r"길이 ([\d.]+)", 5), "legslit": (r"길이 ([\d.]+)", 1.5)}
SMALL = ("kink", "inner", "gap", "speck")


def size_of(issue):
    """How big a finding is beside what shows at a glance (1); 1 where nothing is measured."""
    at, one = MEASURE.get(issue["kind"], (r"폭 ([\d.]+)", 0.75))
    got = re.search(at, issue.get("message", ""))
    return round(float(got[1]) / one, 3) if got else 1.0


def level_of(issue):
    """"fix" 꼭 고칠 것 · "look" 눈으로 볼 것 · "small" 작은 것 · "base" no picture kept to compare with: no problem.
    The motions' own say theirs (motion_check.js); one that was fixed and is back is to be fixed again."""
    if issue["kind"] == "nobase":
        return "base"
    if issue["group"] == "outline" and issue["kind"] in SMALL and issue["size"] < 1:
        return "small"
    return "fix" if issue.get("fixedBefore") else issue["level"] if issue["group"] in ("move", "diff") and issue.get("level") else "look"


def members(issue):
    """An issue and the ones folded under it."""
    return [issue, *issue.get("also", [])]


def fold(issues):
    """The issues with each problem once: the same one on other targets (_same) goes under the first by target
    ("also": the others as they were), where the first of them stood. Folded already: the same list."""
    groups, near = [], {}  # (near: those an issue can be one of, _same's first conditions: thousands of outlines)
    for issue in (m for i in issues for m in members(i)):
        issue = {k: v for k, v in issue.items() if k != "also"}
        mine = near.setdefault((issue["group"], issue["kind"], issue["target"] if issue["group"] in ("outline", "same") else None), [])
        for group in mine:
            if _same(group[0], issue):
                group.append(issue)
                break
        else:
            groups.append([issue])
            mine.append(groups[-1])
    out = []
    for group in groups:
        first, *rest = sorted(group, key=lambda i: (i["target"], -size_of(i) if _in_motion(i) else i.get("frame") or 0))  # (the same one each run; in a motion, the worst)
        if rest:
            first["also"] = rest
            if all("new" in m for m in group):
                first["new"] = all(m["new"] for m in group)
        out.append(first)
    return out


def tally(summary):
    """Each group's open issues and new ones counted, as its issues are now (folded, marked)."""
    for g, info in summary.get("groups", {}).items():
        mine = [i for i in summary["issues"] if i["group"] == g and not i.get("ignored") and i["kind"] != "nobase"]  # (no picture kept yet: nothing wrong)
        info.update(issues=len(mine), new=sum(1 for i in mine if i.get("new")))
    return summary


def load_ignores():
    path = IGNORES if IGNORES.exists() or not in_app_data() else ROOT / "catalog" / "check_ignores.json"  # (the app starts from git's)
    return json.loads(path.read_text()) if path.exists() else {}


def load_fixed():
    return json.loads(FIXED.read_text())["fixed"] if FIXED.exists() else []


def mark(issues, run_id, ignores=None, fixed=None):
    """Each issue against the checklist: "ignored" when hidden in this run (an entry of before the runs were
    recorded: in any), "hiddenBefore" {at, note} when the same case was hidden in an earlier run (shown again, with
    it: the studio lists it among the open ones), "fixedBefore" {date, what, fix} when it is a case once fixed."""
    ignores = load_ignores() if ignores is None else ignores
    fixed = load_fixed() if fixed is None else fixed
    hidden = {}
    for fid, entry in ignores.items():
        for case in entry.get("cases") or [entry.get("case") or fid.rsplit("|", 1)[0]]:
            hidden.setdefault(case, entry)
    fixed_cases = {case: f for f in fixed for case in f["cases"]}
    for issue in issues:
        entry = ignores.get(issue["id"])
        issue["ignored"] = bool(issue.get("approved")) or (bool(entry) and entry.get("run") in (None, run_id))
        cases = [case_of(m) for m in members(issue)]  # (one folded: any of its targets' cases)
        before = None if issue["ignored"] else next((hidden[c] for c in cases if c in hidden), None)
        issue["hiddenBefore"] = {"at": before["at"], "note": before.get("note", "")} if before else None
        was = next((fixed_cases[c] for c in cases if c in fixed_cases), None)
        issue["fixedBefore"] = {k: was[k] for k in ("date", "what", "fix")} if was else None
        issue["size"] = size_of(issue)
        issue["level"] = level_of(issue)
    return issues


def write_checklist():
    """docs/check-checklist.md: the cases once fixed (catalog/check_fixed.json) and the ones hidden as no problem
    (catalog/check_ignores.json), what to keep from coming back. A document of the repository's: not in the app."""
    if in_app_data() and "AVATAR_CHECKLIST" not in os.environ:
        return
    cell = lambda s: str(s or "").replace("|", "/").replace("\n", " ")  # noqa: E731
    from motion_names import LABELS  # (kind, Korean label) per motion
    motion = lambda m: LABELS.get(m, ("", m))[1] if m else ""  # noqa: E731

    def case_text(case):  # "outline|top/top003|베이직|kink" -> 외곽선 · top/top003 · 베이직 · 꺾임
        group, target, name, kind = case.split("|")[:4]
        return " · ".join(x for x in (GROUPS.get(group, group), target, motion(name), ALL_KINDS.get(kind, kind)) if x)
    lines = ["# 점검 체크리스트", "",
             "점검 탭에서 나온 문제 중 고친 것과 문제 아님으로 숨긴 것. 다시 나오지 않게 주의할 항목이다.",
             "이 문서는 `tools/check_all.py --checklist`가 만든다(숨기기를 누를 때와 점검이 끝날 때도). 직접 고치지 않는다:",
             "고친 문제는 `catalog/check_fixed.json`에, 숨긴 것은 스튜디오 점검 탭의 **문제 아님 (숨기기)**로 남긴다.",
             "", "## 고친 문제", "",
             "같은 경우(묶음·대상·모션·문제 종류)가 다시 나오면 점검 결과 맨 위에 **전에 고친 문제가 다시 생김**으로 나온다.", "",
             "| 고친 날 | 경우 | 무엇이 | 원인 | 고친 곳 | 다시 안 생기게 |", "|---|---|---|---|---|---|"]
    for f in sorted(load_fixed(), key=lambda f: f["date"], reverse=True):
        cases = "<br>".join(cell(case_text(c)) for c in f["cases"])
        lines.append(f"| {f['date']} | {cases} | {cell(f['what'])} | {cell(f['cause'])} | {cell(f['fix'])} | {cell(f['guard'])} |")
    lines += ["", "## 문제 아님으로 숨긴 것", "",
              "같은 경우가 다시 나오면 점검 결과의 「볼 것」 맨 아래에 **이전에 숨김**으로 나온다.", "",
              "| 숨긴 날 | 묶음 | 대상 | 모션 | 문제 | 내용 | 이유 |", "|---|---|---|---|---|---|---|"]
    rows = sorted(load_ignores().items(), key=lambda kv: kv[1].get("at", 0), reverse=True)
    for fid, e in rows:
        group, target, name, kind = (e.get("case") or fid.rsplit("|", 1)[0]).split("|")[:4]
        day = time.strftime("%Y-%m-%d", time.localtime(e.get("at", 0)))
        lines.append(f"| {day} | {cell(GROUPS.get(group, group))} | {cell(target)} | {cell(motion(name))} | "
                     f"{cell(ALL_KINDS.get(kind, kind))} | {cell(e.get('message'))} | {cell(e.get('note'))} |")
    CHECKLIST.parent.mkdir(parents=True, exist_ok=True)
    CHECKLIST.write_text("\n".join(lines) + "\n")


def save_ignores(ignores):
    IGNORES.parent.mkdir(parents=True, exist_ok=True)
    tmp = IGNORES.with_suffix(".tmp")
    tmp.write_text(json.dumps(ignores, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    tmp.replace(IGNORES)


def run_dir(run_id):
    """A run's folder: among the runs, else among the kept ones (None: in neither)."""
    for folder in (RUNS / run_id, KEPT / run_id):
        if (folder / "summary.json").exists():
            return folder
    return None


def kept_info(run_id):
    """{"name", "at"} of a run kept (None: not kept)."""
    path = KEPT / run_id / "kept.json"
    try:
        return json.loads(path.read_text()) if (KEPT / run_id / "summary.json").exists() else None
    except (OSError, ValueError):
        return {"name": "", "at": 0}


def keep(run_id, name=""):
    """A run copied to the kept ones (its summary and pictures as they are, with the name it is given in kept.json):
    there after build/ is cleared. One kept already: named again."""
    target = KEPT / run_id
    if not (target / "summary.json").exists():
        source = RUNS / run_id
        if not (source / "summary.json").exists():
            raise ValueError(f"no such run: {run_id}")
        tmp = KEPT / f".{run_id}.tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.copytree(source, tmp)
        shutil.rmtree(target, ignore_errors=True)
        tmp.replace(target)
    info = {"name": str(name or "").strip()[:60], "at": int(time.time())}
    (target / "kept.json").write_text(json.dumps(info, ensure_ascii=False) + "\n")
    return info


def unkeep(run_id):
    """A kept run's copy removed (the run itself stays while build/check_runs has it)."""
    if not (KEPT / run_id / "summary.json").exists():
        raise ValueError(f"not kept: {run_id}")
    shutil.rmtree(KEPT / run_id)


def unkeep_all():
    """Every kept run's copy removed (the 점검 tab's 전체삭제): how many."""
    kept = [p.parent for p in KEPT.glob("*/summary.json")]
    for folder in kept:
        shutil.rmtree(folder)
    return len(kept)


def _engine():
    """tools/pose_rig_lab/engine_check.py can look for the outlines here (AVATAR_CHECK_ENGINE=off: as where it cannot)."""
    if str(ROOT / "tools" / "pose_rig_lab") not in sys.path:
        sys.path.append(str(ROOT / "tools" / "pose_rig_lab"))
    import engine_check
    return os.environ.get("AVATAR_CHECK_ENGINE") != "off" and engine_check.here()


def last_looked():
    try:
        return json.loads(KEYS.read_text())
    except (OSError, ValueError):
        return {}


def changed_since(keys, was):
    """(the outfits, the motions) whose key is not the one a group last looked at; a group with none: all of it."""
    return [i for i, k in keys["outfits"].items() if was.get("outfits", {}).get(i) != k], [m for m, k in keys["motions"].items() if was.get("motions", {}).get(m) != k]


def looked(run, keys):
    """What the run's groups have now looked at, kept for the next --changed: but for what is new and open still (it is told again
    until it is mended, hidden or in a full run), and a group that failed. "shape": 모양이 튐, which the outlines' check finds and the
    motions' group tells (run_engine): looked at only where both are checked."""
    every, groups = last_looked(), [g for g in run.summary["groups"] if g != "diff"]
    for g in [*groups, *(["shape"] if run.engine and {"move", "outline"} <= {*groups} else [])]:
        if any(f["group"] == ("outline" if g == "shape" else g) for f in run.summary["failed"]):
            continue
        mine = lambda i: i["group"] == "move" and i["kind"] == "shape" if g == "shape" else i["group"] == g  # noqa: B023, E731
        again = [m for i in run.summary["issues"] if mine(i) and i.get("new") and not i.get("ignored") and i["level"] in ("fix", "look") for m in members(i)]
        motions = {m["motion"] for m in again if m.get("motion")}
        outfits = {t for m in again if not m.get("motion") for t in m.get("items") or [m["target"]]}
        every[g] = {"outfits": {i: k for i, k in keys["outfits"].items() if i not in outfits}, "motions": {n: k for n, k in keys["motions"].items() if n not in motions}}
    KEYS.parent.mkdir(parents=True, exist_ok=True)
    tmp = KEYS.with_suffix(".tmp")
    tmp.write_text(json.dumps(every, ensure_ascii=False))
    tmp.replace(KEYS)


class Run:
    """A run being made: its folder, its issues, and its pictures written as files."""

    def __init__(self, groups, quick, items=None, types=False, changed=False):  # items: only these v2 outfits; types: the ones standing for the rest
        self.id = time.strftime("%Y%m%d-%H%M%S")
        self.dir = RUNS / self.id
        (self.dir / "images").mkdir(parents=True, exist_ok=True)
        self.summary = {"id": self.id, "started": time.time(), "quick": quick, **({"items": items} if items else {}), **({"types": True} if types else {}), **({"changed": {}} if changed else {}), "groups": {}, "issues": [], "failed": []}
        self.groups, self.items, self.engine = groups, items, _engine()  # (items: what the group going looks at; None: all)
        self.only = {}  # {outfit: the motions alone it is looked at in} (--changed: run.items whole, these in the motions changed)
        self.asked = None  # engine_check.asked, once read
        self.summary["engine"] = self.engine

    def add(self, issue, image=None):
        """image: a PNG data URL or base64."""
        if image:
            name = f"images/{sum(len(members(i)) for i in self.summary['issues'])}.png"
            (self.dir / name).write_bytes(base64.b64decode(image.split(",", 1)[-1]))
            issue["image"] = name
        issue["id"] = fingerprint(issue)
        self.summary["issues"].append(issue)

    def save(self, final=False):
        """Fold the same problems into one, mark each issue new / ignored against the last finished run checking its
        group, and write the summary: after each group (the 점검 tab shows a run's groups as they finish), then once more when all are done."""
        last = {}
        for path in sorted(RUNS.glob("*/summary.json"), reverse=True):
            if path.parent.name == self.id:
                continue
            old = json.loads(path.read_text())
            if not old.get("finished") or old.get("items") or "changed" in old or any(old.get(k) and not self.summary.get(k) for k in ("types", "quick")):
                continue  # (a run still going, or stopped; or of a few outfits or poses only: --items, --types, --quick, --changed)
            for g in old.get("groups", {}):
                if g == "diff":
                    continue  # (new beside a commit, not beside the last run)
                if g == "outline" and bool(old.get("engine")) != self.engine:
                    continue  # (looked for another way: every one of them would be new)
                last.setdefault(g, {m["id"]: size_of(m) for i in old["issues"] if i["group"] == g for m in members(i)})
        for issue in (m for i in self.summary["issues"] for m in members(i)):
            seen = last.get(issue["group"])  # (in a motion, one grown half as big again too: its id has no place)
            issue["new"] = seen is not None and (issue["id"] not in seen or (_in_motion(issue) and size_of(issue) > GROWN * seen[issue["id"]]))
        self.summary["issues"] = fold(self.summary["issues"])
        mark(self.summary["issues"], self.id)  # (ignored, hidden before, fixed before)
        tally(self.summary)
        self.summary["finished"] = time.time() if final else None
        tmp = self.dir / "summary.json.tmp"
        tmp.write_text(json.dumps(self.summary, ensure_ascii=False, indent=1))
        tmp.replace(self.dir / "summary.json")
        return self.summary

    def finish(self):
        summary = self.save(final=True)
        write_checklist()  # (the checklist kept as it is after each run)
        return summary


def v2_outfits():
    """The outfits worn as parts v2 (the 리깅 테스트's, tools/pose_rig_lab/build.py V2_ITEMS)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("rig_test_build", ROOT / "tools" / "pose_rig_lab" / "build.py")
    mod = importlib.util.module_from_spec(spec)
    path = list(sys.path)
    spec.loader.exec_module(mod)
    sys.path[:] = path  # (it puts its folder first: its modules are not to be read for the pipeline's)
    return list(mod.V2_ITEMS)


def v2_setups():
    """The one-piece outfits worn as parts v2, whole (조합, 확인된 그림). Not in 외곽선 (--items setup/setup045 does
    one): 3 to 5 minutes an outfit, and nearly all it finds is corners the outfit is drawn with (2026-12-25)."""
    return sorted(f"setup/{f.stem}" for f in (ROOT / "tools" / "pose_rig_lab" / "setups_v2").glob("*.svg"))


def outline_message(f):
    """A finding of outline_check in words (lengths in the asset's units)."""
    return {"꺾임": lambda: f"선이 {f.get('deg')}° 꺾임 (매끄러운 선에서 {f.get('off')} 벗어남)",
            "각진 곡선": lambda: f"곡선이 꺾인 점 {f.get('corners')}개로 그려짐" + (f" ({f['deg'][0]}~{f['deg'][1]}°)" if f.get("deg") else ""),
            "턱": lambda: f"꺾인 점 둘이 {f.get('length')} 사이로 붙어 턱이나 혹이 됨",
            "틈": lambda: f"조각 사이로 바탕이 보임 (넓이 {f.get('area')})",
            "조각": lambda: f"옷에서 떨어진 작은 조각 (넓이 {f.get('area')})",
            "끊김": lambda: (f"팔 가운데로 바탕이 보임 (길이 {f.get('length')})" if "length" in f else
                             f"몸에서 떨어져 보이는 부분 (넓이 {f.get('area')}" + (f", {f['gap']} 떨어짐)" if "gap" in f else ")")),
            "맨살 선": lambda: "맨살 위에 그림에 없는 선이 보임",
            "맨다리 틈": lambda: f"맨다리에 바탕이 비치는 가는 틈 (길이 {f.get('length')})",
            "피부 비침": lambda: f"옷 밑 몸 피부가 옷 가장자리로 가늘게 보임 (길이 {f.get('length')})",
            "안쪽 꺾임": lambda: f"옷 안쪽 선이 {f.get('deg')}° 꺾임 (베이직에는 없는 꺾임, {f.get('off')} 벗어남)",
            "무늬 빠짐": lambda: (f"원본의 {f.get('colour')} 무늬가 기본 대기에서 줄어듦 "
                                  f"(원본 {f['share'][0]:.1%} → v2 {f['share'][1]:.1%})"),
            "없던 띠": lambda: f"원본에 없는 가는 {f.get('colour')} 띠가 기본 대기에서 보임 (길이 {f.get('length')}{f", {f['count']}곳" if f.get('count', 1) > 1 else ''})"}[f["kind"]]()


def _kept(group, item, pose, told):
    """(what a group found on a pose of an outfit when it was drawn the very same, or None; how to keep what it finds now).
    AVATAR_CHECK_CACHE=off keeps nothing."""
    if os.environ.get("AVATAR_CHECK_CACHE") == "off":
        return None, lambda found: None
    import outline_check as oc
    # (the clips' names are counted over the page's life)
    names, told = {}, json.dumps(told, sort_keys=True)
    told = re.sub(r"\bv2-[a-z-]+-\d+", lambda m: names.setdefault(m[0], f"v2-{len(names)}"), told)
    code = b"".join(Path(p).read_bytes() for p in (__file__, oc.__file__)) + "".join(version(p) for p in ("resvg_py", "opencv-python-headless", "numpy", "scipy")).encode()
    key, path = hashlib.sha1(code + told.encode()).hexdigest(), data_path("build", f"{group}_cache", _picture_name(item, pose)).with_suffix(".json")
    try:
        kept = json.loads(path.read_text())
    except (OSError, ValueError):
        kept = {}

    def keep(found):
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps({"key": key, "found": found}, ensure_ascii=False))
        tmp.replace(path)
    return kept.get("found") if kept.get("key") == key else None, keep


def _outline_job(item, part=0, of=1):
    """An outfit in the poses of the 리깅 테스트 page (every `of`th of them, from `part`): its findings, each with a picture round it (PNG, base64)."""
    sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
    import cv2
    import outline_check as oc
    every = []
    poses = oc.poses_of(oc.DEFAULT_PAGE, item)
    for n, (pose, figs) in list(enumerate(poses.items()))[part::of]:
        kept, keep = _kept("outline", item, pose, [figs, poses.get(oc.REST_POSE), oc.original_mask(item) if pose == oc.REST_POSE else None])
        if kept is not None:
            every += [{**f, "n": n} for f in kept]
            continue
        checked, found = oc.check_pose(figs, poses.get(oc.REST_POSE), item.startswith("bottom/")), []
        if checked is None:
            continue
        res, box = checked
        if pose == oc.REST_POSE:  # (무늬 빠짐: at rest, shown with the pose the outfit is drawn in)
            res["found"] += oc.item_pattern_lost(item, poses)
        svg = oc.overlay_svg(figs["drawn"], res, box)
        for f in res["found"]:
            x, y = f["at"]
            r = OUTLINE_SHOT
            here = f'<circle cx="{x}" cy="{y}" r="2.4" fill="none" stroke="#ff00c8" stroke-width="0.4"/>'
            down = f["kind"] == "없던 띠" and oc.DOWN_POSE in poses
            png = cv2.imencode(".png", oc.render_color((poses[oc.DOWN_POSE]["drawn"] if down else svg) + here, (x - r, y - r, 2 * r, 2 * r), 12))[1]
            found.append({"pose": oc.DOWN_POSE if down else pose, "finding": f,
                          "image": base64.b64encode(png.tobytes()).decode()})
        keep(found)
        every += [{**f, "n": n} for f in found]
    return every


def standing(items, shapes=False):
    """The outfits that stand for all of them (대표 점검: tools/pose_rig_lab/item_types.py)."""
    if str(ROOT / "tools" / "pose_rig_lab") not in sys.path:
        sys.path.append(str(ROOT / "tools" / "pose_rig_lab"))
    import item_types
    return item_types.representatives(items, shapes)


def engine_finding(f):
    """A finding of engine_check.py (check.rs Found) as outline_message reads one."""
    size, off = f["size"], f.get("off")
    return {"kind": f["kind"], **{"꺾임": {"deg": round(size, 1), "off": round(off or 0, 3)}, "안쪽 꺾임": {"deg": round(size, 1), "off": round(off or 0, 3)},
            "각진 곡선": {"corners": round(size)}, "턱": {"length": round(size, 2)}, "틈": {"area": round(size, 2)}, "조각": {"area": round(size, 2)},
            "끊김": {"length": round(size, 2)} if off is None else {"area": round(size, 2)}}.get(f["kind"], {"length": round(size, 2)})}


def _engine_picture(markups, at):
    """The place circled in the figure (a jump's: the frame before beside it): a PNG, base64."""
    sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
    import cv2
    import numpy as np
    import outline_check as oc
    (x, y), r = at, OUTLINE_SHOT
    here = f'<circle cx="{x}" cy="{y}" r="2.4" fill="none" stroke="#ff00c8" stroke-width="0.4"/>'
    return base64.b64encode(cv2.imencode(".png", np.hstack([oc.render_color(m + here, (x - r, y - r, 2 * r, 2 * r), 12) for m in markups]))[1].tobytes()).decode()


def _lost_job(item, own):
    sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
    import outline_check as oc
    return oc.item_pattern_lost(item, {oc.REST_POSE: {"restOwn": own}})


def run_engine(run, quick, workers, progress):
    """옷 외곽선 by the engine (engine_check.py): every outfit, the one-piece ones too, in the poses and in every frame of every motion
    (--quick: the poses alone); and 모양이 튐, told in the motions' group where that is checked. 무늬 빠짐 is read off the asset as before."""
    import engine_check as ec
    import outline_check as oc
    what = run.asked or ec.asked()
    wanted = run.items if run.items is not None else [o["id"] for o in what["outfits"]]
    wanted = set(standing(wanted) if run.summary.get("types") else wanted)
    only = {i: m for i, m in run.only.items() if i not in wanted}
    todo = [o for o in what["outfits"] if o["id"] in wanted or o["id"] in only]
    if not todo:
        return 0
    asked = {**what, "outfits": [{k: v for k, v in o.items() if k != "own"} for o in todo]}
    progress(0, len(todo), f"외곽선: 옷 {len(todo)}벌 × 포즈" + ("" if quick else "와 모션의 모든 프레임"))
    found = ec.look(asked, threads=workers, only=only, still=quick, step=lambda n: progress(n - 1, len(todo), f"외곽선 {todo[n - 1]['id']}"))["found"]
    issues, small = [], 0
    for f in found:
        if f.get("kept") or (f["kind"] == "튐" and "move" not in run.groups):
            continue
        at = [round(v, 3) for v in f["at"]]
        if f["kind"] == "튐":
            width = round(f["size"], 1)
            issues.append({"group": "move", "target": f["id"], "kind": "shape", "mode": "move", "motion": f["motion"], "label": what["names"][f["motion"]], "frame": f["frame"],
                           "level": "fix" if width >= 5 else "look", "value": width, "at": at, "message": f"옷의 모양이 한 프레임에 폭 {width}만큼 바뀝니다"})
            continue
        issue = {"group": "outline", "target": f["id"], "kind": OUTLINE_KINDS[f["kind"]], "at": at, "message": outline_message(engine_finding(f))}
        if f.get("pose"):
            issues.append({**issue, "mode": "pose", "pose": f["pose"]})
        elif f["kind"] == "턱" or (issue["kind"] in SMALL and size_of(issue) < 1):
            small += 1  # (in a motion only what shows: a step is two kinks, told as they are)
        else:
            issues.append({**issue, "mode": "move", "motion": f["motion"], "label": what["names"][f["motion"]], "frame": f["frame"], "times": f["times"]})
    run.summary["small"] = small
    with ProcessPoolExecutor(workers) as pool:
        lost = {o["id"]: pool.submit(_lost_job, o["id"], o["own"]) for o in todo if o["id"] in wanted}
        for item, job in lost.items():
            try:
                issues += [{"group": "outline", "target": item, "kind": OUTLINE_KINDS[f["kind"]], "mode": "pose", "pose": oc.DOWN_POSE if f["kind"] == "없던 띠" else oc.REST_POSE, "at": f["at"], "message": outline_message(f)} for f in job.result()]
            except Exception as e:  # noqa: BLE001
                run.summary["failed"].append({"group": "outline", "target": item, "error": str(e)[:300]})
        # a picture for each problem once: the one fold shows
        shown = fold([dict(i, n=n) for n, i in enumerate(issues)])
        progress(len(todo) - 1, len(todo), f"외곽선: 그림 {len(shown)}장")
        places = []
        for s in shown:
            at = {"motion": s["motion"], "frame": s["frame"]} if s.get("motion") else {"pose": s["pose"]}
            places.append([{"id": s["target"], **at, **({"frame": max(0, s["frame"] - back)} if back else {})} for back in ((1, 0) if s["kind"] == "shape" else (0,))])
        marks = iter(ec.drawn([p for pair in places for p in pair]))
        shots = {s["n"]: pool.submit(_engine_picture, [next(marks) for _ in pair], s["at"]) for s, pair in zip(shown, places)}
        images = {n: job.result() for n, job in shots.items()}
    for n, issue in enumerate(issues):
        run.add(issue, images.get(n))
    return len(todo)


def run_outline(run, quick, workers, progress):
    if run.engine:
        return run_engine(run, quick, workers, progress)
    todo = run.summary.get("items") or (QUICK_OUTLINE if quick else v2_outfits())
    todo = standing(todo) if run.summary.get("types") else todo
    done, of = 0, -(-workers // len(todo))  # (a few outfits: their poses apart, so that all the workers have some)
    progress(0, len(todo), f"외곽선: v2 옷 {len(todo)}벌 × 리깅 테스트 포즈")
    parts = {item: [] for item in todo}
    with ProcessPoolExecutor(workers) as pool:
        jobs = {pool.submit(_outline_job, item, part, of): item for item in todo for part in range(of)}
        for job in as_completed(jobs):
            item = jobs[job]
            done += 1
            progress(done // of, len(todo), f"외곽선 {item}")
            try:
                parts[item].append(job.result())
            except Exception as e:  # noqa: BLE001
                run.summary["failed"].append({"group": "outline", "target": item, "error": str(e)[:300]})
                continue
            if len(parts[item]) < of:
                continue
            for x in sorted(sum(parts[item], []), key=lambda x: x["n"]):  # (in the poses' order: the first is the one shown)
                f = x["finding"]
                run.add({"group": "outline", "target": item, "kind": OUTLINE_KINDS[f["kind"]], "mode": "pose",
                         "pose": x["pose"], "at": f["at"], "message": outline_message(f)}, x["image"])
    return len(todo)


def _move_job(items, shapes, motions=None):
    sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
    import motion_check
    return list(motion_check.check(items, shapes=shapes, motions=motions))


def run_move(run, quick, workers, progress):
    """모션 v2: every v2 motion in each outfit (motion_check.js). What moves whatever is worn is one problem, not one an outfit."""
    todo = v2_outfits() + v2_setups() if run.items is None else run.items
    todo = standing(todo) if run.summary.get("types") else todo
    shapes = not quick and not (run.engine and "outline" in run.groups)  # (the engine finds them as it looks at the outlines)
    some = {i: m for i, m in run.only.items() if i not in todo}
    todo = [*todo, *some]
    if not todo:
        return 0
    # (모양이 튐, the full check's, takes half a minute an outfit and up to three: one a job, the ones that do first, or one is left alone at the end)
    size, todo = (4 if not shapes else 1), sorted(todo, key=lambda i: (i in some, not i.startswith("setup/")))
    parts, done = [mine[i:i + size] for mine in ([i for i in todo if i not in some], [i for i in todo if i in some]) for i in range(0, len(mine), size)], 0
    progress(0, len(todo), f"모션 v2: 옷 {len(todo)}벌 × 모든 v2 모션")
    with ProcessPoolExecutor(min(workers, len(parts))) as pool:
        jobs = {pool.submit(_move_job, p, shapes, some.get(p[0])): p for p in parts}
        for job in as_completed(jobs):
            done += len(jobs[job])
            progress(done, len(todo), f"모션 v2 {jobs[job][-1]}")
            try:
                found = job.result()
            except Exception as e:  # noqa: BLE001
                run.summary["failed"].append({"group": "move", "target": ", ".join(jobs[job]), "error": str(e)[:300]})
                continue
            for item, fs in found:
                for f in fs:
                    png = f.pop("png")
                    run.add({"group": "move", "target": item, "mode": "move", **f}, png)
    return len(todo) + (0 if run.summary.get("items") or "changed" in run.summary else run_hats(run, workers, progress))


def run_hats(run, workers, progress):
    """The hats and the hair of the catalog in use by a raised hand (tools/pose_rig_lab/hat_check.py): a new one is measured here."""
    sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
    import hat_check
    hats = hat_check.items()
    progress(1, 1, f"모자 · 헤어 {len(hats)}개 × 든 팔")
    try:
        for f in hat_check.check(hats, workers):
            run.add({"group": "move", "target": f["item"], "kind": f["kind"], "mode": "move", "level": "look", "motion": "auto_celebrate", "label": "축하 · 만세",
                     "frame": 40, "value": f["value"], "message": f["message"]}, f["png"])
    except Exception as e:  # noqa: BLE001
        run.summary["failed"].append({"group": "move", "target": "모자 · 헤어", "error": str(e)[:300]})
    return len(hats)


COMBO_WORDS = {"waist_gap": "상의 밑단과 하의 사이로 바탕이 보임", "shoe_gap": "신발과 바지·다리 사이로 바탕이 보임",
               "top_out": "상의가 하의·다리 옆으로 가늘게 나옴", "bottom_out": "하의가 상의·다리 옆으로 가늘게 나옴",
               "shoe_out": "신발이 하의·다리 옆으로 가늘게 나옴", "skin_out": "살이 하의 옆으로 가늘게 나옴",
               "belly_out": "하의가 맨 배 위로 뾰족하게 올라옴", "arm_out": "뒤에 있는 팔이 하의 사이로 보임",
               "side_step": "상의나 하의의 옆선이 계단처럼 꺾임"}


def _combo_job(item, bottoms):
    sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
    import combo_check
    return combo_check.check_item(item, bottoms)


def _combo_pictures(item, places):
    """A picture round each finding: places [(bottom, pose, at)] -> [PNG, base64]."""
    sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
    import cv2
    import combo_check
    import outline_check as oc
    figs, r, out = combo_check.drawn(item, {(b, p) for b, p, _ in places}), OUTLINE_SHOT * 1.6, []
    for bottom, pose, (x, y) in places:
        here = f'<circle cx="{x}" cy="{y}" r="3" fill="none" stroke="#ff00c8" stroke-width="0.4"/>'
        out.append(base64.b64encode(cv2.imencode(".png", oc.render_color(figs[bottom, pose] + here, (x - r, y - r, 2 * r, 2 * r), 8))[1].tobytes()).decode())
    return out


def run_combo(run, quick, workers, progress):
    """조합: the tops and the shoes with every bottom (--items: a top or shoes with every bottom, a bottom with every
    top and pair of shoes). A picture for each problem once, not for each combination it shows on."""
    sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
    import combo_check
    import item_types
    tops, bottoms, shoes = combo_check.items()
    picked = run.items
    if picked is not None:
        mine = [i for i in picked if i in bottoms]
        todo = {i: bottoms if i in picked else mine for i in tops + shoes if i in picked or mine}
    else:
        todo = {i: bottoms for i in (QUICK_COMBO if quick else tops + shoes)}
    setups = v2_setups()
    if run.summary.get("types"):  # (worn with a bottom of each shape, and the ones often mended)
        wear = set(standing(bottoms, shapes=True)) | (set(standing(bottoms)) & item_types.often())
        todo, setups = {i: [b for b in bottoms if b in wear] for i in standing(list(todo))}, standing(setups)
    todo.update({i: [i.replace("setup/", "bottom/")] for i in setups if (i in picked if picked is not None else not quick)})
    if not todo:
        return 0
    progress(0, len(todo), f"조합: 상의·신발·셋업 {len(todo)}개 × 하의")
    found = []
    with ProcessPoolExecutor(min(workers, len(todo))) as pool:
        jobs = {pool.submit(_combo_job, item, wear): item for item, wear in todo.items()}
        for done, job in enumerate(as_completed(jobs), 1):
            item = jobs[job]
            progress(done, len(todo), f"조합 {item}")
            try:
                found += [{"group": "combo", "target": item if item.startswith("setup/") else f"{item} · {f['bottom']}", "kind": f["kind"], "mode": "pose", "pose": f["pose"],
                           "at": f["at"], "items": [item] if item.startswith("setup/") else [item, f["bottom"]], "bottom": f["bottom"],
                           "message": f"{COMBO_WORDS[f['kind']]} (길이 {f['length']}, 폭 {f['thick']})"} for f in job.result()]
            except Exception as e:  # noqa: BLE001
                run.summary["failed"].append({"group": "combo", "target": item, "error": str(e)[:300]})
        found.sort(key=lambda i: i["target"])  # (fold shows the first by target: the one given the picture)
        shown, by_item = [], {}
        for issue in found:
            if not any(_same(s, issue) for s in shown):
                shown.append(issue)
                by_item.setdefault(issue["items"][0], []).append(issue)
        shots = {item: pool.submit(_combo_pictures, item, [(i["bottom"], i["pose"], i["at"]) for i in mine]) for item, mine in by_item.items()}
        images = {id(i): png for item, mine in by_item.items() for i, png in zip(mine, shots[item].result())}
    for issue in found:
        run.add(issue, images.get(id(issue)))
    return sum(map(len, todo.values()))


def _picture_name(item, pose):
    return f"{item.replace('/', '-')}-{pose}.png"


def _same_job(item, base):
    """An outfit's poses against its kept pictures: [{"pose", "kind", "at", "area", "picture" (as it is now), "image"
    (both, the change circled)}], PNG bytes; the poses the same as kept are left out."""
    sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
    import cv2
    import numpy as np
    import outline_check as oc
    out = []
    for pose, figs in oc.poses_of(oc.DEFAULT_PAGE, item).items():
        path = Path(base) / _picture_name(item, pose)
        was, keep = _kept("same", item, pose, [figs, hashlib.sha1(path.read_bytes()).hexdigest() if path.exists() else None])
        if was is not None:  # (kept only when nothing differed)
            continue
        box = oc.bbox(figs["alone"])
        if box is None:
            continue
        rgb = oc.render_color(figs["drawn"], (0, 0, 200, 280), SAME_SCALE)
        x, y, w, h = box
        x0, y0, x1, y1 = (max(0, round(v * SAME_SCALE)) for v in (x, y, x + w, y + h))
        kept = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_COLOR) if path.exists() else None
        at, area = [round(x + w / 2, 2), round(y + h / 2, 2)], None
        # (the figure whole, so an outfit larger than it was is compared where it was not too)
        if kept is not None and kept.shape == rgb.shape:
            diff = (np.abs(kept.astype(int) - rgb).max(axis=2) > SAME_DIFF).astype(np.uint8)
            diff = cv2.erode(diff, np.ones((SAME_THIN, SAME_THIN), np.uint8))
            if not diff.any():
                keep([])
                continue
            n, _, stats, cen = cv2.connectedComponentsWithStats(cv2.dilate(diff, np.ones((9, 9), np.uint8)))
            k = 1 + int(stats[1:, cv2.CC_STAT_AREA].argmax())  # (the largest change: circled)
            at, area = [round(float(v) / SAME_SCALE, 2) for v in cen[k]], round(int(diff.sum()) / SAME_SCALE ** 2, 2)
            r = int(max(stats[k, 2:4]) / 2 + 10)
            pair = []
            for im in (kept, rgb):
                im = im.copy()
                cv2.circle(im, tuple(int(v) for v in cen[k]), r, (200, 0, 255), 3)
                pair.append(im[y0:y1, x0:x1])
            shot = np.hstack([pair[0], np.full((y1 - y0, 12, 3), 255, np.uint8), pair[1]])
        else:
            shot = rgb[y0:y1, x0:x1]
        png = lambda im: cv2.imencode(".png", im)[1].tobytes()  # noqa: E731
        out.append({"pose": pose, "kind": "changed" if area is not None else "nobase", "at": at, "area": area,
                    "picture": png(rgb), "image": png(shot)})
    return out


def run_same(run, workers, progress):
    """확인된 그림: every v2 outfit (the quick check's too: a change to one is found on it alone)."""
    todo = v2_outfits() + v2_setups() if run.items is None else [i for i in run.items if not i.startswith("shoes/")]
    if not todo:
        return 0
    progress(0, len(todo), f"확인된 그림: v2 옷 {len(todo)}벌 × 리깅 테스트 포즈")
    (run.dir / "now").mkdir(exist_ok=True)
    with ProcessPoolExecutor(min(workers, len(todo))) as pool:
        jobs = {pool.submit(_same_job, item, str(BASE)): item for item in todo}
        for done, job in enumerate(as_completed(jobs), 1):
            item = jobs[job]
            progress(done, len(todo), f"확인된 그림 {item}")
            try:
                found = job.result()
            except Exception as e:  # noqa: BLE001
                run.summary["failed"].append({"group": "same", "target": item, "error": str(e)[:300]})
                continue
            for f in found:
                (run.dir / "now" / _picture_name(item, f["pose"])).write_bytes(f["picture"])
                message = (f"기준 그림과 다름 (바뀐 넓이 {f['area']}, 왼쪽 기준 · 오른쪽 지금)" if f["kind"] == "changed"
                           else "기준 그림이 없음: 보고 맞으면 기준으로 저장하세요")
                run.add({"group": "same", "target": item, "kind": f["kind"], "mode": "pose", "pose": f["pose"],
                         "at": f["at"], "message": message}, base64.b64encode(f["image"]).decode())
    return len(todo)


def _compare():
    if str(ROOT / "tools" / "pose_rig_lab") not in sys.path:
        sys.path.append(str(ROOT / "tools" / "pose_rig_lab"))
    import motion_compare
    return motion_compare


def page_commits():
    """What diff can compare with (motion_compare.commits)."""
    return _compare().commits()


def run_diff(run, workers, progress, before="HEAD"):
    """모션 전후 비교: each motion drawn otherwise than in the commit, once, in the outfit it differs most in."""
    mc = _compare()
    todo = run.summary.get("items") or mc.outfits()
    todo = standing(todo) if run.summary["quick"] or run.summary.get("types") or "changed" in run.summary else todo
    run.summary["before"] = next((c for c in mc.commits() if before in (c["id"], "HEAD")), {"id": before})  # (HEAD's page: the last commit's it changed in)
    progress(0, len(todo), f"모션 전후 비교: 옷 {len(todo)}벌")
    done = []
    with tempfile.TemporaryDirectory(prefix="avatar_motion_compare_") as tmp:
        results, shots = mc.compare(mc.page_of(before, tmp), mc.PAGE, todo, chromes=min(8, workers),
                                    progress=lambda r: (done.append(r), progress(len(done), len(todo), f"모션 전후 비교 {r['item']}")))
    for r in results:
        if "error" in r:
            run.summary["failed"].append({"group": "diff", "target": r["item"], "error": r["error"]})
    for c in mc.fold(results):
        seen = c["seen"]
        worst = "" if c["frame"] is None or not seen else f", 가장 큰 곳의 넓이 {c['area']}"
        run.add({"group": "diff", "target": c["worst"], "kind": "redrawn", "motion": c["motion"], "label": c["label"], "changed": c["items"], "level": "look" if seen else "small",
                 **({} if c["frame"] is None else {"mode": "move", "frame": c["frame"]}),
                 "message": f"{mc.KINDS[c['kind']]}{'' if seen else ' (눈에 보이는 차이는 없음)'} · {'모든 옷' if len(c['items']) == len(todo) else str(len(c['items'])) + '벌'}{worst}"},
                shots.get(c["motion"], {}).get("png"))
    return len(todo)


def approve(run_id, issue_id=None):
    """기준으로 저장: the pictures a run drew of an outfit (its 확인된 그림 issue; None: all still open) kept as right
    in BASE, the issue marked so in the run -> how many outfits."""
    folder = run_dir(run_id)
    if folder is None:
        raise ValueError(f"no such run: {run_id}")
    data = json.loads((folder / "summary.json").read_text())
    if not data.get("finished"):
        raise ValueError("점검이 끝난 뒤에 저장할 수 있습니다")
    ignored = {i["id"] for i in mark([dict(i) for i in data["issues"]], run_id) if i["ignored"]}
    picked = [i for i in data["issues"] if i["group"] == "same" and (i["id"] == issue_id if issue_id else i["id"] not in ignored)]
    if not picked:
        raise ValueError("기준으로 저장할 그림이 없습니다")
    BASE.mkdir(parents=True, exist_ok=True)
    for issue in picked:
        for m in members(issue):
            name = _picture_name(m["target"], m["pose"])
            tmp = BASE / f".{name}.tmp"
            shutil.copyfile(folder / "now" / name, tmp)
            tmp.replace(BASE / name)
        issue["approved"] = True
    tmp = folder / "summary.json.tmp"
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    tmp.replace(folder / "summary.json")
    return len(picked)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--groups", nargs="+", choices=list(GROUPS), default=USUAL)
    ap.add_argument("--before", default="HEAD", help="the commit diff compares with")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--types", action="store_true", help="of the v2 outfits only those standing for the rest: one a shape, plain and patterned, and the ones often mended (tools/pose_rig_lab/item_types.py)")
    ap.add_argument("--changed", action="store_true", help="only the motions and outfits made or changed since each group last looked (needs Node)")
    ap.add_argument("--workers", type=int, default=max(1, min(10, (os.cpu_count() or 2) - 4)))
    ap.add_argument("--items", nargs="+", help="only these v2 outfits (move, outline, combo, same), e.g. bottom/bottom001")
    ap.add_argument("--progress-json", action="store_true")
    ap.add_argument("--checklist", action="store_true", help="only write docs/check-checklist.md")
    args = ap.parse_args()
    if args.checklist:
        write_checklist()
        print(CHECKLIST)
        return 0
    if args.progress_json:  # (the studio's server's job)
        leave_with_parent()
    run = Run(args.groups, args.quick, args.items, args.types, args.changed)
    run.save()  # (listed as going from the start)
    order = [g for g in GROUPS if g in args.groups]

    whole, keys = not (args.quick or args.items or args.types), None
    if whole and (args.changed or run.engine):
        import engine_check
        run.asked = engine_check.asked()  # (read before the checks: what changes as they go is looked at the next time)
        keys = engine_check.keys(run.asked)
    was = last_looked()

    for n, group in enumerate(order):
        started = time.time()
        if args.changed and group != "diff":
            outfits, motions = changed_since(keys, was.get(group, {}))
            if group == "outline" and run.engine and "move" in order:  # (모양이 튐 with it: what that last looked at too)
                more = changed_since(keys, was.get("shape", {}))
                outfits, motions = [i for i in keys["outfits"] if i in {*outfits, *more[0]}], [m for m in keys["motions"] if m in {*motions, *more[1]}]
            run.items = [i for i in outfits if group == "combo" or not i.startswith("shoes/")]
            run.only = {o["id"]: motions for o in run.asked["outfits"] if motions} if group in ("move", "outline") else {}
            told = run.summary["changed"]
            told["outfits"] = sorted({*told.get("outfits", []), *run.items})
            told["motions"] = sorted({*told.get("motions", []), *(run.asked["names"][m] for m in motions if run.only)})

        def progress(done, total, message, n=n):
            line = {"done": n, "total": len(order), "message": f"[{GROUPS[order[n]]} {done}/{total}] {message}",
                    "run": run.id, "part": round(done / total, 4) if total else 0}  # (how far into this group)
            print(json.dumps(line, ensure_ascii=False) if args.progress_json else line["message"], flush=True)
        checked = {"move": lambda: run_move(run, args.quick, args.workers, progress),
                   "outline": lambda: run_outline(run, args.quick, args.workers, progress),
                   "combo": lambda: run_combo(run, args.quick, args.workers, progress),
                   "same": lambda: run_same(run, args.workers, progress),
                   "diff": lambda: run_diff(run, args.workers, progress, args.before)}[group]()
        run.summary["groups"][group] = {"checked": checked, "seconds": round(time.time() - started)}
        run.save()  # (the 점검 tab shows each group as it is done)
    summary = run.finish()
    if keys:
        looked(run, keys)
    result = {"run": run.id, "groups": summary["groups"], "failed": len(summary["failed"])}
    print(json.dumps({"result": result}, ensure_ascii=False) if args.progress_json else json.dumps(result), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
