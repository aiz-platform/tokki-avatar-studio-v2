"""시안 (pipeline/outfit_drafts.py, tools/pose_rig_lab/draft.py, catalog/studio/drafts.js): a designer's SVG uploaded."""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "tools"), str(ROOT / "tools" / "pose_rig_lab"), str(ROOT / "tests")]
import outfit_drafts as od  # noqa: E402
from studio_fixtures import run_server, store  # noqa: E402, F401

ASSETS = ROOT / "tests" / "fixtures" / "catalog" / "assets"
DRAWN = next((ASSETS / "top").glob("top001.*.svg")).read_text()
TROUSERS = next((ASSETS / "bottom").glob("bottom003.*.svg")).read_text()
ELECTRON = ROOT / "app" / "node_modules" / "electron" / "dist" / "Electron.app" / "Contents" / "MacOS" / "Electron"


def svg(inside, box='viewBox="0 0 200 280"', head=""):
    return f'{head}<svg width="200" height="280" {box} fill="none" xmlns="http://www.w3.org/2000/svg">{inside}</svg>'


NEW = DRAWN.replace("</svg>", '<path d="M90 160H91V161Z" fill="#123456"/></svg>')  # (a drawing the catalog has not)
PATH = '<path d="M80 150L120 150L120 190Z" fill="#112233"/>'


@pytest.fixture
def drafts(tmp_path, monkeypatch):
    monkeypatch.setenv("AVATAR_OUTFIT_DRAFTS_DIR", str(tmp_path / "drafts"))
    monkeypatch.setattr(od, "_going", set())
    return tmp_path / "drafts"


def test_every_top_and_bottom_of_the_catalog_is_taken_as_it_is():
    for f in [*(ASSETS / "top").glob("*.svg"), *(ASSETS / "bottom").glob("*.svg")]:
        if f.stem.startswith("bottom012."):  # (over 2,000 points: refused, as the pipeline leaves it still)
            continue
        assert od.clean_svg(f.read_text()) == f.read_text(), f.name
        od._fits(f.parent.name, f.read_text())
    # (a frame's own clip, as Figma exports it: it cuts nothing)
    od.clean_svg(svg(f'<g clip-path="url(#clip0_1_2)">{PATH}</g><defs><clipPath id="clip0_1_2">'
                     '<rect width="200" height="280" fill="white"/></clipPath></defs>'))


@pytest.mark.parametrize("text,why", [
    ("", "비어"), ("<svg", "읽을 수 없"), ("<html/>", "SVG 파일이 아닙"),
    (svg(PATH, 'viewBox="0 0 24 24"'), "200 × 280"), (svg(""), "모양이 없"),
    (svg(PATH, head='<!DOCTYPE svg [<!ENTITY a "b">]>'), "선언"),
    (svg(PATH + "<script>alert(1)</script>"), "<script>"), (svg(PATH.replace("/>", ' onload="alert(1)"/>')), "onload"),
    (svg(PATH + '<image href="https://example.com/a.png"/>'), "이미지"), (svg(PATH + "<foreignObject/>"), "<foreignObject>"),
    (svg(PATH.replace("#112233", "url(#g)")), "그라데이션"), (svg(PATH.replace("#112233", '#1&quot;&gt;')), "fill 속성"),
    (svg(PATH.replace("/>", ' style="fill:url(https://example.com)"/>')), "style 속성"),
    (svg('<rect width="200" height="280" fill="#fff"/>' + PATH), "배경 사각형"),
    (svg(f'<g clip-path="url(#c)">{PATH}</g><defs><clipPath id="c"><rect width="20" height="20"/></clipPath></defs>'), "클리핑"),
    (svg(PATH.replace("M80 150", "M80 150" + "L1 2" * 7000)), "꼭짓점"), (svg(PATH) + " " * od.MAX_SVG, "1 MB")])
def test_what_is_not_plain_shapes_is_refused_saying_why(text, why):
    with pytest.raises(ValueError, match=re.escape(why)):
        od.clean_svg(text)


@pytest.mark.parametrize("slot,text,why", [
    ("top", svg(PATH.replace("/>", ' stroke="black"/>')), "Outline stroke"),
    ("top", svg(f'<g stroke="black" stroke-width="2">{PATH}</g>'), "Outline stroke"),  # (the line its group's)
    ("top", TROUSERS, "하의 목록"), ("bottom", DRAWN, "상의 목록"),
    ("top", svg(f'<g transform="translate(12 0)">{PATH}</g>'), "어긋나"), ("top", svg(f'<g transform="translate(0 -30)">{PATH}</g>'), "어긋나"),
    ("bottom", svg(f'<g transform="translate(0 50)">{PATH}</g>'), "어긋나"),
    ("top", svg('<path d="M10 L" fill="#112233"/>'), "읽을 수 없"), ("top", svg('<path d="M80 150H120V190Z"/>'), "보이는 모양")])
def test_a_top_or_a_bottom_that_cannot_be_worn_is_refused_as_it_comes(slot, text, why, drafts):
    with pytest.raises(ValueError, match=re.escape(why)):
        od.add({"slot": slot, "name": "a", "svg": text})
    assert not drafts.exists()
    od._fits("top", svg(PATH + '<path d="M90 150H110" stroke="black"/><path d="M90 160H110V165Z" fill="#fff" stroke="red" stroke-opacity="0"/>'))


def test_a_drafts_neck_is_told_as_the_pages_own_are():
    """A V neck kept open: the sleeve of a lifted arm came over it in a 시안 alone, once in the catalog it did not."""
    import draft
    page = (ROOT / "catalog" / "rig_test" / "index.html").read_text()
    find = lambda name, text: json.loads(re.search(rf"^const {name} = (.*?);(?:  //.*)?$", text, re.M)[1])  # noqa: E731
    top = next(i for i in find("PARTS_V2", page) if i["id"] == "top/top022")
    got = find("DRAFT", draft.page_with({"id": "top/top901", "items": [{**top, "id": "top/top901"}]}))
    assert got["necks"]["top/top901"] == find("NECKS_V2", page)["top/top022"]


def test_a_draft_its_versions_and_the_trash(drafts):
    key, v = od.add({"slot": "top", "name": "  초록  셔츠 ", "svg": DRAWN})
    assert (key, v) == ("top901", 1) and od.read(key)["state"] == "making" and od.read(key)["name"] == "초록 셔츠"
    assert (drafts / key / "v1" / "drawing.svg").read_bytes() == DRAWN.encode()  # (as uploaded)
    with pytest.raises(ValueError, match="점검이 끝난"):
        od.trash({"key": key})
    od._going.clear()
    assert od.read(key)["state"] == "stopped" and od.add({"key": key, "svg": DRAWN}) == (key, 2)
    od._going.clear()
    assert od.read(key)["versions"] == [1, 2] and od.read(key, 1)["v"] == 1 and od.again({"key": key, "v": 1}) == (key, 1)
    od._going.clear()
    assert od.trash({"key": key}) == [] and [p.name[:7] for p in (drafts / ".trash").iterdir()] == ["top901-"]
    assert od.add({"slot": "top", "name": "a", "svg": DRAWN})[0] == "top902"  # (a number is never used again)
    for bad in ("../top901", "top901/..", "bottom901", None, 3):
        with pytest.raises(ValueError):
            od.read(bad)
    for body in ({"slot": "hair", "name": "a", "svg": DRAWN}, {"slot": "top", "name": " ", "svg": DRAWN}, [], None):
        with pytest.raises(ValueError):
            od.add(body)


