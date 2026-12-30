"""작업 불러오기: a work zip (작업 내보내기's) taken into this studio. Asked first (what is in it, how each piece stands
against this studio's), then taken whole, this studio's work saved to a zip of its own first; item settings only from a
zip made on the catalog version in use. Every file is in a folder of the test's own; the catalog is the tests' (0.52.5)."""
import base64
import io
import json
import os
import re
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import accessories  # noqa: E402
import memos  # noqa: E402
import hair_motion  # noqa: E402
import check_all  # noqa: E402
import outfit_drafts  # noqa: E402
import studio_server  # noqa: E402
import motion_v2  # noqa: E402
from studio_fixtures import _raw, server  # noqa: E402,F401  (the studio in this process, on a free port)

HI, NOD = "m2_0000000a", "m2_0000000b"
FIXTURE = ROOT / "tests" / "fixtures" / "catalog"
WINGS = {"flap_L": {"ids": ["Union"], "side": "L"}, "flap_R": {"ids": ["Union"], "side": "R"}}
EARS = {"ear_L": {"ids": ["Union", "Union_2"], "side": "L"}, "ear_R": {"ids": ["Union", "Union_2"], "side": "R"}}
CALM = {"front": {"follow": "off", "wind": None}, "back": {"follow": "off", "wind": None}}
SET = {"id": "couple", "name": "커플", "createdAt": 1, "catalogVersion": "0.52.5", "selection": {"hair": "hair001"}}


@pytest.fixture
def here(tmp_path, monkeypatch, work_folders):
    """This studio: a loaded catalog version v1 (0.52.5, the tests' catalog), its item settings, the
    motions and the sets, each in a folder of the test's own; jobs recorded, not run."""
    version = tmp_path / "catalogs" / "v1"
    version.mkdir(parents=True)
    (version / "meta.json").write_text(json.dumps({"version": "0.52.5", "name": "v1", "loadedAt": 1}))
    for name in ("catalog.json", "assets"):
        (version / name).symlink_to(FIXTURE / name)
    monkeypatch.setenv("AVATAR_CATALOG_DIR", str(version))
    monkeypatch.setattr(accessories, "ACCESSORY_PARTS", version / "accessory_parts.json")
    monkeypatch.setattr(hair_motion, "HAIR_MOTION", version / "hair_motion.json")
    monkeypatch.setattr(motion_v2, "USER_MOTIONS_DIR", tmp_path / "user_motions")
    monkeypatch.setattr(studio_server, "SETS_DIR", tmp_path / "sets")
    monkeypatch.setattr(studio_server, "OUTPUT_DIR", tmp_path / "output")
    jobs = []
    monkeypatch.setattr(studio_server, "new_job", lambda items, *a, **k: jobs.append(items) or {
        "id": "j1", "label": a[2] if len(a) > 2 else "", "action": "generate", "state": "queued", "done": 0, "total": 0,
        "message": "", "created": 0})
    return {"version": version, "jobs": jobs, "tmp": tmp_path}


