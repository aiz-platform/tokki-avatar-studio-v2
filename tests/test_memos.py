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
def desks(tmp_path, monkeypatch):
    """Two people's studios: at(who) makes one of them this one."""
    monkeypatch.setattr(studio_server, "OUTPUT_DIR", tmp_path / "output")
    return lambda who: monkeypatch.setenv("AVATAR_OUTFIT_DRAFTS_DIR", str(tmp_path / who))


def sent():
    """This studio's memos as the work zip holds them, as the other's import sends it."""
    made = studio_server.export_work(pick={"motions": [], "groups": ["memos"]})
    raw = (studio_server.OUTPUT_DIR / made["path"].split("/")[1]).read_bytes()
    return made["files"], zipfile.ZipFile(io.BytesIO(raw)), {"zip": base64.b64encode(raw).decode()}


def states(body):
    return [(e["name"], e["state"]) for e in studio_server.work_import_check(body)["entries"]]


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
    assert states(back)[0][1] == "same" and states(back)[1][1] == "differs"  # (mine stays unless chosen)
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