def test_a_making_that_fails_says_why_and_can_be_done_again(drafts):
    key, v = od.add({"slot": "bottom", "name": "바지", "svg": TROUSERS})

    class Proc:
        def __init__(self, cmd, **_):
            assert cmd[2:4] == ["bottom/bottom901", str(drafts / key / "v1" / "drawing.svg")], cmd
            self.stdout, self.stderr, self.returncode = io.StringIO(""), io.StringIO("Traceback\nValueError: no legs\n"), 1

        def wait(self):
            return self.returncode
    with pytest.raises(RuntimeError):
        od.make(key, v, lambda *a: None, popen=Proc)
    got = od.read(key)
    assert got["state"] == "failed" and "하의로 입히지 못했습니다" in got["error"] and "no legs" not in got["error"], got
    od.again({"key": key, "v": 1})
    assert od.read(key)["state"] == "making"


def test_the_places_shown_are_the_ones_big_enough_to_see():
    at = [100, 180]
    got = od.places([{"kind": "꺾임", "off": 0.7, "at": at, "pose": "동작01"}, {"kind": "꺾임", "off": 1.2, "at": at, "pose": "동작02"},
                     {"kind": "끊김", "area": 3, "at": [1, 2], "pose": "동작02"},
                     {"kind": "허리 틈", "at": at, "pose": "동작02", "bottom": "bottom/bottom001"},
                     {"kind": "옆선 턱", "at": at, "pose": "베이직", "bottom": "bottom/bottom001"},
                     {"kind": "옆선 턱", "at": at, "pose": "대기", "bottom": "bottom/bottom001"}])
    assert [(p["pose"], p["with"], len(p["at"]), p.get("also")) for p in got] == [
        ("동작02", "", 2, None), ("동작02", "bottom/bottom001", 1, None), ("베이직", "bottom/bottom001", 1, ["대기"])], got


def test_what_is_said_of_a_picture_is_kept_and_the_memos_go_to_the_developer(drafts):
    key = ready(drafts)
    at = {"key": key, "v": 1, "pose": "동작02", "with": "bottom/bottom001"}
    assert od.saved()[0]["count"] == 1
    od.note({**at, "ok": True})
    od.note({**at, "memo": " 허리가 벌어져요\n# 두 줄 "})
    got = od.saved()[0]
    assert (got["count"], got["memos"]) == (0, 1) and od.read(key)["notes"][0]["ok"], got
    name, data = od.memo_file(key)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        text = z.read("메모.md").decode()
        assert name == "memo_top901.zip" and z.read("v1.svg") == DRAWN.encode()
    assert "상의와 하의 사이로 배경이 보입니다 (위치 (100, 180))" in text and "  > 허리가 벌어져요\n  > # 두 줄\n" in text, text
    assert od.note({**at, "ok": False, "memo": ""}) == {"notes": []}
    with pytest.raises(ValueError, match="없습니다"):
        od.memo_file(key)
    for bad in ({"v": 2}, {"pose": "<b>"}, {"pose": 3}, {"with": "../x"}, {"with": None}, {"key": "../.."}, {"memo": "가" * 1001}, {"memo": 3}, {"ok": "yes"}):
        with pytest.raises(ValueError):
            od.note({**at, "memo": "a", **bad})


def test_an_upload_is_made_and_checked_for_real_and_again_with_a_piece_changed(drafts):
    """tools/pose_rig_lab/draft.py itself (some 15 s a time): a bottom of the catalog as a draft, then a calf's piece taken out."""
    key, v = od.add({"slot": "bottom", "name": "바지", "svg": next((ASSETS / "bottom").glob("bottom003.*.svg")).read_text()})
    od.make(key, v, lambda *a: None)
    first = od.read(key)
    assert first["state"] == "ready" and {i["id"] for i in first["items"]} >= {f"bottom/{key}", f"bottom/{key}#half"}, first["error"]
    calf = next(i for i, p in enumerate(next(x for x in first["items"] if x["id"].endswith("#half"))["pieces"]) if p["bone"] == "calfL")
    od.set_parts(key, v, f"bottom/{key}#half", {str(calf): {"from": "00000000", "paths": []}})
    od.make(*od.again({"key": key, "v": v}), lambda *a: None)
    then = od.read(key)
    assert then["state"] == "ready" and then["items"] == first["items"]
    assert len(then["places"]) > len(first["places"]), then["places"]  # (the leg's gap is seen: the change is what was checked)


@pytest.mark.skipif(not ELECTRON.exists(), reason="app/node_modules (cd app && npm install)")
def test_the_app_draws_the_checks_itself_as_node_and_chrome_do(monkeypatch, tmp_path):
    """app/page_script.js: the same bytes, with no node; a drawing that fails is not taken for nothing found."""
    from app_paths import page_script
    known = tmp_path / "known.json"
    known.write_text("[]")
    page = str(ROOT / "catalog" / "rig_test" / "index.html")
    asked = [("outline_poses.js", page, "bottom/bottom003"),
             ("combo_poses.js", page, "top/top001", '["bottom/bottom005"]', '["동작01", "춤 이어 추기@27"]', "4", "130", str(known))]

    def run(name, *args, **env):
        return subprocess.run([*page_script(name), *args], cwd=ROOT / "tools", env={**os.environ, **env}, capture_output=True)
    drawn = [run(*a) for a in asked]
    monkeypatch.setenv("AVATAR_PAGE_RUNNER", json.dumps([str(ELECTRON), str(ROOT / "app")]))
    for was, a in zip(drawn, asked):
        now = run(*a, PATH="/usr/bin:/bin")
        assert now.returncode == was.returncode == 0 and len(now.stdout) > 1000 and now.stdout == was.stdout, now.stderr[-2000:]
    assert run("outline_poses.js", page, "top/top777").returncode == 1
    assert run("../../tests/open_tab.js").returncode == 2  # (only those, by name)


SHOE_UNDER = """function rigSvg(st) {
  const legs = (order) => order.filter((id) => SHOE_SIDE[id] || SAMPLE_PANTS.includes(id)).join(), s = rigSvg0(st);
  if (document.readyState === "loading" || legs(st.order) === legs(down.order)) return s;  // (mcIds: not there yet)
  const box = document.createElementNS("http://www.w3.org/2000/svg", "svg"); box.innerHTML = s;
  for (const id of Object.keys(SHOE_SIDE).reverse()) { let g = box.querySelector(mcIds([id])); if (!g) return s; while (g.parentNode !== box) g = g.parentNode; box.prepend(g); }
  return box.innerHTML;
}
"""


