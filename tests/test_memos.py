"""메모 (pipeline/memos.py): the designer's words on an outfit's pose or a motion's frame, in one list, and to another
studio and back in the work zip."""
import base64
import io
import sys
import zipfile
from pathlib import Path

import memos
import outfit_drafts
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import studio_server  # noqa: E402


@pytest.fixture
def desks(tmp_path, monkeypatch, work_folders):
    """Two people's studios: at(who) makes one of them this one."""
    monkeypatch.setattr(studio_server, "OUTPUT_DIR", tmp_path / "output")
    return lambda who: monkeypatch.setenv("AVATAR_OUTFIT_DRAFTS_DIR", str(tmp_path / who))


def sent():
    """This studio's memos as the work zip holds them, as the other's import sends it."""
    made = studio_server.export_work()
    raw = (studio_server.OUTPUT_DIR / made["path"].split("/")[1]).read_bytes()
    return [f for f in made["files"] if f.startswith(("manifest", "memos/"))], zipfile.ZipFile(io.BytesIO(raw)), {"zip": base64.b64encode(raw).decode()}


def states(body):
    return [(e["name"], e["state"]) for e in studio_server.work_import_check(body)["entries"] if e["group"] in ("memo", "kept")]


def test_memos_go_to_the_developer_and_what_is_done_comes_back(desks):
    desks("designer")
    outfit_drafts.note({"key": "top001", "pose": "동작01", "with": "", "memo": "소매 끝이 어긋나 보여요", "worn": "bottom/bottom002"})
    memos.save({"motion": "dance_combo", "label": "춤 이어 추기", "frame": 79, "worn": ["setup/setup027"], "memo": "손이 비쳐 보여요\n허리에서"})
    assert [m["id"] for m in memos.listed()] == ["outfit/top001/동작01/", "motion/dance_combo/79"]
    files, z, body = sent()
    assert files == ["manifest.json", "memos/memos.json", "memos/메모.md"]
    words = z.read("memos/메모.md").decode()
    assert "## 모션 춤 이어 추기 (`dance_combo`) 79프레임" in words and "  > 손이 비쳐 보여요\n  > 허리에서" in words and "## 옷 top001, 동작01" in words

    desks("developer")
    assert [s for _, s in states(body)] == ["new", "new"]
    assert studio_server.work_import_apply(body)["added"]["memo"] == 2
    assert [s for _, s in states(body)] == ["same", "same"]
    assert outfit_drafts.item_memos() == {"top/top001": 1}  # (its 아이템's badge)
    for m in memos.listed():
        memos.set_done({"id": m["id"], "done": True})
    assert outfit_drafts.item_memos() == {}
    _, z, back = sent()
    assert "##" not in z.read("memos/메모.md").decode()  # (nothing left to do)

    desks("designer")
    assert states(back) == [("top001 동작01: 소매 끝이 어긋나 보여요 (처리함)", "new"), ("춤 이어 추기 79프레임: 손이 비쳐 보여요 허리에서 (처리함)", "new")]
    studio_server.work_import_apply(back)
    assert [m["done"] for m in memos.listed()] == [True, True]
    memos.save({"motion": "dance_combo", "label": "춤 이어 추기", "frame": 79, "worn": [], "memo": "아직 조금 보여요"})
    assert [m["done"] for m in memos.listed()] == [False, True]  # (said again: to do again)
    assert states(back)[0][1] == "same" and states(back)[1][1] == "differs"  # (the zip's takes its place)
    memos.save({"motion": "dance_combo", "label": "춤 이어 추기", "frame": 79, "worn": [], "memo": " "})
    assert len(memos.listed()) == 1


@pytest.mark.parametrize("wrong", [
    {"motion": "../x"}, {"label": "<b>"}, {"frame": -1}, {"frame": True}, {"worn": ["../../x"]}, {"worn": "top/top001"}, {"memo": "x" * 1001}, {"memo": None}])
def test_a_memo_of_the_wrong_form_is_refused(desks, wrong):
    desks("me")
    with pytest.raises(ValueError):
        memos.save({"motion": "disco", "label": "디스코", "frame": 3, "worn": [], "memo": "x", **wrong})
    assert memos.listed() == []


def test_a_zips_memo_that_cannot_be_read_is_left_out(desks):
    desks("me")
    good = {"kind": "motion", "target": "disco", "label": "디스코", "place": 3, "worn": [], "memo": "x", "done": False}
    said = memos.against([good, {**good, "target": "../../x"}, {**good, "kind": "outfit", "target": "../x", "place": "대기", "with": ""}, 3])
    assert [s for _, _, s, _, _ in said] == ["new", "skip", "skip", "skip"]