def work_zip(files, catalog="0.52.5", **manifest):
    """A work zip (as 작업 내보내기 writes one) of {name: JSON value}, in base64 as the page sends it."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("manifest.json", json.dumps({"app": "20261207-abc1234", "made": "2026-12-07T10:00:00+09:00",
                                                "catalog": catalog and {"name": "v1", "version": catalog},
                                                "files": ["manifest.json", *files], **manifest}))
        for name, value in files.items():
            z.writestr(name, value if isinstance(value, (str, bytes)) else json.dumps(value, ensure_ascii=False))
    return base64.b64encode(out.getvalue()).decode()


def motion_record(name=HI, label="배고픔"):
    """A motion's file as motion_v2 keeps it, written in this studio's folder."""
    record = {**motion_v2.clean_motion(motion_v2.fake_motion("", None))[0], "name": name, "label": label, "request": "", "created": "2026-12-24"}
    motion_v2.folder().mkdir(parents=True, exist_ok=True)
    (motion_v2.folder() / f"{name}.json").write_text(json.dumps(record, ensure_ascii=False))
    return json.loads(json.dumps(record))


def states(plan):
    return {e["key"]: e["state"] for e in plan["entries"]}


def test_the_check_says_how_each_piece_stands_and_writes_nothing(here):
    (here["version"] / "accessory_parts.json").write_text(json.dumps({"headwear029": EARS}))
    record = motion_record()  # (this studio has it: the zip's is the same)
    studio_server.save_set("couple", SET)
    zip64 = work_zip({"catalog/accessory_parts.json": {"backitem004": WINGS, "headwear029": {**EARS, "ear_L": WINGS["flap_L"]}},
                      "catalog/hair_motion.json": {"hair001": CALM},
                      f"user_motions/v2/{HI}.json": record, "sets/couple.json": {**SET, "name": "다른 커플"},
                      "notes.txt": "hello",
                      "user_motions/u_hungry.json": {}, "settings/motion_types.json": {"spitem001": "tub"}})  # (parts v1's: left out)
    before = sorted(p.relative_to(here["tmp"]) for p in here["tmp"].rglob("*"))
    plan = studio_server.work_import_check({"zip": zip64})
    assert sorted(p.relative_to(here["tmp"]) for p in here["tmp"].rglob("*")) == before
    assert plan["catalog"] == {"zip": "0.52.5", "current": "0.52.5", "same": True}
    assert plan["manifest"] == {"app": "20261207-abc1234", "made": "2026-12-07T10:00:00+09:00"}
    assert states(plan) == {"accessory/backitem004": "new", "accessory/headwear029": "differs", "hair/hair001": "new",
                            f"motion/{HI}": "same", "set/couple": "differs"}
    assert plan["skipped"] == ["notes.txt", "user_motions/u_hungry.json", "settings/motion_types.json"]


def came(got):
    return {g: n for g, n in got["added"].items() if n}


def test_all_of_a_zip_comes_in_and_what_was_here_is_saved_first(here):
    (here["version"] / "accessory_parts.json").write_text(json.dumps({"headwear029": EARS}))
    record = motion_record()
    (motion_v2.folder() / f"{HI}.json").write_text(
        json.dumps({**record, "label": "내 배고픔"}, ensure_ascii=False))  # (this studio's own, not the zip's)
    studio_server.save_set("couple", SET)
    studio_server.save_set("mine", {**SET, "id": "mine", "name": "내 것"})
    theirs = {**EARS, "ear_L": WINGS["flap_L"]}
    zip64 = work_zip({"catalog/accessory_parts.json": {"backitem004": WINGS, "headwear029": theirs},
                      "catalog/reviewed.json": {"items": ["bditem/backitem004"]},
                      f"user_motions/v2/{HI}.json": record, "sets/couple.json": {**SET, "name": "다른 커플"}})
    got = studio_server.work_import_apply({"zip": zip64})
    assert came(got) == {"accessory": 2, "motion": 1, "set": 1} and got["renamed"] == []
    assert accessories.load(accessories.ACCESSORY_PARTS) == {"headwear029": theirs, "backitem004": WINGS}
    assert json.loads((motion_v2.folder() / f"{HI}.json").read_text())["label"] == "배고픔"
    assert [t["label"] for t in motion_v2.trashed()] == ["내 배고픔"]
    assert {s["id"]: s["name"] for s in studio_server.list_sets()} == {"couple": "다른 커플", "mine": "내 것"}  # (what only this studio has stays)
    assert here["jobs"] == [[("bditem", "backitem004"), ("headwear", "headwear029")]] and got["job"]["id"] == "j1"
    assert json.loads((here["version"] / "reviewed.json").read_text())["items"] == ["bditem/backitem004"]
    assert {e["state"] for e in got["plan"]["entries"]} == {"same"}  # (read again after: taken)

    # the zip saved first puts back what was replaced
    before = (studio_server.OUTPUT_DIR / got["backup"].split("/")[1]).read_bytes()
    studio_server.work_import_apply({"zip": base64.b64encode(before).decode()})
    assert accessories.load(accessories.ACCESSORY_PARTS)["headwear029"] == EARS
    assert json.loads((motion_v2.folder() / f"{HI}.json").read_text())["label"] == "내 배고픔"
    assert {s["id"]: s["name"] for s in studio_server.list_sets()} == {"couple": "커플", "mine": "내 것"}


def test_nothing_is_taken_when_what_was_here_cannot_be_saved(here, monkeypatch):
    studio_server.save_set("couple", SET)
    zip64 = work_zip({"sets/couple.json": {**SET, "name": "다른 커플"}})
    monkeypatch.setattr(studio_server, "OUTPUT_DIR", here["version"] / "meta.json")  # (a file: no folder to write in)
    with pytest.raises((ValueError, OSError)):
        studio_server.work_import_apply({"zip": zip64})
    assert [s["name"] for s in studio_server.list_sets()] == ["커플"]


# ---------------------------------------------------------------- motions being made (작업 내역)
def making(work_id="mb0work01", **more):
    """A motion's work as the page keeps it: two versions, the second from the first, and a 연출안 being worked on."""
    raw, plan = motion_v2.fake_motion("", None), motion_v2.clean_plan(motion_v2.fake_plan("색종이 뿌리며 손 흔들어", None))
    line = {**motion_v2.fake_effect("#DCEBF7"), "name": "wind", "kind": "draw", "pivot": [100, 60], "tracks": [{"channel": "to", "keys": [{"f": 0, "v": 0}, {"f": 30, "v": 1}]}]}
    motion = motion_v2.clean_motion({**raw, "effects": [motion_v2.fake_effect("#FF4D6D"), line],
                                     "tracks": [*raw["tracks"], {"channel": "wind", "keys": [{"f": 0, "v": 0}, {"f": 30, "v": -1}, {"f": raw["frames"], "v": 0}]}]})[0]
    assert len(motion["effects"]) == 2 and motion["tracks"]["wind"]
    version = {"motion": motion, "fixes": [], "refs": []}
    return json.loads(json.dumps({
        "id": work_id, "touched": 1790000000000, "label": "", "title": "인사", "request": "더 크게\n천천히", "refs": [], "at": 1, "lastN": 2,
        "versions": [{**version, "n": 1, "from": None, "request": "손 흔들어", "plan": plan}, {**version, "n": 2, "from": 1, "request": "덜"}],
        "card": {"plan": plan, "request": "크게", "was": motion, "from": 2, "refs": ""}, **more}))