@pytest.mark.skipif(not ELECTRON.exists(), reason="app/node_modules (cd app && npm install)")
def test_an_upload_is_checked_in_the_motions_too_in_the_app_as_well(monkeypatch, tmp_path):
    """draft.py moves(): bottom001 as a draft, on a page with the sample's shoe under its leg in some orders (as
    motion_check_faults.js): its ankles are found, as places to look at in a motion's frame; the page as it is has none."""
    sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
    import draft
    html = draft.PAGE.read_text()
    items = [{**i, "id": i["id"].replace("bottom001", "bottom901")} for i in json.loads(re.search(r"^const PARTS_V2 = (.*);", html, re.M)[1])
             if i["id"].split("#")[0] == "bottom/bottom001"]
    html = draft.page_with({"id": "bottom/bottom901", "name": "바지", "items": items, "parts": {}})
    now, old = tmp_path / "now.html", tmp_path / "old.html"
    now.write_text(html)
    old.write_text(html.replace("function rigSvg(", SHOE_UNDER + "function rigSvg0(", 1))
    assert old.read_text() != html, "the rule has moved"
    with ThreadPoolExecutor(2) as pool:
        none, found = pool.map(lambda page: draft.moves("bottom/bottom901", page), [now, old])
    assert none == [] and {(f["kind"], f["with"]) for f in found} == {("발목 길이가 바뀜", "top/top001"), ("모양이 튐", "top/top001")}, (none, found)  # (the shoe's edge, at once)
    spots = od.places(found)
    assert any(p["pose"].startswith("제자리 걷기@") for p in spots) and "움직이다가 신발 위 발목이 길어지거나 짧아집니다" in spots[0]["says"], spots  # (the whole shoe under: its shape too)
    monkeypatch.setenv("AVATAR_PAGE_RUNNER", json.dumps([str(ELECTRON), str(ROOT / "app")]))
    assert draft.moves("bottom/bottom901", old) == found


def test_the_pieces_changed_are_the_drafts_own_and_checked_again(drafts):
    import studio_server
    key = ready(drafts)
    at, piece = {"key": key, "v": 1, "item": f"top/{key}"}, {"from": "0123abcd", "paths": [{"d": "M0 0L1 1Z", "fill": "#112233"}]}
    od.note({"key": key, "v": 1, "pose": "동작02", "with": "bottom/bottom001", "ok": True})
    od.note({"key": key, "v": 1, "pose": "동작02", "with": "bottom/bottom001", "memo": "허리"})
    before = studio_server.PART_OVERRIDES.read_bytes()
    assert studio_server.save_draft_parts({**at, "pieces": {"0": piece}}) == {f"top/{key}": {"0": piece}}
    assert studio_server.PART_OVERRIDES.read_bytes() == before  # (never the catalog's outfits')
    assert od.again({"key": key, "v": 1}) == (key, 1) and od.read(key)["state"] == "making" and od.read(key)["items"]
    with pytest.raises(ValueError, match="점검이 끝난"):
        studio_server.save_draft_parts({**at, "pieces": {}})
    # the check done: the same finding stays fine, another in its place is to be looked at
    od._going.clear()
    found = drafts / key / "v1" / "found.json"
    one = {"kind": "허리 틈", "at": [100, 180], "pose": "동작02", "bottom": "bottom/bottom001"}
    found.write_text(json.dumps([one]))
    assert od.saved()[0]["count"] == 0
    found.write_text(json.dumps([one, {**one, "kind": "살 조각"}]))
    assert od.saved()[0]["count"] == 1
    with zipfile.ZipFile(io.BytesIO(od.memo_file(key)[1])) as z:
        assert json.loads(z.read("v1_parts.json")) == {f"top/{key}": {"0": piece}} and "v1_parts.json" in z.read("메모.md").decode()
    for bad in ({"item": "top/top001"}, {"item": "base/body"}, {"item": f"top/{key}#x"}, {"v": 2}, {"key": "../x"}, {"pieces": {"a": piece}},
                {"pieces": {"0": {**piece, "paths": [{"d": '"><script>'}]}}}, {"pieces": None}):
        with pytest.raises(ValueError):
            studio_server.save_draft_parts({**at, "pieces": {"0": piece}, **bad})
    assert studio_server.save_draft_parts({**at, "pieces": {}}) == {}


def catalog_with(tmp_path, monkeypatch, item, text):
    """The tests' catalog with one more top, drawn by the text."""
    folder = tmp_path / "catalog"
    folder.mkdir()
    for f in ASSETS.parent.iterdir():
        if f.name != "catalog.json":
            (folder / f.name).symlink_to(f)
    raw = json.loads((ASSETS.parent / "catalog.json").read_text())
    tops = raw["slots"]["top"]["items"]
    one = json.loads(json.dumps(next(i for i in tops if i["id"] == "top001")))
    one["id"], one["layers"][0]["assets"]["svg"] = item, "../new.svg"
    (tmp_path / "new.svg").write_text(text)
    tops.append(one)
    (folder / "catalog.json").write_text(json.dumps(raw))
    monkeypatch.setenv("AVATAR_CATALOG_DIR", str(folder))