def test_the_developers_answer_comes_back_and_goes_when_it_is_said_again(desks):
    desks("designer")
    here = lambda text: memos.save({"motion": "disco", "label": "디스코", "frame": 3, "worn": [], "memo": text})  # noqa: E731
    here("팔이 빨라요")
    outfit_drafts.note({"key": "top001", "pose": "동작01", "with": "", "memo": "소매", "worn": ""})
    _, _, body = sent()
    desks("developer")
    studio_server.work_import_apply(body)
    for m in memos.listed():
        memos.set_done({"id": m["id"], "done": False, "answer": " 어느 팔인가요? "})
    _, z, back = sent()
    assert z.read("memos/메모.md").decode().count("- 개발자의 답: 어느 팔인가요?") == 2
    with pytest.raises(ValueError):
        memos.set_done({"id": "motion/disco/3", "done": True, "answer": "x" * 201})

    desks("designer")
    memos.set_done({"id": "motion/disco/3", "done": True})
    assert {s for _, s in states(back)} == {"new"}
    studio_server.work_import_apply(back)
    assert {m["id"]: (m["done"], m["answer"]) for m in memos.listed()} == {
        "motion/disco/3": (True, "어느 팔인가요?"), "outfit/top001/동작01/": (False, "어느 팔인가요?")}  # (what I marked stays)
    assert {s for _, s in states(back)} == {"same"} and {s for _, s in states(body)} == {"same"}  # (an older zip takes no answer away)
    memos.set_done({"id": "motion/disco/3", "done": True, "answer": "왼팔"})
    assert dict(states(back))["디스코 3프레임: 팔이 빨라요 · 답: 어느 팔인가요?"] == "differs"
    here("왼팔이요")
    outfit_drafts.note({"key": "top001", "pose": "동작01", "with": "", "memo": "소매 끝", "worn": ""})
    assert [(m["done"], m["answer"]) for m in memos.listed()] == [(False, "")] * 2


FOUND = {"motion": "disco", "frame": 3, "kind": "swap", "says": "폭 2.6의 조각이 비쳐 보입니다", "worn": ["top/top001", "bottom/bottom002"]}


def test_a_finding_said_fine_goes_in_the_zip_and_only_what_is_new_comes_in(desks):
    desks("designer")
    memos.keep({**FOUND, "on": True})
    memos.keep({**FOUND, "kind": "speed", "on": True})
    assert [f["worn"] for f in memos.kept()] == [["bottom/bottom002", "top/top001"], []]  # (a joint's speed: in any outfit)
    files, _, body = sent()
    assert files == ["manifest.json", "memos/kept.json"]
    desks("developer")
    memos.keep({**FOUND, "on": True})
    assert states(body) == [("모션 점검에서 괜찮다고 한 것 2개", "new")]
    assert studio_server.work_import_apply(body)["added"]["kept"] == 1 and len(memos.kept()) == 2
    assert states(body)[0][1] == "same"
    memos.keep({**FOUND, "on": False})
    assert [f["kind"] for f in memos.kept()] == ["speed"]


@pytest.mark.parametrize("wrong", [{"motion": "../x"}, {"frame": True}, {"kind": "<b>"}, {"says": "<b>"}, {"says": "x" * 201}, {"worn": ["../x"]}, {"on": None}])
def test_a_finding_of_the_wrong_form_is_refused(desks, wrong):
    desks("me")
    with pytest.raises(ValueError):
        memos.keep({**FOUND, "on": True, **wrong})
    assert memos.kept() == []
    assert memos.kept_new([3, {**FOUND, **wrong}])[0] == (1 if "on" in wrong else 0)


def test_the_memos_alone_go_out_and_come_in(desks):
    desks("designer")
    with pytest.raises(ValueError, match="내보낼 메모가 없습니다"):
        studio_server.export_work(only_memos=True)
    say = lambda text: memos.save({"motion": "disco", "label": "디스코", "frame": 3, "worn": [], "memo": text})  # noqa: E731
    say("팔이 빨라요")
    studio_server.save_top_fit({"item": "top/top001", "fit": {"length": "tuck"}})
    made = studio_server.export_work(only_memos=True)
    assert made["path"].split("/")[1].startswith("memo-") and made["files"] == ["manifest.json", "memos/memos.json", "memos/메모.md"]
    whole = sent()[2]  # (all of the designer's work: its memos alone are taken)

    desks("developer")
    studio_server.save_top_fit({"item": "top/top001", "fit": {}})
    got = studio_server.work_import_apply({**whole, "only": "memos"})
    assert {g: n for g, n in got["added"].items() if n} == {"memo": 1} and got["backup"] is None
    assert studio_server.top_fits() == {} and [m["memo"] for m in memos.listed()] == ["팔이 빨라요"]
    say("다른 말")
    got = studio_server.work_import_apply({**whole, "only": "memos"})  # (mine gives way: saved first)
    assert got["backup"].split("/")[1].startswith("memo-") and [m["memo"] for m in memos.listed()] == ["팔이 빨라요"]