def kept(work_id="mb0work01"):
    return json.loads((motion_v2.works_folder() / f"{work_id}.json").read_text())


def test_a_motion_being_made_goes_to_another_studio_and_never_takes_the_place_of_mine(here, monkeypatch):
    motion_v2.keep_work({"do": "keep", "work": making()})
    zipped = (studio_server.OUTPUT_DIR / studio_server.export_work()["path"].split("/")[1]).read_bytes()
    body = {"zip": base64.b64encode(zipped).decode()}
    assert states(studio_server.work_import_check(body)) == {"making/mb0work01": "same"}

    monkeypatch.setattr(motion_v2, "USER_MOTIONS_DIR", here["tmp"] / "other")
    assert states(studio_server.work_import_check(body)) == {"making/mb0work01": "new"}
    assert came(studio_server.work_import_apply(body)) == {"making": 1}
    got = kept()
    assert {k: got[k] for k in making()} == making()  # (its words, versions, 연출안 and when it was touched)

    # gone on with here: theirs comes in beside it, once however often the file is brought in
    motion_v2.keep_work({"do": "keep", "work": {**got, "request": "내 것", "touched": 1790000000001}})
    assert states(studio_server.work_import_check(body)) == {"making/mb0work01": "copy"}
    assert came(studio_server.work_import_apply(body)) == {"making": 1} and came(studio_server.work_import_apply(body)) == {}
    assert kept()["request"] == "내 것" and [w["request"] for w in motion_v2.works()] == ["내 것", making()["request"]]


def test_a_work_of_a_motion_that_came_in_under_another_name_follows_it(here):
    record = motion_record()
    (motion_v2.folder() / f"{HI}.json").write_text("broken")  # (mine cannot be read: theirs is a copy)
    got = studio_server.work_import_apply({"zip": work_zip({f"user_motions/v2/{HI}.json": record, "user_motions/works/mb0work01.json": making(name=HI)})})
    assert kept()["name"] == got["renamed"][0]["to"] != HI


def test_a_motion_being_made_needs_the_same_catalog(here):
    zip64 = work_zip({"user_motions/works/mb0work01.json": making()}, catalog="0.53.0")
    entry = studio_server.work_import_check({"zip": zip64})["entries"][0]
    assert entry["state"] == "skip" and "카탈로그 버전이 달라" in entry["note"]
    assert came(studio_server.work_import_apply({"zip": zip64})) == {} and not motion_v2.works_folder().exists()


def test_a_zip_of_a_later_form_is_refused_whole(here):
    files = {"user_motions/works/mb0work01.json": making()}
    for later in (studio_server.WORK_FORMAT + 1, "x"):
        with pytest.raises(ValueError, match="업데이트"):
            studio_server.work_import_check({"zip": work_zip(files, format=later)})
    assert states(studio_server.work_import_check({"zip": work_zip(files, format=studio_server.WORK_FORMAT)})) == {"making/mb0work01": "new"}
    assert states(studio_server.work_import_check({"zip": work_zip(files, format=1)})) == {"making/mb0work01": "new"}  # (an earlier one is read)


@pytest.mark.parametrize("more", [
    {"id": "other0001"}, {"versions": "x"}, {"versions": [{"n": 1, "from": 1, "motion": {}}]}, {"versions": [{"n": "<b>", "gone": True}]},
    {"versions": [{"n": 1, "motion": {"frames": 60, "tracks": {"wing": [[0, 1]]}}}]}, {"base": "../x"}, {"name": "x"}, {"card": {"plan": {}}},
    {"refs": [{"name": "이미지1", "title": "a", "mediaType": "text/html", "data": "AAAA"}]}, {"refs": [{"name": "<b>", "title": "a"}]}])
def test_what_is_no_work_of_a_motion_is_left_out(here, more):
    zip64 = work_zip({"user_motions/works/mb0work01.json": {**making(), **more}})
    assert states(studio_server.work_import_check({"zip": zip64})) == {"making/mb0work01": "skip"}


def test_a_work_out_while_the_ai_was_at_it_is_as_before_that_ask():
    raw = making(before={"card": making()["card"], "request": "묻기 전"}, card=None, request="", more="<b>")
    got = motion_v2.clean_work(raw, raw["id"])
    assert got["request"] == "묻기 전" and got["card"]["request"] == "크게" and "more" not in got and "before" not in got


def test_an_older_work_left_in_a_browser_does_not_undo_a_newer_one(here):
    motion_v2.keep_work({"do": "keep", "work": making(touched=5, request="새것")})
    motion_v2.keep_work({"do": "keep", "work": making(touched=4, request="옛것")})
    assert kept()["request"] == "새것"
    with pytest.raises(ValueError):
        motion_v2.keep_work({"do": "drop", "id": "../v2/m2_0000000a"})
    motion_v2.keep_work({"do": "drop", "id": "mb0work01"})
    assert motion_v2.works() == []