def test_a_draft_confirmed_waits_for_the_catalog_and_becomes_its_item(drafts, tmp_path, monkeypatch):
    import studio_server
    key = ready(drafts, NEW)
    drawn, at = od.read(key)["svg"], {"key": key, "v": 1}
    own = json.loads((drafts / key / "v1" / "items.json").read_text())[0]["pieces"][0]["d"]
    for name in ("PART_OVERRIDES", "PART_HISTORY", "V2_ADDED", "V2_MADE"):
        monkeypatch.setattr(studio_server, name, tmp_path / f"{name}.json")
    built = []
    monkeypatch.setattr(studio_server, "build_rig_test", lambda: built.append(1))
    studio_server.V2_MADE.write_text('[{"id": "top/top001", "pieces": []}]')
    change = {"0": {"from": studio_server.piece_hash(own), "paths": []}}
    od.set_parts(key, 1, f"top/{key}", change)
    # not while a place is left to look at; then nothing of it changes but its memos
    with pytest.raises(ValueError, match="볼 곳 1개"):
        od.confirm({**at, "on": True})
    od.note({**at, "pose": "동작02", "with": "bottom/bottom001", "ok": True})
    (drafts / key / "v1" / "checked.json").write_text('{"rules": "another"}')  # (checked by other rules: again first)
    assert od.read(key)["old"] is True
    with pytest.raises(ValueError, match="다시 점검"):
        od.confirm({**at, "on": True})
    (drafts / key / "v1" / "checked.json").write_text(json.dumps({"rules": od.clothes_rules()}))
    assert od.confirm({**at, "on": True}) == {"confirmed": 1}
    for what in (lambda: od.add({"key": key, "svg": DRAWN}), lambda: od.again(at), lambda: od.set_parts(key, 1, f"top/{key}", {}),
                 lambda: od.trash(at), lambda: od.note({**at, "pose": "동작02", "with": "bottom/bottom001", "ok": False})):
        with pytest.raises(ValueError, match="확정한 시안"):
            what()
    od.note({**at, "pose": "대기", "with": "", "memo": "a"})
    assert od.confirm({**at, "on": False}) == {"confirmed": None} and od.confirm({**at, "on": True})
    # no such drawing in the catalog; then the catalog has it, its line ends another's
    with pytest.raises(ValueError, match="같은 SVG가 없습니다"):
        studio_server.adopt_draft(at)
    catalog_with(tmp_path, monkeypatch, "top038", "\ufeff" + drawn.replace("\n", "\r\n") + "\n")
    assert od.saved()[0]["match"] == ["top038"]
    studio_server.PART_OVERRIDES.write_text(json.dumps({"top/top038": {"1": change["0"]}}))
    with pytest.raises(ValueError, match="이미 저장한 조각 수정"):
        studio_server.adopt_draft(at)
    assert not studio_server.V2_ADDED.exists() and len(json.loads(studio_server.V2_MADE.read_text())) == 1 and not built
    studio_server.PART_OVERRIDES.unlink()
    assert studio_server.adopt_draft(at) == {"item": "top/top038"} and built == [1]
    made = json.loads(studio_server.V2_MADE.read_text())
    assert [i["id"] for i in made] == ["top/top001", "top/top038"] and key not in studio_server.V2_MADE.read_text()
    assert json.loads(studio_server.V2_ADDED.read_text()) == ["top/top038"]
    assert json.loads(studio_server.PART_OVERRIDES.read_text()) == {"top/top038": change}
    assert od.read(key)["adopted"] == "top/top038"
    with pytest.raises(ValueError, match="이미"):
        studio_server.adopt_draft(at)
    with pytest.raises(ValueError, match="이미"):
        od.confirm({**at, "on": False})
    assert od.trash(at) == []


# 의상 조정 on an outfit's own page: whether its menu is there, whose values it has, the pickers shut (what is looked at stays on)
OWN = {"top001": {"shown": True, "of": ["top"], "fixed": ["outfitSetup", "outfitV2"]},
       "shoes001": {"shown": False, "of": [], "fixed": ["outfitSetup", "outfitShoes"]},
       "socks001": {"shown": False, "of": [], "fixed": ["outfitSetup", "outfitSocks"]},
       "setup011": {"shown": True, "of": ["top", "bottom"], "fixed": ["outfitSetup", "outfitV2", "outfitV2Bottom"]},
       "spitem001": {"shown": False, "of": [], "fixed": ["outfitSetup"]}}


def test_a_catalogs_outfit_is_looked_at_and_given_memos_too(store, drafts):  # noqa: F811
    """The outfit picked in the list opens in every pose, a one-piece whole; its memo is kept apart from the 시안 and goes
    out as a zip; an outfit with no parts v2 is refused (tests/viewer_item_poses.js)."""
    for server in run_server(store, {"AVATAR_OUTFIT_DRAFTS_DIR": str(drafts)}):
        done = subprocess.run(["node", str(ROOT / "tests" / "viewer_item_poses.js"), server], capture_output=True, text=True, cwd=ROOT)
        assert done.returncode == 0, done.stderr[-3000:]
    out = json.loads(done.stdout)
    assert out["errors"] == [], out
    assert out["quick"] is True
    assert out["kinds"] == {"after": "의상", "under": ["상의", "하의", "양말", "신발"], "count": True, "beside": True, "across": 7}, out["kinds"]
    assert out["opened"] == {"tabs": ["edit", "saved"], "menu": "items", "note": True}, out["opened"]
    for key, name, fix in (("top001", "상의", {"item": "top/top001", "top": "top/top001", "shoes": ""}),
                           ("shoes001", "신발", {"shoes": "shoes/shoes001", "socks": "", "whole": "", "pieces": False}),
                           ("socks001", "양말", {"shoes": "none", "socks": "socks/socks001", "whole": "", "pieces": False}),
                           ("setup011", "셋업", {"item": "top/setup011", "top": "top/setup011", "shoes": "shoes/setup011"}),
                           ("spitem001", "스페셜", {"shoes": "", "socks": "", "whole": "spitem001", "pieces": False})):
        alone = name in ("셋업", "스페셜")
        assert out[key] == {"before": {"opens": False, "memo": None}, "after": {"opens": True, "memo": "메모 1"}, "upload": not alone,
                            "head": {"heads": ["포즈 11"], "picker": not alone, "drawn": 11},
                            "bar": {"title": key, "about": f"카탈로그의 {name}", "shown": []},
                            "large": [True, name in ("신발", "양말", "스페셜"), True], "fix": fix, "own": OWN[key]}, out[key]
    assert out["fitted"] is True
    assert od.item_memos() == {"setup/setup011": 1, "shoes/shoes001": 1, "socks/socks001": 1, "spitem/spitem001": 1, "top/top001": 1} and od.saved() == []
    name, data = od.memo_file("top001")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        assert name == "memo_top001.zip" and z.namelist() == ["메모.md"] and "  > 소매를 <b>봐 주세요" in z.read("메모.md").decode()
    pose = od.read("top001")["notes"][0]["pose"]
    assert od.note({"key": "top001", "pose": pose, "with": "", "memo": ""}) == {"notes": []} and "top/top001" not in od.item_memos()
    for body, why in (({"key": "top001", "pose": "대기", "with": "", "ok": True}, "저장할 내용"),
                      ({"key": "top899", "pose": "대기", "with": "", "memo": "a"}, "v2로 바꾸지 않은"),
                      ({"key": "../top001", "pose": "대기", "with": "", "memo": "a"}, "그 시안이 없습니다")):
        with pytest.raises(ValueError, match=why):
            od.note(body)


LAB = ROOT / "tools" / "pose_rig_lab"


FLAT = svg('<path d="M79 231H98V238H79Z" fill="#123456"/><path d="M102 231H121V238H102Z" fill="#123456"/>')


def plain(slot, name):
    """A pair of the page's as a designer uploads it: without the heights noted on its groups."""
    return re.sub(r' data-[a-z]+="[^"]*"', "", (LAB / f"{slot}_v2" / f"{name}.svg").read_text())


def knee(more=""):
    foot = ('<rect x="82.5" y="205" width="12.6" height="4.3" fill="#B06CE1"/><rect x="82.5" y="209.3" width="12.6" height="1.5" fill="white"/>'
            '<path d="M82.5 210.8V227C79 232 79 237.8 84 237.8H93C98 237.8 98 232 95.1 227V210.8Z" fill="#B06CE1"/>' + more)
    return svg(f'{foot}<g transform="matrix(-1 0 0 1 199.892 0)">{foot}</g>')


