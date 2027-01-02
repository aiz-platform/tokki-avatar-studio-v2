"""pipeline/item_make.py: an item's drawing changed by a list of edits."""
import re

import pytest

import item_make
import outfit_drafts
from catalog_model import Catalog
from svg_flatten import flatten

CATALOG = Catalog()


def layers(slot, item):
    return [(x.layer_key, x.svg.read_text()) for x in sorted(CATALOG.item_layers(slot, item), key=lambda x: x.band)]


def edit(op, shape, **more):
    return {"op": op, "layer": "", "shape": shape, "d": "", "fill": "", "opacity": 1, "width": 0, "dx": 0, "dy": 0, "tint": False, **more}


def drawn(svg):
    return [{k: v for k, v in p.items() if k != "ids"} for p in flatten(svg)[0]]


def test_no_edit_leaves_every_item_that_can_be_a_base_as_it_is():
    seen = 0
    for slot, spec in CATALOG.slots.items():
        if CATALOG.kind(slot) != "asset" or slot in ("emoji", "faceexpression"):
            continue
        for item in spec["items"]:
            was = layers(slot, item["id"])
            try:
                for _, svg in was:
                    outfit_drafts.clean_svg(svg)
            except ValueError:
                continue  # (a mask, a blur, another canvas: not a base)
            now = item_make.apply_edits(was, [])
            assert [(k, drawn(s)) for k, s in now] == [(k, drawn(s)) for k, s in was], item["id"]
            assert "ns0:" not in "".join(s for _, s in now)
            seen += 1
    assert seen > 340


def test_what_is_not_named_stays_and_ids_are_kept():
    was = layers("headwear", "headwear010")
    shapes = item_make.shapes_of(was)
    edits, fixes = item_make.clean_edits({"edits": [
        edit("redraw", 1, d="M50 90 C50 30 146 30 146 92 Z"), edit("add", 1, layer="hat", d="M60 60L140 60L140 66L60 66Z", fill="#ffffff"),
        edit("add", 1, layer="hat", d="M60 70L140 70", fill="#112233", width=3)]}, shapes)
    assert not fixes
    now = drawn(item_make.apply_edits(was, edits)[0][1])
    old = drawn(was[0][1])
    assert now[0]["element_id"] == "hat" and now[0]["fill"] == old[0]["fill"] and now[0]["d"] != old[0]["d"]
    assert (now[1]["fill"], now[2]["stroke"], now[2]["fill"]) == ("#FFFFFF", "#112233", "none")  # (in the order answered)
    assert now[3:] == old[1:]


def test_a_shape_goes_over_one_added_before_it():
    was = layers("top", "top003")
    new = lambda over, fill, d="M90 150L110 150L110 160Z": edit("add", over, layer="top", d=d, fill=fill)  # noqa: E731
    edits, fixes = item_make.clean_edits({"edits": [new(1, "#000001"), new(1, "#000002"), new(2, "#000003"), new(3, "#bad", "x"), new(5, "#000005"), new(4, "#000006")]},
                                         item_make.shapes_of(was))
    assert len(fixes) == 2  # (the one that cannot be read, and the one over it)
    assert [p["fill"] for p in drawn(item_make.apply_edits(was, edits)[0][1])][1:] == ["#000001", "#000003", "#000006", "#000002"]


def test_a_line_is_painted_by_its_stroke():
    svg = '<svg width="200" height="280" viewBox="0 0 200 280" fill="none" xmlns="http://www.w3.org/2000/svg"><path id="a" d="M1 1L9 9" stroke="#000000" stroke-opacity="0.15"/><path d="M1 1L9 9L1 9Z" fill="#FF0000"/></svg>'
    got = drawn(item_make.apply_edits([("top", svg)], item_make.clean_edits({"edits": [edit("fill", 1, fill="#00FF00", opacity=0.5)]}, item_make.shapes_of([("top", svg)]))[0])[0][1])
    assert (got[0]["stroke"], got[0]["fill"], got[0]["opacity"], got[0]["stroke-opacity"]) == ("#00FF00", "none", "0.5000", "1")


@pytest.mark.parametrize("bad", [
    edit("fill", 99, fill="#FF0000"), edit("fill", 1, fill="url(#a)"), edit("redraw", 1, d="<script>"), edit("redraw", 1, d="M0 0L1e9 0Z"),
    edit("redraw", 1, d="M0 0L400 0Z"), edit("redraw", 1, d="M0 0" + "L1 1" * 2000), edit("add", 1, layer="nope", d="M0 0L9 9Z", fill="#FF0000"),
    edit("add", 1, layer="top", d="M0 0A5 5 0 0 0 9 9Z", fill="#FF0000"), edit("burn", 1), "x", None])
def test_an_edit_that_cannot_be_done_is_left_out_and_said(bad):
    shapes = item_make.shapes_of(layers("top", "top003"))
    edits, fixes = item_make.clean_edits({"edits": [bad, edit("fill", 1, fill="#00aaff")]}, shapes)
    assert [e["op"] for e in edits] == ["fill"] and len(fixes) == 1
    with pytest.raises(ValueError):
        item_make.clean_edits({"edits": [bad]}, shapes)


def test_nothing_left_is_refused():
    was = layers("top", "top003")
    with pytest.raises(ValueError):
        item_make.apply_edits(was, item_make.clean_edits({"edits": [edit("remove", 1)]}, item_make.shapes_of(was))[0])


def test_the_shapes_told_are_short():
    for s in item_make.shapes_of(layers("hair", "hair020")):
        assert s["tint"] and not re.search(r"\.\d\d", s["d"])