# ---------------------------------------------------------------- all of a studio's work, to another
TOP = "<svg xmlns='http://www.w3.org/2000/svg' width='200' height='280' viewBox='0 0 200 280'><path d='M70 130H130V190H70Z' fill='#334455'/></svg>"
IGNORED = {"move|top001|disco|swap|3": {"note": "괜찮음", "at": 1790947271, "case": "move|top001|disco|swap", "message": "튐"}}


def test_a_studios_whole_work_goes_to_another(here, monkeypatch):
    """The SVG uploaded (with its memo and its change), the 작업 내역's versions, the hidden checks and the outfits' values."""
    motion_record()
    monkeypatch.setattr(outfit_drafts, "_fits", lambda slot, svg: None)
    key, v = outfit_drafts.add({"slot": "top", "name": "새 셔츠", "svg": TOP})
    outfit_drafts._going.clear()
    piece = {"0": {"from": "0123abcd", "paths": [{"d": "M0 0L9 0L9 9Z", "fill": "#112233"}]}}
    outfit_drafts.set_parts(key, v, f"top/{key}", studio_server.clean_part_pieces(piece))
    outfit_drafts.note({"key": key, "v": v, "pose": "동작01", "with": "", "memo": "소매"})
    studio_server.keep_item_draft("backitem004", "bditem", {"items": []}, request="크게", kind="save", from_id=None)
    check_all.save_ignores(IGNORED)
    studio_server.save_top_fit({"item": "top/top001", "fit": {"length": "tuck"}})
    zipped = (studio_server.OUTPUT_DIR / studio_server.export_work()["path"].split("/")[1]).read_bytes()
    body = {"zip": base64.b64encode(zipped).decode()}
    assert {e["state"] for e in studio_server.work_import_check(body)["entries"]} == {"same"}

    other = here["tmp"] / "other"
    monkeypatch.setenv("AVATAR_OUTFIT_DRAFTS_DIR", str(other / "outfit_drafts"))
    monkeypatch.setattr(check_all, "IGNORES", other / "ignores.json")
    monkeypatch.setattr(motion_v2, "USER_MOTIONS_DIR", other / "user_motions")
    for name in ("ITEM_DRAFTS_DIR", "TOP_FITS"):
        monkeypatch.setattr(studio_server, name, other / name)
    other.mkdir()
    got = studio_server.work_import_apply(body)
    assert came(got) == {"outfit": 1, "motion": 1, "draft": 1, "ignore": 1, "history": 1}
    assert check_all.load_ignores() == IGNORED
    assert studio_server.top_fits() == {"top/top001": {"length": "tuck"}}
    draft = outfit_drafts.read(key)
    assert (draft["name"], draft["svg"], draft["state"], draft["memos"]) == ("새 셔츠", TOP, "making", 1) and draft["parts"]
    assert len(studio_server.list_item_drafts()["works"]) == 1
    # being made now: left out, with why
    assert [e["state"] for e in studio_server.work_import_check(body)["entries"] if e["group"] == "draft"] == ["skip"]
    outfit_drafts._going.clear()
    assert [e for e in studio_server.work_import_check(body)["entries"] if e["state"] != "same"] == []
    # another drawing under that key: mine to the trash
    at = other / "outfit_drafts" / key
    (at / "draft.json").write_text(json.dumps({"slot": "top", "name": "내 셔츠"}, ensure_ascii=False))
    studio_server.work_import_apply(body)
    outfit_drafts._going.clear()
    assert outfit_drafts.read(key)["name"] == "새 셔츠"
    assert [json.loads((p / "draft.json").read_text())["name"] for p in (other / "outfit_drafts" / ".trash").iterdir()] == ["내 셔츠"]


SHAPE = ROOT / "tests" / "fixtures" / "work_zip_shape.json"
SHAPE_CHANGED = """작업 zip의 구조가 바뀌었습니다. 예전 스튜디오나 앱이 이 파일을 잘못 읽거나 내용을 잃는지 보세요.
- 그렇다(이름 · 뜻 · 단위 · 위치가 바뀜): tools/studio_server.py의 WORK_FORMAT을 1 올리고, 예전 번호의 파일도 읽히게 합니다.
- 아니다(예전 것은 그대로이고 더해지기만 함): 번호는 그대로 둡니다.
정한 뒤 WORK_SHAPE_ACCEPT=1을 앞에 붙여 이 시험을 돌리면 기준이 다시 써집니다 (docs/studio-app.md 8절)."""


def shape(value, at=""):
    """The places of a JSON value and what kind each holds: ["versions[].n int", ...] (a list's items as one)."""
    if isinstance(value, dict):
        return sorted({s for k, v in value.items() for s in shape(v, f"{at}.{k}" if at else k)} or {f"{at} {{}}"})
    if isinstance(value, list):
        return sorted({s for v in value for s in shape(v, f"{at}[]")} or {f"{at} []"})
    return [f"{at} {'number' if type(value) in (int, float) else type(value).__name__}"]