def test_shoes_and_socks_from_the_front_are_taken_as_they_are_drawn():
    """Every pair the page has, its notes taken off, comes out the same picture with the same height of its top; what is
    not two feet apart in their place is refused as it is uploaded; a long sock's bands are read by their heights."""
    sys.path.insert(0, str(LAB))
    import foot_drafts
    import numpy as np
    from outline_check import resvg_py
    from PIL import Image

    def drawn(text):
        png = resvg_py.svg_to_bytes(svg_string=text.replace('width="200" height="280"', 'width="800" height="1120"', 1))
        return np.asarray(Image.open(io.BytesIO(bytes(png))).convert("RGBA")).astype(int)
    for slot, note in (("shoes", "data-boot"), ("socks", "data-top")):
        for f in sorted((LAB / f"{slot}_v2").glob("*.svg")):
            was, now = f.read_text(), foot_drafts.feet(slot, od.clean_svg(plain(slot, f.stem)))
            tops = [float(re.search(rf'{note}="([\d.]+)"', t)[1]) for t in (was, now)]
            assert abs(tops[0] - tops[1]) < 0.5 and (np.abs(drawn(was) - drawn(now)).max(axis=2) > 40).sum() <= 2, (f.stem, tops)
    assert re.findall(r'data-[a-z]+="[^"]*"', foot_drafts.feet("socks", knee())) == ['data-top="226"', 'data-up="205 #B06CE1 209.3 #FFFFFF 210.8 #B06CE1"'] * 2
    left = '<path d="M80 226H97V238H80Z" fill="#123456"/>'
    for slot, text, why in (("shoes", svg(left), "모두 있어야"), ("shoes", svg(left + '<path d="M97 230H120V238H97Z" fill="#123456"/>'), "붙어 있습니다"),
                            ("shoes", svg(left + '<path d="M130 226H147V238H130Z" fill="#123456"/>'), "오른발의 자리"),
                            ("socks", knee('<circle cx="88" cy="216" r="3" fill="white"/>'), "단색이나 가로줄")):
        with pytest.raises(ValueError, match=why):
            od.add({"slot": slot, "name": "a", "svg": text})


@pytest.mark.parametrize("slot, name", [("shoes", "shoes001"), ("socks", "socks012")])
def test_a_pair_uploaded_is_worn_checked_and_becomes_the_catalogs(slot, name, drafts, tmp_path, monkeypatch):
    """Made and checked for real: nothing to look at in one that fits, a gap at the ankle in one too flat to reach it; then 반영 puts
    its drawing in the page's folder, never over another."""
    import studio_server
    made = [od.add({"slot": slot, "name": "a", "svg": text}) for text in (plain(slot, name), FLAT)]
    for key, v in made:
        od.make(key, v, lambda *a: None)
    good, flat = (od.read(key) for key, _ in made)
    assert (good["state"], good["places"]) == ("ready", []) and [i["id"] for i in good["items"]] == [f"{slot}/{slot}901"]
    assert any("신발과 다리 사이로 배경이 보입니다" in p["says"] for p in flat["places"]), flat["places"]
    with pytest.raises(ValueError, match="조각이 아닙니다"):
        od.set_parts(good["key"], 1, good["id"], {})
    monkeypatch.setattr(studio_server, "V2_FEET", tmp_path)
    monkeypatch.setattr(studio_server, "build_rig_test", lambda: None)
    monkeypatch.setattr(od, "in_catalog", lambda *_: [f"{slot}099"])
    (tmp_path / f"{slot}_v2").mkdir()
    to, at = tmp_path / f"{slot}_v2" / f"{slot}099.svg", {"key": good["key"], "v": 1}
    od.confirm({**at, "on": True})
    to.write_text("another")
    with pytest.raises(ValueError, match="이미 v2 그림이"):
        studio_server.adopt_draft(at)
    to.unlink()
    assert studio_server.adopt_draft(at) == {"item": f"{slot}/{slot}099"} and to.read_text() == good["items"][0]["svg"]


