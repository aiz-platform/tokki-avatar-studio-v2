"""출시 점검: a designer's motion goes into the release once it was seen in every outfit (motion_outfits.check, whole) with nothing
that must be mended (level "fix"), what is for the eye ("look") said fine, and its playing watched. Saving one is free.

What was found is kept beside the motion, user_motions/v2/.checks/<name>.json {"mark", "rows", "ok"?: what was said fine}; on this Mac
only, not in a work zip: one taken in is checked here. It holds while its mark does: the motion, the outfits and the rules it was
checked by. docs/parts-v2.md 「출시 점검」."""
import hashlib
import json
import re

import motion_v2
from app_paths import ROOT

LAB = ROOT / "tools" / "pose_rig_lab"
# shortcut: the page's own code that plays a motion (trackState) is not in the mark, for its screens change daily; add it when it moves to the engine
RULES = ("engine_wasm.js", "motion_check.js")
DATA = re.compile(r"^const (?:RIG|JOINT_RULES_V2|ITEM_RULES|PARTS_V2|INNER_V2|PART_OVERRIDES|SHOES_V2|SPITEMS_V2|NECKS_V2|BELLIES_V2|SOCKS_V2|FEET_SIDE|HIP_WIDTHS"
                  r"|TOP_FITS) = .*?(?=^(?:const|let|var|function|async|class|if|for|document|//|\$\())", re.M | re.S)
WATCHED = "watched"
_rules = {}


def rules(page):
    """The outfits and the rules of a check, hashed: the page's data, the engine that bends them and what looks for the faults."""
    stat = page.stat()
    at = (str(page), stat.st_mtime_ns, stat.st_size, *((LAB / f).stat().st_mtime_ns for f in RULES))
    if _rules.get("at") != at:
        got = hashlib.sha256()
        for part in (*DATA.findall(page.read_text()), *((LAB / f).read_text() for f in RULES)):
            got.update(part.encode())
        _rules.update(at=at, got=got.hexdigest())
    return _rules["got"]


def mark(motion, page):
    of = {k: v for k, v in motion.items() if k not in ("name", "label", "request", "created", "release", "checked")}
    return hashlib.sha256((rules(page) + json.dumps(of, sort_keys=True, ensure_ascii=False)).encode()).hexdigest()


def _file(name):
    return motion_v2.folder() / ".checks" / f"{name}.json"


def _read(name):
    try:
        got = json.loads(_file(name).read_text())
        return got if isinstance(got, dict) and isinstance(got.get("rows"), list) else {}
    except (OSError, ValueError):
        return {}


def motion_of(name):
    """My motion of that name; ValueError (Korean) for none."""
    got = motion_v2.mine(name) if isinstance(name, str) and motion_v2.NAME.fullmatch(name) else None
    if not got:
        raise ValueError("그런 모션이 없습니다")
    return got


def keep(name, marked, rows):
    motion_v2._put(_file(name), {"mark": marked, "rows": rows})


def told(motion, page):
    """{"state": "none" | "old" (the motion, an outfit or a rule changed since) | "checked", "outfits": how many, "fix": [...], "look": [...]
    (one a kind, its worst: {"kind", "message", "frame", "item", "n": in how many outfits}), "passed": may be released as it is}."""
    got = _read(motion["name"])
    if not got:
        return {"state": "none", "outfits": 0, "fix": [], "look": [], "passed": False}
    found = {"fix": {}, "look": {}}
    for row in got["rows"]:
        for f in row["found"]:
            kinds = found["fix" if f["level"] == "fix" else "look"]
            one = kinds.setdefault(f["kind"], {"worst": f, "item": row["item"], "on": set()})
            one["on"].add(row["item"])
            if f["value"] > one["worst"]["value"]:
                one.update(worst=f, item=row["item"])
    out = {level: [{"kind": k, "message": o["worst"]["message"], "frame": o["worst"]["frame"], "item": o["item"], "n": len(o["on"])} for k, o in kinds.items()]
           for level, kinds in found.items()}
    fresh = got.get("mark") == mark(motion, page)
    return {"state": "checked" if fresh else "old", "outfits": len(got["rows"]), **out,
            "passed": fresh and not out["fix"] and {WATCHED, *found["look"]} <= set(got.get("ok", []))}


def allow(name, ok, page):
    """What the designer said fine ("ok": the kinds of "look", and "watched") kept; ValueError (Korean) when the motion may not go out."""
    motion = motion_of(name)
    now = told(motion, page)
    if now["state"] != "checked":
        raise ValueError("출시 점검을 먼저 해 주세요" if now["state"] == "none" else "점검한 뒤 모션이나 옷, 점검 규칙이 바뀌었습니다. 다시 점검해 주세요")
    if now["fix"]:
        raise ValueError(f"꼭 고칠 것 {len(now['fix'])}가지를 고친 뒤 출시에 넣을 수 있습니다")
    ok = {k for k in ok if isinstance(k, str)} if isinstance(ok, list) else set()
    if not {WATCHED, *(f["kind"] for f in now["look"])} <= ok:
        raise ValueError("눈으로 볼 것과 재생을 모두 확인한 뒤 출시에 넣을 수 있습니다")
    motion_v2._put(_file(name), {**_read(name), "ok": sorted(ok)})


def with_state(motions, page):
    """The records, those in the release with "checked": whether they still may be."""
    return [{**m, "checked": told(m, page)["passed"]} if m.get("release") else m for m in motions]


def refuse(motions, page):
    """ValueError (Korean) naming those of the release that are to be checked again before they go out."""
    late = [m["label"] for m in motions if not told(m, page)["passed"]]
    if late:
        raise ValueError(f"출시 점검을 다시 해야 하는 모션이 있습니다: {', '.join(late)}. 모션 탭에서 「출시 점검」을 누르거나 출시에서 빼 주세요")
