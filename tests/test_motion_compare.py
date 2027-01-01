"""모션 전후 비교 (tools/pose_rig_lab/motion_compare.py): a page changed on purpose, what it must name and what it must not."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
import motion_compare  # noqa: E402

ITEMS = ["top/top001", "bottom/bottom001", "shoes/shoes001"]


def changed(tmp_path, *swaps, items=ITEMS):
    """The page with each (old, new) put in, against the page: {item: its line}."""
    text = motion_compare.PAGE.read_text()
    for old, new in swaps:
        assert old in text, old
        text = text.replace(old, new, 1)
    after = tmp_path / "after.html"
    after.write_text(text)
    results, shots = motion_compare.compare(motion_compare.PAGE, after, items)
    return {r["item"]: r for r in results}, shots


def test_a_motion_changed_a_little_is_named_and_no_other(tmp_path):
    got, shots = changed(tmp_path, ("ry: T([[0, 0], [10, 0.6]", "ry: T([[0, 0], [10, 1.6]"))
    assert {i: [(c["motion"], c["kind"]) for c in r["changed"]] for i, r in got.items()} == {i: [("nod", "move")] for i in ITEMS}
    assert all(c["area"] > motion_compare.SEEN for r in got.values() for c in r["changed"])
    assert list(shots) == ["nod"]
    folded = motion_compare.fold(got.values())
    assert [(c["motion"], c["items"], c["meant"]) for c in folded] == [("nod", ITEMS, False)]
    assert [c["meant"] for c in motion_compare.fold(got.values(), ["nod"])] == [True]


def test_a_change_of_one_frame_between_those_drawn_is_named(tmp_path):
    """(every third frame is drawn: the poses of all of them are compared)"""
    got, _ = changed(tmp_path, ("head: T([[0, 0], [8, 1.5], [22, 1.5], [34, 0], [48, 0]])", "head: T([[0, 0], [8, 1.5], [9, 1.5], [10, 4], [11, 1.5], [22, 1.5], [34, 0], [48, 0]])"), items=ITEMS[:1])
    assert [(c["motion"], c["frames"], c["frame"]) for c in got["top/top001"]["changed"]] == [("nod", 1, 10)]


def test_what_is_drawn_otherwise_in_the_same_poses_is_named(tmp_path):
    """The raised arms no longer over the head: no fault 모션 점검 knows."""
    got, _ = changed(tmp_path, (' auto_celebrate: ["LR", 6, 81],', ""), items=ITEMS[:1])
    assert [c["motion"] for c in got["top/top001"]["changed"]] == ["auto_celebrate"]


def test_only_the_outfit_whose_data_changed_is_drawn(tmp_path):
    at = motion_compare.PAGE.read_text()
    piece = at[at.index('{"id": "top/top001"'):]
    colour = re.search(r'"#[0-9A-Fa-f]{6}"', piece)[0]
    old = piece[:piece.index(colour) + len(colour)]
    got, _ = changed(tmp_path, (old, old[:-len(colour)] + '"#00FF00"'))
    assert got["top/top001"]["changed"] and {i: r.get("same") for i, r in got.items() if i != "top/top001"} == {i: True for i in ITEMS[1:]}


def test_a_one_piece_outfit_and_a_special_one_are_worn_to_be_compared(tmp_path):
    """(the other places emptied after it took it off again: 2026-12-30 to 2027-01-01 each was compared as nothing worn)"""
    text, swaps = motion_compare.PAGE.read_text(), []
    for start in ('{"id": "top/setup044"', "const SPITEMS_V2 = "):
        piece = text[text.index(start):]
        colour = re.search(r"#[0-9A-Fa-f]{6}", piece)[0]
        old = piece[:piece.index(colour) + 7]
        swaps.append((old, old[:-7] + "#00FF00"))
    got, _ = changed(tmp_path, *swaps, items=["setup/setup044", "spitem/spitem001", "setup/setup057"])
    assert {i: bool(r.get("changed")) for i, r in got.items()} == {"setup/setup044": True, "spitem/spitem001": True, "setup/setup057": False}


def test_a_page_the_same_but_for_its_code_shows_no_change_and_an_outfit_not_there_is_told(tmp_path):
    got, _ = changed(tmp_path, ("let bodyOnly = false;", "let bodyOnly = false;  // same"), items=[*ITEMS, "top/top999"])
    assert [r.get("changed") for r in got.values()] == [[], [], [], None] and "없는 옷" in got["top/top999"]["error"]


def test_a_motion_taken_away_is_named(tmp_path):
    got, _ = changed(tmp_path, ('  nod: { label: "끄덕끄덕"', '  nod2: { label: "끄덕끄덕"'), items=ITEMS[:1])
    assert sorted((c["motion"], c["kind"]) for c in got["top/top001"]["changed"]) == [("nod", "gone"), ("nod2", "new")]


def test_what_is_only_written_otherwise_is_no_change_once_every_frame_is_looked_at(tmp_path):
    after = tmp_path / "after.html"
    text = motion_compare.PAGE.read_text()
    at = "function rigSvg(st) {"
    assert at in text
    after.write_text(text.replace(at, "function rigSvg(st) { return rigSvg0(st) + ' '; }\nfunction rigSvg0(st) {", 1))
    for step in (3, 1):
        (r,), _ = motion_compare.compare(motion_compare.PAGE, after, ITEMS[:1], step, motions=["nod", "auto_sorry"])
        assert [c["area"] for c in r["changed"]] == ([0] * len(r["changed"]) if step == 3 else []) and (r["changed"] if step == 3 else r["written"] == 2)
        assert not any(c["seen"] for c in motion_compare.fold([r]))