def test_a_piece_is_named_as_the_page_names_it():
    import studio_server
    page = (ROOT / "tools" / "pose_rig_lab" / "page.html").read_text()
    js = re.search(r"^const pieceHash = .*?\n.*?; \};", page, re.M | re.S)[0]
    d = "M0 0L10.5 -3C1 2 3 4 5 6Z"
    out = subprocess.run(["node", "-e", f"{js} console.log(pieceHash({json.dumps(d)}))"], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == studio_server.piece_hash(d)


def ready(drafts, drawn=DRAWN):
    """A draft made and checked, its pieces the page's own top001's."""
    page = (ROOT / "catalog" / "rig_test" / "index.html").read_text()
    items = json.loads(re.search(r"^const PARTS_V2 = (.*);", page, re.M)[1])
    key, v = od.add({"slot": "top", "name": "<b>셔츠</b>", "svg": drawn})
    od._going.clear()
    at = drafts / key / "v1"
    (at / "items.json").write_text(json.dumps([{**next(i for i in items if i["id"] == "top/top001"), "id": f"top/{key}"}]))
    (at / "found.json").write_text(json.dumps([{"kind": "허리 틈", "at": [100, 180], "pose": "동작02", "bottom": "bottom/bottom001"}]))
    (at / "checked.json").write_text(json.dumps({"rules": od.clothes_rules()}))
    return key


def test_a_draft_is_looked_at_in_every_pose(store, tmp_path, drafts):  # noqa: F811
    """The list's 「SVG 올리기」 and draft cells, the poses with the one to look at first, a picture large, the moves, an upload
    refused said on the page (tests/viewer_drafts.js)."""
    ready(drafts, NEW)
    (tmp_path / "bad.svg").write_text(svg(PATH + "<script>1</script>"))
    for server in run_server(store, {"AVATAR_OUTFIT_DRAFTS_DIR": str(drafts), "MOTION_AI": "fake"}):
        done = subprocess.run(["node", str(ROOT / "tests" / "viewer_drafts.js"), server, str(tmp_path / "bad.svg")],
                              capture_output=True, text=True, cwd=ROOT)
        assert done.returncode == 0, done.stderr[-3000:]
    out = json.loads(done.stdout)
    assert out["errors"] == [], out
    assert out["cells"] == [["✎말로 만들기"], ["+SVG 올리기"], ["<b>셔츠</b>시안볼 곳 1"]], out["cells"]
    (made, mine, _), (rest, _, catalog) = out["parts"]  # (apart from the catalog's own)
    assert made == "만든 아이템1개" and mine == 3 and rest.startswith("카탈로그") and catalog, out["parts"]
    assert out["title"] == "<b>셔츠</b>" and out["tab"] == "edit" and out["versions"] is True, out
    assert out["heads"] == ["움직이는 모습출시 전에 재생해 확인하세요", "볼 곳 1동그라미 친 곳을 확인해 주세요", "괜찮음 10"] and out["circles"] == 1 and out["drawn"] == 11, out
    assert "상의와 하의 사이로 배경이 보입니다" in out["look"] and "하의 bottom001" in out["look"], out["look"]
    assert out["plays"] == [4, True, True], out["plays"]  # (「재생」: in four motions, going on, the outfit looked at left as it was)
    assert out["large"] == {"open": True, "name": "턱 괴고 다리 차기 · 하의 bottom001", "next": "베이직", "closed": True, "whole": ["0 0 200 280", ["전체*", "확대"]],
                            "near": ["80 152 40 56", ["전체", "확대*"]], "then": ["0 0 200 280", []]}, out["large"]
    assert out["motion"] == {"look": 2, "name": "제자리 걷기 · 하의 bottom001", "spots": ["전체*", "확대", "앞 프레임"], "before": True, "back": True, "zoomed": ["전체", "확대*", "앞 프레임*"]}, out["motion"]
    assert out["memo"] == {"arrow": "턱 괴고 다리 차기 · 하의 bottom001", "caption": True, "link": "메모 1개 내보내기", "zip": "PK", "kept": "<i>허리</i>가 벌어져요"}, out["memo"]
    assert out["fine"] == {"heads": ["움직이는 모습출시 전에 재생해 확인하세요", "괜찮음 11"], "circles": 0, "cell": True}, out["fine"]
    # AI에게 맡기기: in that pose with that bottom, the piece by the place picked, the answer applied but not saved
    assert out["mended"] == {"pane": True, "pose": "동작02", "bottom": "bottom/bottom001", "bone": "torso", "slots": 0,
                             "fix": "scale", "edited": ["top/top901"], "fixed": 0}, out["mended"]
    assert out["confirm"] == {"before": True, "after": False, "says": True, "upload": True, "svg": NEW, "name": "<b>셔츠</b>.svg",
                              "ok": True, "cell": "<b>셔츠</b>시안반영 대기메모 1", "again": True}, out["confirm"]
    assert out["moves"] == {"worn": "top/top901", "name": "<b>셔츠</b>", "playing": "st_idle", "rules": False, "own": [False, True]}, out["moves"]
    assert "<script>" in out["refused"] and out["kept"] == 1, out


def test_every_item_given_is_checked_in_the_version_shown(monkeypatch):
    """Three hairs 확정 in a later version had their first alone checked (2027-01-02)."""
    monkeypatch.setenv("AVATAR_OUTFIT_DRAFTS_DIR", str(od.GIVEN))
    given = od.saved()
    assert len(given) >= 41 and [d["key"] for d in given if d["state"] != "ready"] == []


def test_what_was_found_is_mended_on_the_page(store, drafts):  # noqa: F811
    """「볼 곳 N개 AI로 고치기」: the fake AI's drawing looked at again for real, what came of it said (tests/viewer_draft_mend.js)."""
    shutil.copytree(od.GIVEN / "headwear905", drafts / "headwear905", ignore=shutil.ignore_patterns("v[2-9]"))  # (its first version alone: the next is the one mended)
    for server in run_server(store, {"AVATAR_OUTFIT_DRAFTS_DIR": str(drafts), "MOTION_AI": "fake"}):
        done = subprocess.run(["node", str(ROOT / "tests" / "viewer_draft_mend.js"), server], capture_output=True, text=True, cwd=ROOT, timeout=120)
        assert done.returncode == 0, done.stderr[-3000:]
    out = json.loads(done.stdout)
    assert out["errors"] == [] and out["button"] == "볼 곳 1개 AI로 고치기" and out["busy"], out
    assert out["says"].startswith("2번 고쳐 봤지만") and out["left"] == "볼 곳 1개 AI로 고치기", out  # (the fake's is another hat: thrown away)
    assert od.read("headwear905")["versions"] == [1]


def test_a_log_that_is_no_text_does_not_lose_the_check(monkeypatch):
    """The Mac app's Chromium writes bytes that are not UTF-8 to its log: what was found is still read (2026-12-27)."""
    import combo_check
    import outline_check
    says = "import sys; sys.stderr.buffer.write(b'log \\xc7 x'); print({!r})"
    runner = lambda out: lambda _: [sys.executable, "-c", says.format(out)]  # noqa: E731
    monkeypatch.setattr(outline_check, "page_script", runner('{"errors": [], "poses": {"가": 1}}'))
    assert outline_check.poses_of("page", "item") == {"가": 1}
    monkeypatch.setattr(combo_check, "page_script", runner('{"bottom": "b", "pose": "가", "drawn": "<g/>"}'))
    assert combo_check.drawn("item", {("b", "가")}) == {("b", "가"): "<g/>"}


# ---------------------------------------------------------------- a 시안 begun from an item of the catalog (베이스)
@pytest.fixture(scope="module")
def head_box():
    import catalog_rig
    from catalog_model import Catalog
    return catalog_rig.reference_head_box(Catalog())


def begun(slot, base):
    key, v = od.add({"slot": slot, "name": "변형", "base": base})
    od._going.clear()
    return key, od.layer_files(od.folder() / key, v)


# (what hangs on the base's number: a skirt cut as one, a hem let down, a bottom drawn again with fewer points; one with none of it)
@pytest.mark.parametrize("slot,base", [("bottom", "bottom004"), ("bottom", "bottom006"), ("bottom", "bottom012"), ("top", "top013")])
def test_a_copy_of_an_outfit_is_cut_as_its_base_is(slot, base, drafts):
    import draft
    made = {i["id"]: i for i in json.loads((ROOT / "tools" / "pose_rig_lab" / "made" / "parts_v2.json").read_text())}
    key, files = begun(slot, base)
    items = draft.convert(f"{slot}/{key}", files[slot], base)
    assert [i["id"] for i in items] == [f"{slot}/{key}{m}" for m in (("", "#half", "#orig") if slot == "bottom" else ("",))]
    for i in json.loads(json.dumps(items)):
        was = made[i["id"].replace(key, base)]
        assert {**i, "id": ""} == {**was, "id": ""}, i["id"]
    import item_effect
    assert item_effect.outfit([made[f"{slot}/{base}"]], items) == []


def test_a_skirt_uploaded_with_no_base_is_cut_as_a_skirt(drafts):
    """Its pleat was read as the line between two legs: 13 pieces of shorts, 4 of a skirt."""
    import draft
    skirt = next((ASSETS / "bottom").glob("bottom004.*.svg")).read_text()
    key, v = od.add({"slot": "bottom", "name": "치마", "svg": skirt, "skirt": True})
    info = json.loads((drafts / key / "draft.json").read_text())
    assert info["base"] in ("bottom004", "bottom028", "bottom032") and info["layers"] == ["bottom"]  # (the short ones)
    at = drafts / key / f"v{v}" / "drawing.svg"
    assert draft.convert(f"bottom/{key}", at, info["base"])[0].get("skirt") is True
    assert not draft.convert(f"bottom/{key}", at)[0].get("skirt")
    od._going.clear()
    key, _ = od.add({"slot": "bottom", "name": "바지", "svg": TROUSERS})
    assert "base" not in json.loads((drafts / key / "draft.json").read_text())


# (a hair of three layers that has a wind of its own, a hat with ears, a thing in the hand that moves, a box in both arms and
# glasses that are exceptions in fixes.json)
@pytest.mark.parametrize("slot,base", [("hair", "hair004"), ("headwear", "headwear030"), ("bddeco", "item005"), ("bddeco", "item016"), ("faceitem", "faceitem004")])
def test_a_copy_of_what_is_worn_on_is_drawn_and_moved_as_its_base_is(slot, base, drafts, head_box, tmp_path, monkeypatch):
    import accessories
    import catalog_rig
    import item_effect
    import motions
    import parts_v2_avatar
    from catalog_model import Catalog
    monkeypatch.setattr(parts_v2_avatar, "WORK", tmp_path / "work")
    monkeypatch.setattr(accessories, "ACCESSORY_PARTS", ROOT / "catalog" / "accessory_parts.json")  # (the store the browser tests run on has none)
    motion = next(m for m in (make() for make in motions.ALL) if m.name == "wave")
    key, files = begun(slot, base)
    catalog, face, rigs = Catalog(), {"faceexpression": "faceexpression001-01"}, {}
    here, selection, signs = od.worn(catalog, {**face, slot: f"{key}@1"})
    assert selection == {**face, slot: base} and signs[slot].startswith(key)
    was = parts_v2_avatar.avatar(catalog, {**face, slot: base}, motion, head_box, rigs)
    assert parts_v2_avatar.avatar(here, selection, motion, head_box, rigs, None, signs) == was
    assert item_effect.effect(catalog, here, slot, base, head_box, tmp_path / "e") == {"same": True, "says": [], "notes": []}
    assert catalog.item_layers(slot, base)[0].svg.parent.name == slot  # (the catalog itself as it was)
    if slot == "headwear":  # the ears' names gone: they move no more, and it is said
        f = files["hood"] if "hood" in files else files["hat"]
        f.write_text(re.sub(r' id="(Subtract|Ellipse)[^"]*"', "", f.read_text()))
        got = item_effect.effect(catalog, here, slot, base, head_box, tmp_path / "e2")
        assert not got["same"] and sum("움직임이 없어졌습니다" in s for s in got["says"]) == 2, got
    if slot == "faceitem":  # a drawing with nothing over the eyes, in its base's place: the base is still read from its own
        files["faceitem"].write_text(svg('<path d="M95 60H105V62H95Z" fill="#112233"/>'))
        here, selection, signs = od.worn(catalog, {**face, slot: f"{key}@1"})
        parts_v2_avatar.avatar(here, selection, motion, head_box, rigs, None, signs)
        assert parts_v2_avatar.avatar(catalog, {**face, slot: base}, motion, head_box, rigs) == was
        assert catalog_rig.covers_eyes(rigs[slot, base][0], slot, base) is False


def test_without_its_base_standing_in_the_box_in_both_arms_is_another_thing(head_box, tmp_path, monkeypatch):
    """What the base's number gives item016 (catalog/fixes.json heldWhole): with it off the box is cut at the arms."""
    import auto_rig
    import item_effect
    from catalog_model import Catalog
    on = item_effect._rigged(Catalog(), "bddeco", "item016", head_box, tmp_path / "a")["on"]
    monkeypatch.setattr(auto_rig, "held_whole", set)
    assert item_effect._rigged(Catalog(), "bddeco", "item016", head_box, tmp_path / "b")["on"] != on


def test_a_draft_with_a_base_its_layers_and_what_is_refused(drafts):
    key, files = begun("hair", "hair004")
    layers = list(files)
    assert layers[0] == "front_hair" and files["front_hair"].name == "drawing.svg" and files["core_hair"].name == "drawing.core_hair.svg"
    one = od.read(key)
    assert (one["base"], [l["key"] for l in one["layers"]], one["state"]) == ("hair004", layers, "stopped")
    # the next version: that layer's drawing new, the others the last one's
    new = svg(PATH)
    assert od.add({"key": key, "svg": new, "layer": "core_hair"}) == (key, 2)
    od._going.clear()
    got = {l["key"]: l["svg"] for l in od.read(key)["layers"]}
    assert got["core_hair"] == new and got["front_hair"] == files["front_hair"].read_text()
    for body, why in (({"key": key, "svg": new, "layer": "../x"}, "레이어"), ({"slot": "hair", "name": "a", "svg": new}, "베이스"),
                      ({"slot": "hair", "name": "a", "base": "hair999"}, "카탈로그에 없"), ({"slot": "hair", "name": "a", "base": "../hair"}, "카탈로그에 없"),
                      ({"slot": "shoes", "name": "a", "base": "shoes001"}, "베이스를 고를 수 없"), ({"slot": "setup", "name": "a", "base": "setup001"}, "말로 만들기"),
                      ({"slot": "headwear", "name": "a", "base": "headwear001"}, "베이스로 쓸 수 없")):
        with pytest.raises(ValueError, match=why):
            od.add(body)
    assert [p.name for p in drafts.iterdir()] == [key]
    from catalog_model import Catalog
    for selection in ({"hair": f"{key}@9"}, {"hair": "hair999@1"}, {"headwear": f"{key}@1"}):
        with pytest.raises(ValueError, match="그 시안이 없습니다"):
            od.worn(Catalog(), selection)
    # a copy of its base is not the base come into the catalog
    assert od.in_catalog("hair", {k: f.read_text() for k, f in files.items()}) == ["hair004"]
    assert od.in_catalog("hair", {k: f.read_text() for k, f in files.items()}, "hair004") == []


def test_a_draft_of_a_hair_is_compared_with_its_base_for_real(drafts):
    key, _ = begun("hair", "hair004")
    od.make(key, 1, lambda *_: None)
    one = od.read(key)
    assert one["state"] == "ready" and one["effect"] == {"same": True, "says": [], "notes": []} and one["places"] == []


def test_the_studio_draws_the_avatar_with_a_draft_on_and_not_an_old_version(drafts, tmp_path, monkeypatch):
    import parts_v2_avatar
    import studio_server
    monkeypatch.setattr(studio_server, "RIG_TEST_KEPT", tmp_path / "kept")
    monkeypatch.setattr(parts_v2_avatar, "WORK", tmp_path / "work")
    key, files = begun("headitem", "headitem003")
    face = {"faceexpression": "faceexpression001-01"}
    drawn = lambda item: [l for l in studio_server.rig_test_avatar({"selection": {**face, "headitem": item}, "motion": "idle"})["layers"] if l["slot"] == "headitem"]  # noqa: E731
    assert drawn(f"{key}@1") == drawn("headitem003")
    od.add({"key": key, "svg": svg(PATH)})
    assert "#112233" in str(drawn(f"{key}@2")) and drawn(f"{key}@1") == drawn("headitem003")
    with pytest.raises(ValueError, match="그 시안이 없습니다"):
        drawn(f"{key}@3")


def test_a_draft_of_another_base_takes_its_fits_to_the_page_and_to_the_item_it_becomes(tmp_path, monkeypatch):
    import draft
    import studio_server
    page = draft.page_with({"id": "top/top901", "name": "x", "base": "top009", "items": []})
    assert '"fits": {"fit": {"length": "normal", "skirt": "out"}}' in page
    assert '"fits": {}' in draft.page_with({"id": "top/top901", "name": "x", "items": []})
    types = tmp_path / "types.json"
    types.write_text(od.ITEM_TYPES.read_text())
    monkeypatch.setattr(od, "ITEM_TYPES", types)
    saved = []
    monkeypatch.setattr(studio_server, "OUTFIT_KINDS", {k: (*v[:4], lambda item, value, k=k: saved.append((k, item, value))) for k, v in studio_server.OUTFIT_KINDS.items()})
    studio_server.inherit_base("top/top009", "top/top038")
    studio_server.inherit_base("bottom/bottom004", "bottom/bottom038")
    studio_server.inherit_base("bottom/bottom004", "bottom/bottom038")
    assert saved == [("top_fits", "top/top038", {"length": "normal", "skirt": "out"})]
    was, now = json.loads((ROOT / "tools" / "pose_rig_lab" / "item_types.json").read_text()), json.loads(types.read_text())
    assert now["bottom"] == [{"name": "치마 · bottom038", "skirt": True, "items": ["bottom038"]}, *was["bottom"]] and {**now, "bottom": 0} == {**was, "bottom": 0}


def test_the_drafts_in_git_are_put_in_once(tmp_path, monkeypatch):
    """take_given: a draft here of the same number stays, one thrown away does not come back, and a folder of its own
    (the tests') gets none."""
    given, mine = tmp_path / "given", tmp_path / "outfit_drafts"
    for at, name in ((given / "top901", "받은 것"), (given / "top902", "둘째"), (mine / "top901", "내 것")):
        (at / "v1").mkdir(parents=True)
        (at / "draft.json").write_text(json.dumps({"slot": "top", "name": name}))
        (at / "v1" / "drawing.svg").write_text(name)
        (at / "v1" / "items.json").write_text(json.dumps([{"id": f"top/{at.name}"}]))
    monkeypatch.setattr(od, "GIVEN", given)
    monkeypatch.setenv("AVATAR_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AVATAR_OUTFIT_DRAFTS_DIR", str(mine))
    assert od.take_given() == 0
    monkeypatch.delenv("AVATAR_OUTFIT_DRAFTS_DIR")
    assert od.take_given() == 2
    names = {p.name: json.loads((p / "draft.json").read_text())["name"] for p in mine.glob("top9*")}
    assert names == {"top901": "내 것", "top902": "받은 것", "top903": "둘째"} or names == {"top901": "내 것", "top902": "둘째", "top903": "받은 것"}, names
    for key in names:
        assert json.loads((mine / key / "v1" / "items.json").read_text()) == [{"id": f"top/{key}"}]
    od.trash({"key": "top902"})
    assert od.take_given() == 0 and not (mine / "top902").exists()


def test_a_work_zip_takes_a_drafts_base_and_layers(drafts):
    key, files = begun("hair", "hair004")
    data = {n: d.decode() for n, d in od.for_zip().items()}
    assert set(data) == {f"drafts/{key}/draft.json", *(f"drafts/{key}/v1/{f.name}" for f in files.values())}
    assert all(od.WORK_FILE.fullmatch(n) for n in data)
    got = {n.split("/", 2)[2]: json.loads(d) if n.endswith(".json") else d for n, d in data.items()}
    assert od.clean_files(key, got, None) == got and od.against(key, got) == "same"
    od.trash({"key": key})
    assert od.take_in(key, got) == (key, 1) and od.read(key)["base"] == "hair004"
    od._going.clear()
    info = got["draft.json"]
    for bad in ({**got, "draft.json": {**info, "base": "../x"}}, {**got, "draft.json": {**info, "layers": ["front_hair", "../x"]}},
                {**got, "draft.json": {"slot": "hair", "name": "a"}}, {k: v for k, v in got.items() if "core_hair" not in k},
                {**got, "v1/drawing.core_hair.svg": svg(PATH + "<script>1</script>")}):
        with pytest.raises(ValueError):
            od.clean_files(key, bad, None)


def test_a_hair_and_a_top_are_begun_from_one_of_the_lists_and_seen_beside_it(store, drafts, tmp_path):  # noqa: F811
    """「이걸로 새로 만들기」, the poses on the avatar, the base beside the 시안, a layer uploaded again (tests/viewer_draft_base.js)."""
    hair = next((ASSETS / "hair").glob("hair004.*.svg")).read_text()
    (tmp_path / "new.svg").write_text(hair.replace("</svg>", PATH + "</svg>"))
    for server in run_server(store, {"AVATAR_OUTFIT_DRAFTS_DIR": str(drafts), "AVATAR_RIG_TEST_KEPT_DIR": str(tmp_path / "kept")}):
        done = subprocess.run(["node", str(ROOT / "tests" / "viewer_draft_base.js"), server, str(tmp_path / "new.svg")],
                              capture_output=True, text=True, cwd=ROOT)
        assert done.returncode == 0, done.stderr[-3000:]
    out = json.loads(done.stdout)
    assert out["errors"] == [], out
    assert out["hair"]["bar"] == ["모션 수정", "이걸로 새로 만들기"] and out["top"]["bar"] == ["포즈별로 보기", "이걸로 새로 만들기"], out
    assert "베이스" in out["hair"]["about"] and out["hair"]["effect"] == ["움직임은 베이스와 같습니다", 0], out["hair"]
    assert out["hair"]["layers"][0] == "앞머리" and len(out["hair"]["layers"]) >= 2 and out["hair"]["views"] == ["포즈별로 보기", "움직여 보기", "베이스와 나란히"], out["hair"]
    assert out["hair"]["poses"] == {"cells": 11, "hair": 11, "picker": False}, out["hair"]
    assert out["hair"]["pair"] == {"same": True, "moved": True, "hair": True, "says": ""}, out["hair"]
    assert out["hair"]["hat"] is True
    assert out["again"] == {"about": True, "drawn": [False, True], "notes": True}, out["again"]
    assert out["top"]["effect"] == ["움직임은 베이스와 같습니다", 0] and out["top"]["pair"]["same"] and out["top"]["pair"]["moved"], out["top"]
    assert out["cells"] >= 2