def test_the_form_of_a_work_zip_changes_only_on_purpose(here, monkeypatch):
    """One of each piece, exported: the files and their fields are as tests/fixtures/work_zip_shape.json has them. (What a field means
    is not seen here: a unit changed under the same name needs WORK_FORMAT raised all the same.)"""
    (here["version"] / "accessory_parts.json").write_text(json.dumps({"backitem004": WINGS}))
    (here["version"] / "hair_motion.json").write_text(json.dumps({"hair001": CALM}))
    (here["version"] / "reviewed.json").write_text(json.dumps({"items": ["bditem/backitem004"]}))
    motion_record()
    motion_v2.keep_work({"do": "keep", "work": making(refs=[{"name": "이미지1", "title": "a.png", "text": "그림", "mediaType": "image/png", "data": "AAAA"}])})
    studio_server.save_set("couple", SET)
    monkeypatch.setattr(outfit_drafts, "_fits", lambda slot, svg: None)
    key, v = outfit_drafts.add({"slot": "top", "name": "새 셔츠", "svg": TOP})
    outfit_drafts._going.clear()
    outfit_drafts.set_parts(key, v, f"top/{key}", studio_server.clean_part_pieces({"0": {"from": "0123abcd", "paths": [{"d": "M0 0L9 0L9 9Z", "fill": "#112233"}]}}))
    outfit_drafts.note({"key": key, "v": v, "pose": "동작01", "with": "", "memo": "소매"})
    memos.save({"motion": "dance_combo", "label": "춤", "frame": 7, "worn": ["top/top001"], "memo": "손"})
    memos.take_kept([{"motion": "dance_combo", "frame": 7, "kind": "swap", "says": "튐", "worn": []}])
    studio_server.keep_item_draft("backitem004", "bditem", {"items": []}, request="크게", kind="save", from_id=None)
    check_all.save_ignores(IGNORED)
    studio_server.save_top_fit({"item": "top/top001", "fit": {"length": "tuck"}})
    files = {}
    with zipfile.ZipFile(studio_server.OUTPUT_DIR / studio_server.export_work()["path"].split("/")[1]) as z:
        for name in z.namelist():
            files[re.sub(r"[0-9a-f]{12}", "<id>", name)] = shape(json.loads(z.read(name))) if name.endswith(".json") else "text"
    now = {"format": studio_server.WORK_FORMAT, "files": files}
    if os.environ.get("WORK_SHAPE_ACCEPT") == "1":
        SHAPE.write_text(json.dumps(now, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
    was = json.loads(SHAPE.read_text())
    lines = lambda x: {f"{name}: {s}" for name, got in x["files"].items() for s in ([got] if isinstance(got, str) else got)}  # noqa: E731
    changed = [f"  - {s}" for s in sorted(lines(was) - lines(now))] + [f"  + {s}" for s in sorted(lines(now) - lines(was))]
    assert not changed, "\n".join([SHAPE_CHANGED, *changed])
    assert was["format"] == now["format"], "WORK_FORMAT이 바뀌었습니다. WORK_SHAPE_ACCEPT=1로 이 시험을 돌려 기준을 다시 씁니다"


def test_what_a_zip_should_not_hold_stays_out(here):
    good = {"id": "0123456789ab", "created": 1, "request": "x", "item": "backitem004", "slot": "bditem", "kind": "save", "plan": {}}
    draft = {"draft.json": {"slot": "top", "name": "셔츠"}, "v1/drawing.svg": TOP.replace("<path", "<script>1</script><path")}
    zip64 = work_zip({**{f"drafts/top901/{n}": v for n, v in draft.items()}, "drafts/top901/v1/items.json": [], "drafts/../x/draft.json": {},
                      "history/items/0123456789ab.json": good, "history/items/0123456789ac.json": {**good, "id": "0123456789ac", "created": 1e300},
                      "history/items/0123456789ad.json": {"id": "0123456789ad"}, "history/items/0123456789ae.json": {**good, "id": "0123456789ae", "item": "../x"},
                      "history/items/../../x.json": good, "history/motions/0123456789ab.json": good,
                      "settings/check_ignores.json": {"bad": {"at": 1}, "a|b|c|d|1": {"at": "x"}, **IGNORED}})
    plan = studio_server.work_import_check({"zip": zip64})
    assert states(plan) == {"draft/top901": "skip", "history/items/0123456789ab": "new", "history/items/0123456789ac": "skip",
                            "history/items/0123456789ad": "skip", "history/items/0123456789ae": "skip", "ignore/new": "new", "ignore/skip": "skip"}
    assert len(plan["skipped"]) == 4
    assert came(studio_server.work_import_apply({"zip": zip64})) == {"history": 1, "ignore": 1}
    assert check_all.load_ignores() == IGNORED and not outfit_drafts.folder().exists()


def test_item_settings_of_another_catalog_version_are_left_out(here):
    zip64 = work_zip({"catalog/accessory_parts.json": {"backitem004": WINGS},
                      "catalog/hair_motion.json": {"hair001": CALM}, "sets/couple.json": SET}, catalog="0.53.0")
    plan = studio_server.work_import_check({"zip": zip64})
    assert plan["catalog"]["same"] is False
    assert states(plan) == {"accessory/backitem004": "skip", "hair/hair001": "skip", "set/couple": "new"}
    assert "카탈로그 버전이 달라" in plan["entries"][0]["note"]
    got = studio_server.work_import_apply({"zip": zip64})
    assert came(got) == {"set": 1}
    assert not accessories.ACCESSORY_PARTS.exists() and here["jobs"] == []


def test_a_piece_that_cannot_be_taken_says_why_and_the_rest_comes_in(here):
    broken = {**motion_record(), "tracks": {"wing": [[0, 1]]}}
    (motion_v2.folder() / f"{HI}.json").unlink()
    zip64 = work_zip({"catalog/accessory_parts.json": {"nosuch001": WINGS, "backitem004": WINGS},
                      f"user_motions/v2/{HI}.json": broken, "sets/bad.json": {"selection": "no"}})
    plan = studio_server.work_import_check({"zip": zip64})
    skips = {e["key"]: e["note"] for e in plan["entries"] if e["state"] == "skip"}
    assert set(skips) == {"accessory/nosuch001", f"motion/{HI}", "set/bad"}
    assert skips["accessory/nosuch001"] == "이 카탈로그에 없는 아이템입니다"
    got = studio_server.work_import_apply({"zip": zip64})
    assert got["added"]["accessory"] == 1 and not (motion_v2.folder() / f"{HI}.json").exists()


@pytest.mark.parametrize("body, said", [
    ({}, "zip:"),
    ({"zip": "not base64!"}, "작업 zip이 아닙니다"),
    ({"zip": base64.b64encode(b"PK no zip").decode()}, "작업 zip이 아닙니다"),
])
def test_what_is_no_work_zip_is_refused(here, body, said):
    with pytest.raises(ValueError, match=said):
        studio_server.work_import_check(body)


def test_a_zip_without_a_manifest_or_with_a_file_that_is_not_json_is_refused_whole(here):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("sets/couple.json", json.dumps(SET))
    with pytest.raises(ValueError, match="작업 zip이 아닙니다"):
        studio_server.work_import_check({"zip": base64.b64encode(out.getvalue()).decode()})
    zip64 = work_zip({"sets/couple.json": SET, "sets/solo.json": "{not json"})
    with pytest.raises(ValueError, match="sets/solo.json이\\(가\\) JSON이 아닙니다"):
        studio_server.work_import_apply({"zip": zip64})
    assert studio_server.list_sets() == []


def test_names_that_are_no_part_of_a_work_never_become_paths(here):
    zip64 = work_zip({"sets/../../evil.json": SET, "user_motions/../x.json": {"name": "x"}, "catalog/other.json": {}})
    plan = studio_server.work_import_check({"zip": zip64})
    assert plan["entries"] == []
    assert sorted(plan["skipped"]) == ["catalog/other.json", "sets/../../evil.json", "user_motions/../x.json"]
    studio_server.work_import_apply({"zip": zip64})
    assert not (here["tmp"] / "evil.json").exists() and studio_server.list_sets() == []


def test_a_file_bigger_than_it_may_be_is_refused(here, monkeypatch):
    monkeypatch.setattr(studio_server, "WORK_IMPORT_FILE_MAX", 100)
    with pytest.raises(ValueError, match="파일이 너무 큽니다"):
        studio_server.work_import_check({"zip": work_zip({"sets/couple.json": {**SET, "name": "x" * 200}})})


# ---------------------------------------------------------------- a motion in place of mine
def mine_and_theirs(here):
    """A zip of HI (this studio has one of its own of that name, labelled 내 배고픔) and NOD (written here too by
    motion_record: the same here until a test takes it away)."""
    record = motion_record()
    (motion_v2.folder() / f"{HI}.json").write_text(
        json.dumps({**record, "label": "내 배고픔"}, ensure_ascii=False))
    return work_zip({f"user_motions/v2/{HI}.json": record, f"user_motions/v2/{NOD}.json": motion_record(NOD, "끄덕")})


def test_a_motion_replaced_goes_to_the_trash(here):
    got = studio_server.work_import_apply({"zip": mine_and_theirs(here)})
    assert motion_v2.mine(HI)["label"] == "배고픔"
    assert [(t["id"], t["label"]) for t in motion_v2.trashed()] == [(got["replaced"][0]["trashId"], "내 배고픔")]
    assert [r["name"] for r in got["replaced"]] == [HI] and got["added"]["motion"] == 1 and got["renamed"] == []
    assert here["jobs"] == [] and got["job"] is None


def test_a_v2_motion_comes_in_new_in_place_of_mine_or_as_a_copy(here):
    mine = motion_v2.save({"motion": motion_v2.fake_motion("", None), "label": "인사", "request": "손 흔들어 줘"})
    name, key = mine["name"], f"motion/{mine['name']}"
    theirs = {**mine, "label": "큰 인사"}
    zip_of = lambda r, n=name: work_zip({f"user_motions/v2/{n}.json": r})  # noqa: E731
    assert states(studio_server.work_import_check({"zip": zip_of(mine)})) == {key: "same"}
    (entry,) = studio_server.work_import_check({"zip": zip_of(theirs)})["entries"]
    assert (entry["state"], entry["name"]) == ("differs", f"큰 인사 ({name})")
    assert motion_v2.saved() == [mine]  # (nothing written by the check)

    got = studio_server.work_import_apply({"zip": zip_of(theirs)})
    assert motion_v2.mine(name) == theirs and got["renamed"] == [] and here["jobs"] == []
    assert [(t["id"], t["label"]) for t in motion_v2.trashed()] == [(got["replaced"][0]["trashId"], "인사")]
    (motion_v2.folder() / f"{name}.json").unlink()
    assert states(studio_server.work_import_check({"zip": zip_of(theirs)})) == {key: "new"}
    studio_server.work_import_apply({"zip": zip_of(theirs)})
    assert motion_v2.mine(name) == theirs  # (new here: its own name)

    (motion_v2.folder() / f"{name}.json").write_text("[1]")  # (mine does not read: the zip's comes in beside it)
    (entry,) = studio_server.work_import_check({"zip": zip_of(theirs)})["entries"]
    assert entry["state"] == "copy"
    for bad in ([1], {**theirs, "name": "m2_00000000"}, {**theirs, "tracks": {"wing": [[0, 1]]}}, {**theirs, "face": ["x"]}):
        assert states(studio_server.work_import_check({"zip": zip_of(bad)})) == {key: "skip"}
    plan = studio_server.work_import_check({"zip": work_zip({"user_motions/v2/../m2_00000000.json": theirs, "user_motions/m2_00000000.json": theirs})})
    assert plan["entries"] == [] and len(plan["skipped"]) == 2


def test_mine_gone_between_the_check_and_the_replace_writes_nothing(here, monkeypatch):
    """Mine taken away (모션 탭's 삭제) after the plan said it can be replaced: refused before anything is written, the
    other pieces chosen (a set that differs) included, with a sentence of its own (no file's words)."""
    studio_server.save_set("couple", SET)
    record = motion_record()
    zip64 = work_zip({f"user_motions/v2/{HI}.json": record, "sets/couple.json": {**SET, "name": "다른 커플"}})
    mine = motion_v2.folder() / f"{HI}.json"
    mine.write_text(json.dumps({**record, "label": "내 배고픔"}, ensure_ascii=False))
    plan_of = studio_server.work_import_plan

    def then_gone(work):
        plan = plan_of(work)
        mine.unlink(missing_ok=True)
        return plan
    monkeypatch.setattr(studio_server, "work_import_plan", then_gone)
    with pytest.raises(ValueError) as refused:
        studio_server.work_import_apply({"zip": zip64})
    assert str(refused.value) == f"{HI}: 내 모션 파일을 읽지 못해 대체하지 못했습니다. 다시 불러와 주세요"
    assert [s["name"] for s in studio_server.list_sets()] == ["커플"] and motion_v2.trashed() == [] and here["jobs"] == []


def test_the_recent_exports_are_the_dated_folders_and_the_work_zips_newest_first(here):
    out = studio_server.OUTPUT_DIR
    (out / "2026-12-01_01").mkdir(parents=True)
    (out / "work-2026-12-02_01.zip").write_bytes(b"zip")
    (out / "2026-12-03_01").mkdir()
    (out / "face-proto").mkdir()  # (no export's name)
    (out / "notes.zip").write_bytes(b"x")
    import os
    for at, name in enumerate(("2026-12-01_01", "work-2026-12-02_01.zip", "2026-12-03_01")):
        os.utime(out / name, (1000 + at, 1000 + at))
    got = studio_server.recent_exports()["exports"]
    assert [(e["path"], e["kind"]) for e in got] == [("output/2026-12-03_01", "folder"),
                                                     ("output/work-2026-12-02_01.zip", "work"),
                                                     ("output/2026-12-01_01", "folder")]


def test_no_export_folder_is_no_recent_export(here):
    assert studio_server.recent_exports() == {"exports": []}


def test_the_work_menu_exports_lists_and_imports_in_the_page(tmp_path, monkeypatch):
    """The page (tests/viewer_work.js): 작업 ▾ with 작업 내보내기 · 작업 불러오기 · the newest exports; the export writes all of
    it, listed after; a zip picked opens what it brings in, and all of it comes in, mine saved to a zip first. The tests'
    catalog is no loaded version: the item settings are left out, with the warning."""
    from studio_fixtures import run_server
    sets, out, motions = tmp_path / "sets", tmp_path / "output", tmp_path / "user_motions"
    monkeypatch.setattr(motion_v2, "USER_MOTIONS_DIR", motions)
    theirs, nod = motion_record(), motion_record(NOD, "끄덕")
    (motions / "v2" / f"{HI}.json").write_text(json.dumps({**theirs, "label": "내 배고픔"}, ensure_ascii=False))
    (motions / "v2" / f"{NOD}.json").unlink()  # (new to this studio)
    sets.mkdir()
    (sets / "couple.json").write_text(json.dumps(SET, ensure_ascii=False))
    zip_path = tmp_path / "work-2026-12-07_01.zip"
    zip_path.write_bytes(base64.b64decode(work_zip({
        "catalog/accessory_parts.json": {"backitem004": WINGS},
        "sets/couple.json": {**SET, "name": "다른 커플"}, "sets/solo.json": {**SET, "id": "solo", "name": "혼자"},
        f"user_motions/v2/{HI}.json": theirs, f"user_motions/v2/{NOD}.json": nod, "user_motions/works/mb0work01.json": making()})))
    said = {"kind": "outfit", "target": "top001", "place": "동작01", "with": "", "worn": [], "memo": "소매", "done": False}
    memo_path = tmp_path / "memo-2026-12-28_01.zip"
    memo_path.write_bytes(base64.b64decode(work_zip({"memos/memos.json": [said, {**said, "target": "top002", "done": True}], "sets/no.json": {**SET, "id": "no"}})))
    for url in run_server(tmp_path / "rigged", {"AVATAR_SETS_DIR": str(sets), "AVATAR_OUTPUT_DIR": str(out),
                                                "AVATAR_USER_MOTIONS_DIR": str(motions),
                                                "AVATAR_ITEM_DRAFTS_DIR": str(tmp_path / "items"),
                                                "AVATAR_OUTFIT_DRAFTS_DIR": str(tmp_path / "outfit_drafts"), "AVATAR_CHECK_IGNORES": str(tmp_path / "ignores.json")}):
        done = subprocess.run(["node", str(ROOT / "tests" / "viewer_work.js"), url, str(zip_path), str(memo_path)],
                              capture_output=True, text=True, cwd=ROOT)
        assert done.returncode == 0, done.stderr[-3000:]
        got = json.loads(done.stdout)
    assert got["errors"] == [], got["errors"]
    assert got["first"] == {"open": True, "items": ["작업 내보내기", "작업 불러오기…"], "says": 2, "recent": ["아직 내보낸 것이 없습니다"]}
    assert got["memoItems"] == ["메모 보기", "메모 내보내기", "메모 불러오기"]
    assert got["memo"] == {"rows": [["상의 top001 · 한 다리 들기", False], ["상의 top002 · 한 다리 들기", True]], "count": "메모 1", "meta": "불러온 메모 2개 · 할 것 1개 · 처리함 1개", "done": "처리함 1개"}, got["memo"]
    assert "메모 2개를 불러왔습니다" in got["toasts"] and not (sets / "no.json").exists()
    assert got["afterExport"]["open"] is False
    first, saved = sorted(out.glob("work-*.zip"))  # (the export, then what was here before the zip came in)
    import zipfile as zf
    for made in (first, saved):
        assert {f"user_motions/v2/{HI}.json", "sets/couple.json"} <= set(zf.ZipFile(made).namelist())
    assert len(got["second"]["recent"]) == 1 and got["second"]["recent"][0].startswith("작업 · work-"), got["second"]
    assert got["shut"]["open"] is False
    d = got["dialog"]
    assert d["meta"].startswith("work-2026-12-07_01.zip · 만든 때 2026-12-07 10:00"), d["meta"]
    assert "카탈로그 버전이 달라 아이템 움직임 설정과 만들던 모션은 불러오지 않습니다" in d["warn"], d["warn"]
    assert d["groups"] == [
        {"group": "accessory", "title": "악세사리·바디템 움직임 설정", "counts": "불러올 수 없음 1"},
        {"group": "motion", "title": "내가 만든 모션", "counts": "새로 추가 1 · 파일의 내용으로 바뀜 1"},
        {"group": "making", "title": "만들던 모션", "counts": "불러올 수 없음 1"},
        {"group": "set", "title": "세트", "counts": "새로 추가 1 · 파일의 내용으로 바뀜 1"}], d["groups"]
    assert d["ok"] == ["불러오기", False]
    assert f"불러왔습니다: 모션 2 · 세트 2. 이전 작업은 {saved.name}에 저장했습니다" in got["toasts"], got["toasts"]
    assert sorted(p.name for p in (motions / "v2").glob("*.json")) == [f"{HI}.json", f"{NOD}.json"]
    assert motion_v2.mine(HI)["label"] == "배고픔" and [t["label"] for t in motion_v2.trashed()] == ["내 배고픔"]
    assert [sorted(v) for v in got["v2"]] == [["내 배고픔"], ["끄덕", "배고픔"]], got["v2"]  # (shown with no reload)
    assert sorted(got["sets"]) == [["couple", "다른 커플"], ["solo", "혼자"]]


def test_only_this_servers_page_may_import_and_the_app_does_not_leave_it_out(server):  # noqa: F811
    """Taking a work in writes the designer's settings: JSON from this server's own page only (as 모션 만들기's POSTs),
    and the app keeps it (not in APP_LEFT_OUT)."""
    port = server.base.rsplit(":", 1)[1]
    for path in ("/api/import/work/check", "/api/import/work"):
        assert path in studio_server.MOTION_POSTS and not path.startswith(studio_server.APP_LEFT_OUT)
        status, _ = _raw(server, "POST", path, b'{"zip": "x"}',
                         {"Content-Type": "application/json", "Origin": "http://evil.example"})
        assert status == 403
        status, _ = _raw(server, "POST", path, b'{"zip": "x"}', {"Content-Type": "text/plain"})
        assert status == 415
        status, answer = _raw(server, "POST", path, b'{"zip": "x"}',
                              {"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{port}"})
        assert status == 400 and "작업 zip이 아닙니다" in answer["error"], answer
    status, answer = _raw(server, "GET", "/api/export/recent")
    assert status == 200 and isinstance(answer["exports"], list)
