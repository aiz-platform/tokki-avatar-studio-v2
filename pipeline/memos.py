"""메모: what a designer says to the developer, all in one list: the memos on an outfit's pose pictures (outfit_drafts.note,
the catalog's outfits) and those on a frame of a 파츠 v2 motion (kept here). They go between studios in the work zip
(「메모 내보내기」 and 「작업 내보내기」: memos/memos.json, and 메모.md to read or to give Claude), and the developer's 처리함 and answer come back the
same way. With them go the findings of 모션 점검 said fine as they are (kept, memos/kept.json).

A memo: {"id", "kind": "outfit" | "motion", "target": an outfit's key or a motion's, "label", "place": the pose or the
frame, "worn", "memo", "done", "answer": the developer's line}. The 시안's memos are not here: they go out with their drawing (outfit_drafts.memo_file).
"""
import json
import re

import outfit_drafts

MOTION = re.compile(r"[a-z][a-z0-9_]{0,63}")
WORN = re.compile(r"[a-z]+/[a-z]+\d{3}")
LINE = re.compile(r"[^\x00-\x1f<>]{1,60}")
MAX = 500
MAX_ANSWER = 200
SAYS = re.compile(r"[^\x00-\x1f<>]{1,200}")
KIND = re.compile(r"[a-z]{1,20}")
ANY_OUTFIT = ("speed", "rest", "clasp", "hat")  # the findings of the motion alone: fine in one outfit is fine in all


def _file():
    return outfit_drafts.folder() / "motions"


def _outfits():
    """[(an outfit's folder of memos, its notes)]"""
    return [(p.parent, json.loads(p.read_text())) for p in sorted((outfit_drafts.folder() / "catalog").glob("*/notes.json"))]


def _motions():
    return outfit_drafts._kept(_file(), "notes.json", [])


def listed():
    """GET /api/memos: every memo, those to do first."""
    out = [{"id": f"outfit/{at.name}/{n['pose']}/{n['with']}", "kind": "outfit", "target": at.name, "label": at.name, "place": n["pose"],
            "with": n["with"], "worn": [w for w in (n["with"], n.get("worn", "")) if w], "memo": n["memo"], "done": bool(n.get("done")), "answer": n.get("answer", "")}
           for at, notes in _outfits() for n in notes if n["memo"]]
    out += [{"id": f"motion/{n['motion']}/{n['frame']}", "kind": "motion", "target": n["motion"], "label": n["label"], "place": n["frame"],
             "worn": n["worn"], "memo": n["memo"], "done": bool(n.get("done")), "answer": n.get("answer", "")} for n in _motions()]
    return sorted(out, key=lambda m: m["done"])


def save(body):
    """POST /api/memos {"motion", "label", "frame", "worn": ["top/top001"], "memo": text ("" takes it away)}: a memo on a
    frame of a motion -> listed()."""
    body = body if isinstance(body, dict) else {}
    motion, label, frame, worn, memo = (body.get(k) for k in ("motion", "label", "frame", "worn", "memo"))
    if not (isinstance(motion, str) and MOTION.fullmatch(motion) and isinstance(label, str) and LINE.fullmatch(label)):
        raise ValueError("그 모션이 없습니다")
    if type(frame) is not int or not 0 <= frame <= 10000:
        raise ValueError("모션의 자리를 알 수 없습니다")
    if not isinstance(worn, list) or len(worn) > 6 or not all(isinstance(w, str) and WORN.fullmatch(w) for w in worn):
        raise ValueError("입은 옷을 알 수 없습니다")
    if not isinstance(memo, str) or len(memo.strip()) > outfit_drafts.MAX_MEMO:
        raise ValueError(f"메모는 {outfit_drafts.MAX_MEMO}자까지 쓸 수 있습니다")
    with outfit_drafts._lock:
        notes = [n for n in _motions() if (n["motion"], n["frame"]) != (motion, frame)]
        if memo.strip():
            notes.append({"motion": motion, "label": label, "frame": frame, "worn": worn, "memo": memo.strip(), "done": False})
        if len(notes) > MAX:
            raise ValueError("메모가 너무 많습니다")
        _file().mkdir(parents=True, exist_ok=True)
        outfit_drafts._write(_file(), "notes.json", notes)
    return listed()


