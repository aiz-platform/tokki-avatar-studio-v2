"""What is worn on the head, the face, the back or in a hand looked at on the avatar (pipeline/worn_check.py), and a 시안's state by it."""
import json

import outfit_drafts as od
import pytest
import worn_check
from catalog_model import Catalog


def svg(body):
    return f'<svg width="200" height="280" viewBox="0 0 200 280" xmlns="http://www.w3.org/2000/svg">{body}</svg>'


def drawn(tmp_path, slot, base, key, body):
    """The kinds found in an item drawn so, worn as that base."""
    f = tmp_path / "drawing.svg"
    f.write_text(svg(body))
    return {f["kind"] for f in worn_check.look(od.stand_in(Catalog(), slot, base, {key: f}), slot, base)}


@pytest.mark.parametrize("slot,base,key,good,bad,kind", [
    ("headitem", "headitem001", "headitem", '<circle cx="130" cy="70" r="12"/>', '<circle cx="78" cy="103" r="9"/>', "눈을 가림"),
    ("headitem", "headitem001", "headitem", '<circle cx="130" cy="70" r="12"/>', '<path d="M88 112H110V128H88Z"/>', "입을 가림"),
    ("headwear", "headwear003", "hat", '<path d="M40 30H160V88H40Z"/>', '<path d="M70 50H125V88H70Z"/>', "모자 밖 머리"),
    ("bddeco", "item011", "front_bddeco", '<path d="M60 192H84V212H60Z"/>', '<path d="M10 192H40V212H10Z"/>', "손에서 떨어짐"),
    ("bditem", "backitem003", "back_bditem", '<path d="M40 150H160V190H40Z"/>', '<path d="M92 160H106V180H92Z"/>', "거의 안 보임"),
    ("bditem", "backitem003", "back_bditem", '<path d="M40 150H160V190H40Z"/>', '<path d="M0 150H160V190H0Z"/>', "캔버스 밖"),
    ("headitem", "headitem001", "headitem", '<circle cx="130" cy="70" r="12"/>', '<circle cx="130" cy="70" r="12"/><circle cx="160" cy="70" r=".4"/>', "떨어진 조각"),
    # (a ring whose hole the head does not fill: the background in it)
    ("headitem", "headitem001", "headitem", '<circle cx="150" cy="40" r="6"/>', '<path fill-rule="evenodd" d="M150 40H170V60H150ZM159 49V51H161V49Z"/>', "입은 틈"),
])
def test_what_is_wrong_is_found_and_what_is_right_is_not(slot, base, key, good, bad, kind, tmp_path):
    assert kind not in drawn(tmp_path, slot, base, key, good)
    assert kind in drawn(tmp_path, slot, base, key, bad)


def test_a_layer_its_base_has_not_is_worn_all_the_same(tmp_path):
    """beard001's layer is beard in one catalog and beard_rear in another: a beard drawn as the other was left out."""
    f = tmp_path / "drawing.svg"
    f.write_text(svg('<path d="M80 124H118V134H80Z"/>'))
    for key in ("beard", "beard_rear"):
        here = od.stand_in(Catalog(), "beard", "beard001", {key: f})
        assert [l.layer_key for l in here.layers({"beard": "beard001"}) if l.slot == "beard"] == [key]


def test_what_was_never_drawn_is_not_said_to_be_fine():
    with pytest.raises(RuntimeError, match="not drawn"):
        worn_check.look(od.stand_in(Catalog(), "beard", "beard001", {}), "beard", "beard001")


def test_one_not_looked_at_by_this_check_is_not_ready(tmp_path, monkeypatch):
    monkeypatch.setenv("AVATAR_OUTFIT_DRAFTS_DIR", str(tmp_path))
    key, v = od.add({"slot": "beard", "name": "a", "base": "beard001"})
    od._going.clear()
    at = tmp_path / key / f"v{v}"
    (at / "found.json").write_text("[]")  # (as it was left before there was a check)
    assert od.read(key)["state"] == "stopped"
    with pytest.raises(ValueError, match="점검이 끝난"):
        od.confirm({"key": key, "v": v, "on": True})
    (at / "checked.json").write_text(json.dumps({"worn": worn_check.VERSION}))
    assert od.read(key)["state"] == "ready" and od.confirm({"key": key, "v": v, "on": True}) == {"confirmed": v}


def test_a_gap_decided_to_be_no_fault_is_not_counted_and_says_why():
    gap = {"kind": "틈", "pose": "팔짱", "at": [109.5, 162.4], "area": 2.1}
    assert od.places([gap])[0]["known"]
    for other in ({"pose": "뒷짐"}, {"at": [90, 162]}, {"area": 9}):
        assert "known" not in od.places([{**gap, **other}])[0]
    assert "known" not in od.places([gap, {"kind": "살 조각", "pose": "팔짱", "at": [100, 180]}])[0]


def test_a_known_gap_stays_fine_with_a_memo_on_it(tmp_path):
    spots = od.places([{"kind": "틈", "pose": "팔짱", "at": [109.5, 162.4], "area": 2.1}])
    assert [n["ok"] for n in od._notes(tmp_path, spots)] == [True]
    (tmp_path / "notes.json").write_text(json.dumps([{"pose": "팔짱", "with": "", "ok": False, "says": [], "memo": "봐 주세요"}]))
    assert [(n["ok"], n["memo"]) for n in od._notes(tmp_path, spots)] == [(True, "봐 주세요")]