def set_done(body):
    """POST /api/memos/done {"id", "done": bool, "answer"?: the developer's line ("" takes it away)} -> listed()."""
    body = body if isinstance(body, dict) else {}
    memo = next((m for m in listed() if m["id"] == body.get("id")), None)
    if memo is None or not isinstance(body.get("done"), bool):
        raise ValueError("그 메모가 없습니다")
    answer = body.get("answer", memo["answer"])
    if not isinstance(answer, str) or len(answer.strip()) > MAX_ANSWER:
        raise ValueError(f"답은 {MAX_ANSWER}자까지 쓸 수 있습니다")
    with outfit_drafts._lock:
        at = _file() if memo["kind"] == "motion" else outfit_drafts.folder() / "catalog" / memo["target"]
        notes = outfit_drafts._kept(at, "notes.json", [])
        for n in notes:
            if (n["motion"], n["frame"]) == (memo["target"], memo["place"]) if memo["kind"] == "motion" else (n["pose"], n["with"]) == (memo["place"], memo["with"]):
                n.update(done=body["done"], answer=" ".join(answer.split()))
        outfit_drafts._write(at, "notes.json", notes)
    return listed()


def kept():
    """GET /api/memos/kept: the findings of 모션 점검 said fine as they are, [{"motion", "frame", "kind", "says", "worn"}].
    One is fine only for what the check said there then: a motion or an outfit changed since says something else."""
    return outfit_drafts._kept(_file(), "kept.json", [])


def _finding(f):
    """A finding of the right form, as kept() has it; ValueError otherwise."""
    if not (isinstance(f, dict) and isinstance(f.get("motion"), str) and MOTION.fullmatch(f["motion"]) and type(f.get("frame")) is int and 0 <= f["frame"] <= 10000
            and isinstance(f.get("kind"), str) and KIND.fullmatch(f["kind"]) and isinstance(f.get("says"), str) and SAYS.fullmatch(f["says"])
            and isinstance(f.get("worn"), list) and len(f["worn"]) <= 6 and all(isinstance(w, str) and WORN.fullmatch(w) for w in f["worn"])):
        raise ValueError("점검 결과를 읽을 수 없습니다")
    return {**{k: f[k] for k in ("motion", "frame", "kind", "says")}, "worn": [] if f["kind"] in ANY_OUTFIT else sorted(f["worn"])}


def _keep(findings, on=True):
    with outfit_drafts._lock:
        now = [f for f in kept() if f not in findings] + (findings if on else [])
        if len(now) > 4 * MAX:
            raise ValueError("괜찮다고 한 점검 결과가 너무 많습니다")
        _file().mkdir(parents=True, exist_ok=True)
        outfit_drafts._write(_file(), "kept.json", now)
    return now


def keep(body):
    """POST /api/memos/keep {a finding as kept() has it, "on": bool} -> kept(): 이대로 괜찮음, or taken back."""
    one = _finding(body)
    if not isinstance(body.get("on"), bool):
        raise ValueError("저장할 내용이 없습니다")
    return _keep([one], body["on"])


def kept_new(findings):
    """(how many of a zip's findings can be read, those not kept here)"""
    read = []
    for f in findings[:4 * MAX]:
        try:
            read.append(_finding(f))
        except ValueError:
            pass
    here = kept()
    return len(read), [f for i, f in enumerate(read) if f not in here and f not in read[:i]]


def take_kept(findings):
    _keep(kept_new(findings)[1])


def for_zip():
    """{name in the work zip: bytes}; {} with no memo and nothing kept."""
    memos, fine = listed(), kept()
    out = {"memos/kept.json": json.dumps(fine, indent=1, ensure_ascii=False).encode()} if fine else {}
    return {**_memo_files(memos), **out} if memos else out


def _memo_files(memos):
    out = ["# 디자이너 메모", "", "디자이너가 Avatar Studio의 파츠 v2 화면에서 남긴 메모다. 처리한 메모는 여기 없다.",
           "스튜디오에서는 「메모 ▾ → 메모 불러오기」로 이 zip을 고르고, 열린 창에서 하나씩 보고 「처리함」을 누른다.",
           "모션은 `tools/pose_rig_lab/`(운동·춤: `page.html`, 감정: `studio_motions.py`), 옷 조각은 `tools/pose_rig_lab/part_overrides.json`에 있다. 설명은 `docs/parts-v2.md`에 있다."]
    for m in memos:
        if not m["done"]:
            where = f"모션 {m['label']} (`{m['target']}`) {m['place']}프레임" if m["kind"] == "motion" else f"옷 {m['target']}, {m['place']}"
            out += ["", f"## {where}", "", f"- 입은 것: {', '.join(m['worn']) or '샘플'}", "- 메모:", "", *(f"  > {line}" for line in m["memo"].splitlines())]
            out += ["", f"- 개발자의 답: {m['answer']}"] if m["answer"] else []
    return {"memos/memos.json": json.dumps(memos, indent=1, ensure_ascii=False).encode(), "memos/메모.md": ("\n".join(out) + "\n").encode()}


def _name(m):
    said = " ".join(m["memo"].split())
    return f"{m['label']} {m['place']}{'프레임' if m['kind'] == 'motion' else ''}: {said[:40]}{'…' if len(said) > 40 else ''}{' (처리함)' if m['done'] else ''}{' · 답: ' + m['answer'][:40] if m['answer'] else ''}"


def _clean(m):
    """A memo of a zip as listed() gives one; ValueError otherwise (what take_in writes is checked again by save and note)."""
    if not isinstance(m, dict) or m.get("kind") not in ("outfit", "motion") or not isinstance(m.get("done"), bool) \
            or not isinstance(m.get("memo"), str) or not 0 < len(m["memo"].strip()) <= outfit_drafts.MAX_MEMO \
            or not isinstance(m.get("worn"), list) or not all(isinstance(w, str) and WORN.fullmatch(w) for w in m["worn"]):
        raise ValueError("메모를 읽을 수 없습니다")
    m = {**m, "answer": m.get("answer", "")}  # (a zip from before the answers has none)
    if not isinstance(m["answer"], str) or len(m["answer"]) > MAX_ANSWER:
        raise ValueError("메모를 읽을 수 없습니다")
    if m["kind"] == "motion":
        if not (isinstance(m.get("target"), str) and MOTION.fullmatch(m["target"]) and isinstance(m.get("label"), str) and LINE.fullmatch(m["label"]) and type(m.get("place")) is int):
            raise ValueError("메모를 읽을 수 없습니다")
        return {**m, "id": f"motion/{m['target']}/{m['place']}"}
    if not (isinstance(m.get("place"), str) and LINE.fullmatch(m["place"]) and isinstance(m.get("with"), str) and outfit_drafts.WORN.fullmatch(m["with"])
            and outfit_drafts._item(m.get("target"))):
        raise ValueError("메모를 읽을 수 없습니다")
    return {**m, "label": m["target"], "id": f"outfit/{m['target']}/{m['place']}/{m['with']}"}


def against(memos):
    """[(id, name, state, note, the memo)] of a zip's memos against this studio's: "new" (none here, or 처리함 or an answer
    come back), "same", "differs" (other words or another answer on the same place), "skip"."""
    here, out = {m["id"]: m for m in listed()}, []
    for i, m in enumerate(memos[:MAX]):
        try:
            m = _clean(m)
        except ValueError as e:
            out.append((str(i), f"메모 {i + 1}", "skip", str(e), None))
            continue
        mine = here.get(m["id"])
        if mine is None:
            state = "new"
        elif mine["memo"] != m["memo"] or (m["answer"] and mine["answer"] and m["answer"] != mine["answer"]):
            state = "differs"
        else:
            state = "new" if (m["done"] and not mine["done"]) or (m["answer"] and not mine["answer"]) else "same"
        out.append((m["id"], _name(m), state, "", m))
    return out


def take_in(m):
    """One of against()'s memos written in place of what is here; on the same words, only what it adds."""
    mine = next((x for x in listed() if x["id"] == m["id"] and x["memo"] == m["memo"]), None)
    if mine:
        return set_done({"id": m["id"], "done": m["done"] or mine["done"], "answer": m["answer"] or mine["answer"]})
    worn = m["worn"]
    if m["kind"] == "motion":
        save({"motion": m["target"], "label": m["label"], "frame": m["place"], "worn": worn, "memo": m["memo"]})
    else:
        outfit_drafts.note({"key": m["target"], "pose": m["place"], "with": m["with"], "memo": m["memo"],
                            "worn": next((w for w in worn if w != m["with"] and outfit_drafts.WORN.fullmatch(w)), "")})
    set_done({"id": m["id"], "done": m["done"], "answer": m["answer"]})
