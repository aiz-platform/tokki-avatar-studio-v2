import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

import numpy as np
import pytest
from PIL import Image

import catalog_rig
from studio_fixtures import CHROME, ROOT, SELECTIONS, run_server, store  # noqa: F401

pytestmark = pytest.mark.skipif(not CHROME.exists() or not shutil.which("node"), reason="needs Chrome and node")


@pytest.fixture(scope="module")
def server(store):  # noqa: F811
    yield from run_server(store)


def test_lottie_frames_draws_png_scenes_of_a_lottie(server):
    """The maker draws a Lottie taken in as reference (no motion of the studio's in it) as PNG scenes: lottie-web in a
    hidden box, the svg painted on a canvas. A tiny Lottie built in the page gives three scenes of image/png in
    base64 that differ and have ink, the longer side 1024 at most; the Lottie handed in is left as it was, and
    the hidden box is gone."""
    out = subprocess.run(["node", str(ROOT / "tests" / "viewer_lottie_frames.js"), server],
                         check=True, capture_output=True, text=True, cwd=ROOT).stdout
    got = json.loads(out)
    assert got["errors"] == [], got
    assert got["count"] == 3, got
    assert got["base64"] == [True] * 3 and got["urls"] == [True] * 3, got
    assert got["differ"] == 3, got  # (the rectangle is somewhere else in each)
    assert [look["size"] for look in got["looks"]] == [[200, 100]] * 3 and all(look["ink"] for look in got["looks"]), got
    assert got["big"] == [[1024, 512]], got
    assert got["empty"] == [0, 0] and got["left"] == 0, got
    assert got["kept"] is True, got
    # the scenes are drawn in a sandboxed frame (no same-origin, a CSP that shuts the network, lottie-web given
    # runExpressions: false), removed after
    assert got["frames"] == [{"sandbox": "allow-scripts", "csp": True, "noNetwork": True, "expressionsOff": True}], got
    assert got["frameLeft"] == 0, got
    # a frame that never answers is given up on at the timeout (here 0.5 s), with no scenes, and removed
    assert got["timeout"]["scenes"] == 0 and 400 <= got["timeout"]["ms"] < 5000 and got["timeout"]["left"] == 0, got
    # the copy lottie-web is given keeps a Lottie of the studio's kind as it is, and one of the studio's own is drawn too
    assert got["cleanSame"] is True and got["real"] is True, got
    assert got["realScenes"]["count"] == 3 and all(look and look["ink"] for look in got["realScenes"]["looks"]), got


def test_lottie_frames_draws_a_lottie_from_outside_without_its_expressions_or_outside_files(server):
    """lottie-web here is the full build: it evaluates a property's expression string (`x`) with eval and asks for an
    image asset's or a font's file by the URL the Lottie names. A Lottie from outside (the reference path of the maker)
    is drawn on the studio's own origin, where a script could call the studio's endpoints, so lottieFrames gives
    lottie-web a copy without them. The control (the same Lottie handed to lottie-web as it is) runs the expression and
    asks the other origin, which shows that the test would see it."""
    out = subprocess.run(["node", str(ROOT / "tests" / "viewer_lottie_frames.js"), server],
                         check=True, capture_output=True, text=True, cwd=ROOT).stdout
    got = json.loads(out)
    assert got["errors"] == [], got
    evil = got["evil"]
    assert evil["scenes"] == 1 and evil["kept"] is True, evil  # (still drawn, the Lottie handed in untouched)
    assert evil["badX"] == 0 and evil["outsideUrl"] is False, evil  # (no `x` left but numbers and lists of numbers)
    # every asset (the one shaped like a precomp too) holds an embedded image only; the font names no file
    assert evil["assets"] == [True] * 4 and evil["embedded"] is True and evil["font"] == [None, "n"], evil
    # the frame the scenes are drawn in: no same-origin (so it cannot read the studio's storage, and its requests to the studio
    # carry Origin: null), a CSP with no network, lottie-web given runExpressions: false
    assert evil["frames"] == [{"sandbox": "allow-scripts", "noNetwork": True, "expressionsOff": True}], evil
    # the Lottie whose assets and fonts are no arrays and which has slots: cleaned to nothing of the kind
    listy = got["listy"]
    assert listy["kept"] is True and listy["assets"] is True and listy["fonts"] == '{"list":[]}', listy
    assert listy["slots"] is False and listy["outsideUrl"] is False, listy
    assert evil["ran"] == [], evil  # (no expression ran: a string, a list, in an effect, in a text layer, from a slot)
    assert evil["asked"] == [] and evil["hits"] == [], evil  # (nothing asked of the other origin, by either Lottie)
    control = got["control"]
    assert control["ran"] == ["__ran_array", "__ran_effect", "__ran_slot", "__ran_string", "__ran_text"], control
    files = sorted(["/abs.png", "/evil.woff", "/img/px.png", "/sneaky.png",  # (the first Lottie's)
                    "/obj-asset.png", "/obj-font.css", "/slot-asset.png"])  # (the other's: lists, slot)
    assert control["asked"] == files and control["hits"] == files, control


def test_an_items_plan_card_is_used_in_chrome(store, tmp_path):  # noqa: F811
    """The 아이템 grid's filter and badges, 「움직임」 on the item picked (and on one locked) opening the item editor
    (its tab pressed, the preview moved into it, the item alone), an item's saved motion as a plan card, a title row folding its part, a comment kept
    past Tab, a side picked with the focus kept (and previewed), the preview's boxes picking where it moves (none left
    stops 저장), 연출안 받기 with the fake connection and 「다시 연출안 생성하기」 asking first (tests/viewer_items.js)."""
    (tmp_path / "drafts").mkdir()
    for server in run_server(store, {"MOTION_AI": "fake"}):
        done = subprocess.run(["node", str(ROOT / "tests" / "viewer_items.js"), server],
                              capture_output=True, text=True, cwd=ROOT)
        assert done.returncode == 0, done.stderr[-3000:]
        out = json.loads(done.stdout)
    assert out["errors"] == [], out["errors"]
    s = out["shoes"]
    assert s["bottom"]["hidden"] and not s["first"]["hidden"] and s["first"]["on"] == s["back"]["on"] == "기본", s
    assert s["first"]["front"] == s["back"]["front"] == 0 and s["front"]["front"] == s["front"]["all"] == s["first"]["all"] >= 20, s
    assert s["front"]["on"] == "정면" and s["front"]["drawn"], s
    # (the grid: the filter at the row's right end, 「움직임」 on the item worn; an outfit's grid has neither)
    assert out["hairWorn"] == "hair017", out["hairWorn"]
    assert out["hairList"] == {"badges": {"hair017": "움직임", "hair005": None}, "filter": ["전체*", "움직임 있음", "움직임 없음"],
                               "opens": ["hair017:모션 수정"], "right": True}, out["hairList"]
    assert out["hairStill"] == ["hair005"] and out["outfit"] == {"filter": [], "row": False}, out
    assert out["bodyOpens"] == ["backitem004:모션 수정"] and out["stillOpens"] == ["hair005:모션 추가"], out
    assert out["locked"] == {"all": True, "unseen": True, "over": True}, out["locked"]
    assert out["editor"] == {"panel": True, "list": False, "pressed": "edit", "stage": True, "player": True,
                             "title": "백아이템 · backitem004", "recommend": False, "del": [True, "삭제", True]}, out["editor"]
    assert out["alone"] is True, out  # (the item alone by default)
    opened = out["opened"]
    assert opened["titles"] == ["왼쪽 날개", "오른쪽 날개"] and opened["ask"] == "연출안 받기", opened
    assert opened["save"] is True and opened["block"] == "", opened  # (nothing changed: nothing to save)
    assert out["folded"] == [True, False], out["folded"]
    comment = out["comment"]
    # (a comment is no change to save: it goes to 다시 다듬기, never into the settings)
    assert comment["value"] == "더 천천히" and comment["refine"] == "다시 다듬기 (코멘트 1)" and comment["save"] is True, comment
    side = out["side"]
    assert side["sent"] == "R" and side["focus"] == {"act": "side", "side": "R", "item": "p1", "tag": "INPUT"}, side
    assert side["save"] is False, side  # (the side changed: something to save)
    assert side["where"][0].startswith("움직이는 곳: 프리뷰 박스 1개 · 화면 오른쪽만"), side
    assert out["overlay"] == {"shown": True, "on": 1}, out["overlay"]
    dropped = out["dropped"]
    assert dropped["where"][0].startswith("움직이는 곳: 아직 고르지 않았습니다"), dropped
    assert dropped["block"] == "왼쪽 날개: 움직일 곳을 프리뷰에서 하나 이상 골라 주세요" and dropped["save"] is True, dropped
    assert out["askedSaved"] == "연출안을 받을까요?", out  # (the saved card had been changed)
    assert out["came"]["ask"] == "다시 연출안 생성하기" and out["came"]["titles"] == ["왼쪽 날개", "오른쪽 날개"], out["came"]
    assert out["asked"] == {"shown": True, "title": "연출안을 다시 생성할까요?"} and out["cancelled"] is True, out
    assert out["stayed"] is True and out["left"] == {"list": True, "stage": False, "slot": "백아이템"}, out
    assert out["dialogs"] == ["backitem004의 저장하지 않은 연출안을 버릴까요?"] * 2, out["dialogs"]
    # the catalog version (manifest.catalog): with no previous version nothing shows; an item it added is
    # filtered by the 신규 button (shown only when something is new, 전체 when nothing is left), an item to realign
    # 다시 맞춰야 함 (a dot, the reason as it is pointed at, and in its editor), filtered by 할 일
    reason = "그림이 바뀌었습니다. 움직임을 확인해 주세요"
    assert out["working"] == ["backitem004:작업 중: 저장하지 않은 움직임 작업이 있습니다(작업 내역)"], out["working"]
    assert out["barTodo"] == "작업 중: 저장하지 않은 움직임 작업이 있습니다(작업 내역)", out["barTodo"]  # (the dot in words, on the bar)
    assert out["catalogNone"] == {"cells": 0, "filter": ["전체*", "움직임 있음", "움직임 없음"]}, out["catalogNone"]
    listed = out["catalogList"]
    assert listed["news"] == 0 and out["catalogTodo"] == ["backitem004"], listed  # (신규: by the filter only)
    assert listed["realigns"] == [f"backitem004:다시 맞춰야 함: {reason}"], listed
    assert listed["filter"] == ["전체*", "움직임 있음", "움직임 없음", "신규", "할 일 1"], listed
    assert out["catalogFilter"] == {"cells": [listed["first"]], "filter": ["전체", "움직임 있음", "움직임 없음", "신규*", "할 일 1"]}, out["catalogFilter"]
    assert out["catalogGone"] == {"cells": listed["all"], "filter": ["전체*", "움직임 있음", "움직임 없음"]}, out["catalogGone"]
    assert out["catalogBack"] == out["catalogNone"], out["catalogBack"]
    # while the editor's preview is made: the item's still alone (its layers, the canvas scaled up to its area), the ring
    assert out["making"] == {"ring": True, "layers": 1, "bigger": True}, out["making"]  # (its one layer, not the avatar's)
    # a hair that bends has the 「모션」 badge an accessory that moves has, in 편집 and in 헤어; one too short to bend none
    assert out["editBadges"] == {"hair017": "움직임", "hair005": None}, out["editBadges"]
    said = out["versions"]  # (the price; 「변환 전」 only on one with no conversion)
    assert said["top_inner"].startswith("변환 전") and all(said[k] and "변환" not in said[k] for k in ("top001", "bottom002", "bottom012")), said
    assert out["hairPrice"]["hair017"] not in ("v1", "v2", None), out["hairPrice"]
    # 헤어: its editor on the avatar with a motion to preview it in, what it does and why it is to realign
    assert out["hair"] == {"item": "헤어 · hair017저장된 움직임: 뒷머리 따라 출렁 보통"
                                   f"다시 맞춰야 함 {reason}", "del": True,
                           "pressed": "edit", "motionBox": True, "motion": "tease", "alone": False,
                           "titles": ["뒷머리 · 따라 출렁"]}, out["hair"]


def test_every_tab_opens_without_a_script_error(store, tmp_path):  # noqa: F811
    """The page's scripts (catalog/studio/*.js) share one scope: each tab opens, its own panel shown, and nothing
    one script uses of another is missing. The scripts come never from the browser's cache (a page would mix old
    and new ones after a pull). The server reads empty folders of drafts and motions of its own (히스토리 lists the
    drafts: never this Mac's build/motion_drafts or user_motions)."""
    (tmp_path / "drafts").mkdir()
    (tmp_path / "user_motions").mkdir()
    for server in run_server(store, {"AVATAR_USER_MOTIONS_DIR": str(tmp_path / "user_motions")}):
        every_tab_opens(server)


PANELS = {"motion": "motionv2", "rig": "rigtest"}  # (a tab's panel, where its name is another)


def every_tab_opens(server):
    out = subprocess.run(["node", str(ROOT / "tests" / "viewer_tabs.js"), server],
                         check=True, capture_output=True, text=True, cwd=ROOT).stdout
    shown = json.loads(out)
    assert shown["errors"] == []
    assert shown["modes"] == ["edit", "saved", "motion", "rig", "lab", "check", "package"]
    assert shown["menus"] == [["아이템", "edit"], ["모션", "motion"], ["리깅", "rig"], ["검수", "lab"], ["출시", "package"]], shown["menus"]
    assert shown["again"] == "saved" and all(shown["notes"].values()), shown  # (a menu opens its tab used last; a line for each tab)
    assert all(panels == [f"panel-{PANELS.get(m, m)}"] for m, panels in shown["tabs"].items()), shown["tabs"]
    rig = shown["rig"]  # (리깅: the 리깅 테스트, its page in a frame)
    assert rig["tab"] == {"panels": ["panel-rigtest"], "tab": "rig"}, rig["tab"]
    sizes = rig["sizes"]
    assert sizes["zoom"][1] == 480 and sizes["player"] == {"play": True, "scrub": True, "bar": True}, sizes
    assert sizes["told"] == ["bottom", "setup", "shoes", "socks", "spitem", "top"], sizes
    assert rig["frame"] == "rig_test/index.html", rig
    # (on 편집's avatar from the first: the sample's head and clothes flashed till it had come)
    assert sizes["first"] == rig["motionV2"]["drawn"] == ["waiting", "avatar"], (sizes, rig["motionV2"]["drawn"])
    got = rig["motionV2"]  # (모션: on 편집's avatar, played and exported, none made yet)
    assert got["panels"] == ["panel-motionv2"] and got["tab"] == "motion", got
    assert got["cards"] == got["motions"] >= 44 and got["first"] == "st_idle" and got["hidden"] and not got["sample"], got
    assert got["playing"] == "st_wave" and got["pressed"] == ["st_wave"] and got["frame"] > 0 and got["canExport"], got
    assert got["info"] == "st_wave · 2.0초 · v2" and "st_wave" not in got["card"], got  # (on the preview, not on the card)
    assert got["name"] == "손 흔들기" and got["note2"] == "" and got["worn"] == ["top/top_inner", "bottom/bottom_inner", "none", "socks/none"], got  # (the bar names it; an avatar in its inner wear, barefoot, as it is)
    assert got["fit"] == got["fitTaller"] == [0, 0], got  # (to the window's bottom edge, the studio's page not scrolled)
    assert got["changed"] == [0, 300], got["changed"]  # (cards still showing the avatar before, once another is told; the grey shape a picture that opens)
    assert rig["itemsV2"] == {"헤어": False, "헤드웨어": False, "백아이템": False}, rig["itemsV2"]
    lab = rig["labV2"]  # (모아보기: the outfits in every pose of the 리깅 테스트)
    assert lab["src"] == "rig_test/index.html?view=grid" and "팔짱" in lab["poses"] and len(lab["poses"]) >= 7, lab
    assert {"top/top001", "bottom/bottom001"} <= {r[0] for r in lab["rows"]}, lab
    assert all(n == len(lab["poses"]) for _, n in lab["rows"]), lab
    assert lab["shown"] == [] and lab["none"] and lab["kept"] == ["top/top011"], lab  # (nothing picked at first; the picks kept)
    # 크게 보기's 세트에 추가: a set of the avatar on show with that top on
    assert rig["addSet"]["note"] == "'시험 조합' 세트에 추가했습니다." and rig["addSet"]["set"]["top"] == "top011", rig["addSet"]
    z = rig["addSet"]["zoomOnScreen"]  # (크게 보기 in the middle of the window, not below it)
    assert z["top"] >= 0 and (z["bottom"] <= z["height"] or z["top"] <= 8), z
    base = server.rsplit("/", 1)[0]
    for path, cached in (("studio/main.js", False), ("vendor/lottie.min.js", True)):
        with urllib.request.urlopen(f"{base}/{path}", timeout=10) as r:
            assert (r.headers.get("Cache-Control") != "no-store") == cached, path


def test_the_app_page_opens_every_tab_and_saves_an_outfits_changes(store, tmp_path):  # noqa: F811
    """The server run with AVATAR_APP=1 (the Mac app) tells the page so (app-mode.js): every tab opens, no request of the
    page is answered 404, and what is saved of an outfit goes in the app's data folder (tests/viewer_app_mode.js)."""
    (tmp_path / "drafts").mkdir()
    (tmp_path / "user_motions").mkdir()
    for server in run_server(store, {"AVATAR_APP": "1", "APP_VERSION": "20261124-abc1234",
                                     "AVATAR_OUTFIT_DRAFTS_DIR": str(tmp_path / "outfits"),
                                     "AVATAR_USER_MOTIONS_DIR": str(tmp_path / "user_motions"), "AVATAR_DATA_DIR": str(tmp_path / "data")}):
        done = subprocess.run(["node", str(ROOT / "tests" / "viewer_app_mode.js"), server],
                              capture_output=True, text=True, cwd=ROOT)
        assert done.returncode == 0, done.stderr[-3000:]
        out = json.loads(done.stdout)
    assert out["errors"] == [] and out["notFound"] == [], out
    assert out["app"] == {"version": "20261124-abc1234"} and out["commit"] == "abc1234", out  # (the commit: by the title)
    assert out["help"] == ["사용 설명서"], out["help"]  # (one window, pressed twice)
    assert out["modes"] == ["edit", "saved", "motion", "rig", "lab", "check", "package"], out["modes"]
    assert out["groups"] == ["아이템", "모션", "리깅", "검수", "출시"], out["groups"]
    assert all(panels == [f"panel-{PANELS.get(m, m)}"] for m, panels in out["tabs"].items()), out["tabs"]
    flow = out["poses"].pop("flow")  # (a piece saved: no check after it, which needs Chrome)
    assert "앱에서는 자동으로 점검하지 않으니" in flow, flow
    assert out["poses"] == {"upload": True, "memos": "메모 1개 내보내기", "own": [True, True], "saved": ["이 상의에 저장됨", "저장됨"]}, out["poses"]
    kept = json.loads((tmp_path / "data" / "outfit_values.json").read_text())
    assert kept["top_fits"] == {"top/top001": {"length": "tuck"}} and list(kept["part_overrides"]) == ["top/top001"], kept
    assert out["lab"] and out["checks"] == ["move", "outline", "combo", "same"], out
    assert out["logout"] == {"without": False, "beside": "btn-logout", "cancelled": 0, "yes": 1}, out["logout"]


STUDIO_SCRIPTS = [f"studio/{n}.js" for n in ("avatar-core", "avatar", "store", "checks", "jobs", "settings", "ask", "history",
                                             "package", "items", "itemedit", "drafts", "work", "main")]


def test_the_page_puts_its_scripts_in_through_boot_js():
    """viewer.html loads the catalog's data and boot.js; boot.js puts the studio's scripts in, in their order (they
    share one scope: each uses what the ones before it declared), only when there is a catalog."""
    html = (ROOT / "catalog" / "viewer.html").read_text()
    tags = re.findall(r'<script src="([^"]+)"></script>', html)
    assert tags == ["vendor/lottie.min.js", "app-mode.js", "viewer-data.js", "studio/boot.js"], tags  # (app-mode.js: window.AVATAR_APP)
    boot = (ROOT / "catalog" / "studio" / "boot.js").read_text()
    listed = re.search(r"const STUDIO_SCRIPTS = \[(.*?)\];", boot, re.S).group(1)
    assert re.findall(r'"([^"]+)"', listed) == STUDIO_SCRIPTS
    assert 'id="catalog-menu"' in html and html.index('id="meta"') < html.index('id="catalog-menu"') \
        < html.index('id="btn-settings"')


def test_a_studio_without_a_catalog_loads_one_from_a_file(tmp_path):
    """No catalog loaded: the whole page is the 「카탈로그 없음」 screen (no studio script runs); a master catalog json put
    in its file box is loaded as a job (the download: the fixture's files, AVATAR_CATALOG_FETCH_FROM), switched to (the
    server runs itself again) and the page reads itself anew on it; the header's catalog menu lists it, in use. The
    server is started here, not by run_server: it runs itself again on the switch (the same process)."""
    from test_catalog_store import master_of_fixture
    master, other = tmp_path / "master.json", tmp_path / "other.json"
    master.write_text(json.dumps(master_of_fixture()))
    other_master = {**master_of_fixture(), "version": "0.53.0"}
    gone = "https://test.s3.amazonaws.com/hair/hair001.missing.svg"  # (not in the fixture: its download fails)
    other_master["slots"]["hair"]["items"][0]["layers"][1]["assets"]["svg"] = gone
    other.write_text(json.dumps(other_master))
    source = tmp_path / "source"  # (a copy: the file missing is put in it for 「다시 받기」)
    shutil.copytree(ROOT / "tests" / "fixtures" / "catalog" / "assets", source / "assets")
    there = next((source / "assets" / "hair").glob("hair001.*.svg"))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {k: v for k, v in os.environ.items() if k != "AVATAR_CATALOG_DIR"}
    env.update({"AVATAR_CATALOGS_DIR": str(tmp_path / "catalogs"),
                "AVATAR_CATALOG_FETCH_FROM": str(source),
                "AVATAR_ASSET_BASE_URL": "",  # (not this Mac's .env.local: the master's own addresses)
                "AVATAR_REVEAL_LOG": os.devnull})
    log = tmp_path / "server.log"
    with open(log, "w") as out:
        proc = subprocess.Popen([sys.executable, str(ROOT / "tools" / "studio_server.py"), "--port", str(port)],
                                cwd=ROOT, env=env, stdout=out, stderr=subprocess.STDOUT)
    try:
        deadline = time.time() + 20
        while True:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/catalogs", timeout=1) as r:
                    assert json.loads(r.read()) == {"current": None, "versions": []}
                break
            except (urllib.error.URLError, ConnectionError, TimeoutError):
                assert time.time() < deadline and proc.poll() is None, log.read_text()
                time.sleep(0.1)
        run = subprocess.run(["node", str(ROOT / "tests" / "viewer_catalogs.js"), f"http://127.0.0.1:{port}/viewer.html",
                              str(master), str(other), str(there), str(there.with_name("hair001.missing.svg"))], capture_output=True, text=True, cwd=ROOT, timeout=300)
        assert run.returncode == 0, run.stderr + log.read_text()
        got = json.loads(run.stdout)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
    assert got["errors"] == [], got
    assert got["noCatalog"] == "카탈로그 없음" and got["button"] == "카탈로그 불러오기", got
    assert "studio/catalogs.js" in got["scripts"] and not set(STUDIO_SCRIPTS) & set(got["scripts"]), got["scripts"]
    loads = "\n에셋을 내려받고, 지금 버전의 아이템 움직임 설정을 복사해 시작합니다"
    # (a catalog loaded asks before switching to it, except from the 「카탈로그 없음」 screen where there is nothing to
    # compare with and no 카탈로그 ▾ to switch from later: the first load is switched to at once; the second has hair001
    # taken out by its download, which counts as 삭제, and the first version has no fragments to carry)
    assert got["dialogs"] == [f"0.52.5을 불러옵니다 · 슬롯 27개 · 아이템 522개{loads}",
                              f"0.53.0을 불러옵니다 · 슬롯 27개 · 아이템 522개{loads}",
                              "「0.53.0」을 불러왔습니다.\n"
                              "0.52.5과 비교: 아이템 추가 0개 · 삭제 1개 · 그림 바뀜 0개\n"
                              "모션 조각을 그대로 가져온 아이템 0개, 나머지는 스튜디오에서 다시 생성합니다.\n"
                              "이 버전으로 바꿀까요?",
                              "0.52.5과 그 버전에서 한 모션 작업이 지워집니다. 지울까요?"], got["dialogs"]
    # (the switch confirm in each shape of a load's diff: the scene changed says what the scene is made of, which is
    # more than the base body and face: the rules, the layer tables and the reference avatar's items too)
    assert got["texts"] == {
        "same": "「0.53.0」을 불러왔습니다.\n"
                "0.52.5과 비교: 아이템 추가 1개 · 삭제 2개 · 그림 바뀜 3개\n"
                "모션 조각을 그대로 가져온 아이템 4개, 나머지는 스튜디오에서 다시 생성합니다.\n"
                "이 버전으로 바꿀까요?",
        "scene": "「0.53.0」을 불러왔습니다.\n"
                 "0.52.5과 비교: 아이템 추가 1개 · 삭제 2개 · 그림 바뀜 3개\n"
                 "기본 몸·얼굴, 기준 아바타의 아이템이나 레이어 규칙이 바뀌어 모션 조각을 모두 다시 생성해야 합니다.\n"
                 "이 버전으로 바꿀까요?",
        "none": "「0.53.0」을 불러왔습니다. 이 버전으로 바꿀까요?"}, got["texts"]
    first, second, deleted = got["first"], got["second"], got["deleted"]
    assert first["meta"].startswith("카탈로그 0.52.5 · 슬롯 "), first
    assert first["versions"] == ["0.52.5"] and first["current"] == ["0.52.5"] and first["deletes"] == 0, first
    assert first["button"] == "카탈로그 0.52.5" and first["about"] == first["meta"], first  # (the list's first line)
    assert first["other"] == "다른 카탈로그 불러오기"
    assert second["meta"].startswith("카탈로그 0.53.0 · 슬롯 "), second
    assert second["versions"] == ["0.53.0", "0.52.5"] and second["current"] == ["0.53.0"] and second["deletes"] == 1, second
    assert first["warn"] is None and second["warn"] == "⚠ 빠진 아이템 1개", (first, second)
    assert second["meta"].endswith(" · 아이템 521개"), second  # (hair001 left out)
    shown = second["problems"]
    assert shown["listHidden"] and not shown["panelHidden"] and shown["items"] == ["hair/hair001"], shown
    assert "core_hair · svg: 받지 못함: failed: " in shown["text"] and gone in shown["text"], shown
    assert "「다시 받기」는 위에 보이는 주소에서 받아 빠진 아이템만 더하고 설정과 모션은 그대로 둡니다" in shown["text"], shown
    refetch = got["refetch"]
    assert refetch["still"] == "아이템 1개를 아직 받을 수 없습니다" and not refetch["warn"], refetch
    assert refetch["meta"].endswith(" · 아이템 522개"), refetch  # (hair001 is in)
    assert second["panelAfter"], second  # (the version list opened shuts the warning's panel)
    assert deleted["versions"] == ["0.53.0"] and deleted["current"] == ["0.53.0"] and deleted["deletes"] == 0, deleted
    assert (tmp_path / "catalogs" / "current").read_text().strip() == "0.53.0"
    assert sorted(p.name for p in (tmp_path / "catalogs").iterdir()) == ["0.53.0", "current"]


def test_a_server_let_go_before_its_end_is_stopped(store):  # noqa: F811
    """A test that leaves `for url in run_server(...)` by `break` (or fails inside it) lets the generator go without
    running it to its end: the server stops then too. They were left running, one or two a test run."""
    import urllib.parse
    serving = run_server(store)
    port = urllib.parse.urlparse(next(serving)).port
    serving.close()  # (what `break` and a failure come to once the generator is let go)
    try:
        socket.create_connection(("127.0.0.1", port), timeout=1).close()
        alive = True
    except OSError:
        alive = False
    assert not alive, f"the server on {port} still answers"


@pytest.mark.parametrize("face", ["face2", "face4"])
def test_the_rig_engine_draws_what_the_pipeline_draws(store, tmp_path, face):  # noqa: F811
    """The engine prototype (engine/fixtures/rig_engine.js), drawing the rig package in the browser, against the pipeline's
    picture of the same held pose (rig_pose -> live_compose -> lottie-web): the rest, the gaze and the head, the
    arms (skinned sleeves, the forearm's copies in front), shapes and a feeling (the channel tables)."""
    import numpy as np
    from PIL import Image
    import catalog_rig
    import checks
    import rig_package
    import rig_pose
    from catalog_model import Catalog
    poses = {"rest": {}, "look": {"look": {"x": 0.8, "y": -0.6, "head": 0.6}, "face": {"head_tilt": 0.6}},
             "arms": {"arms": {"L": [4, 100], "R": [0, 150]}}, "face": {"face": {"smile": 1, "brow_sad": 0.8}},
             "fold_left": {"arms": {"L": [0, -140], "R": [0, 0]}},  # the screen-left arm in front (its own copies)
             "both": {"arms": {"L": [0, -115], "R": [0, 115]}},  # the right arm's copies over the left's
             "legs": {"legs": {"L": [15, -20], "R": [-10, 15]}},  # the hips and the knees, the trousers with them
             "feel": {"feel": {"unamused": 1}}}
    sel = SELECTIONS[face]
    cat = Catalog()
    rigs, head_box = {}, catalog_rig.reference_head_box(cat)
    for name, data in {"package": rig_package.build(cat, sel, head_box, rigs), "tables": rig_package.channel_tables(), "poses": poses}.items():
        (tmp_path / f"{name}.json").write_text(json.dumps(data))
    subprocess.run(["node", str(ROOT / "tests" / "engine_render.js"), str(tmp_path)], check=True, capture_output=True, text=True, cwd=ROOT)
    src = catalog_rig.rig_source(catalog_rig.shared_rigs(cat), "faceexpression", sel["faceexpression"])
    rigs[src] = catalog_rig.item_rig(cat, *src, head_box)
    for name, pose in poses.items():
        motion = rig_pose.pose_motion(rig_pose.clean({**pose, "mode": "hold"}), rigs[src][1].geometry["arms"]["R"])
        lottie, _ = catalog_rig.live_compose(cat, sel, motion, head_box, rigs)
        ref = checks.render(lottie, [0], scale=2)[0].astype(np.int16)
        im = Image.open(tmp_path / f"engine_{name}.png").convert("RGBA")
        bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
        bg.alpha_composite(im)
        eng = np.asarray(bg, np.int16)
        off = (np.abs(ref - eng).max(axis=2) > 40).mean()
        assert off < 0.003, (name, off)  # all but a few edge pixels (the lids' limit is not in the engine yet)


def test_without_the_writer_the_acting_api_says_so(server):
    base = server.rsplit("/", 1)[0]
    req = urllib.request.Request(f"{base}/api/acting/write", data=b'{"sample": "news"}',
                                 headers={"Content-Type": "application/json"})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req)
    assert e.value.code == 503 and "WRITER_URL" in json.loads(e.value.read())["error"]


def test_the_chat_api_classifies_and_times_both_avatars(server):
    """POST api/chat: each message labelled (the actor's rules here: no model), both avatars' Lottie, one timeline."""
    base = server.rsplit("/", 1)[0]
    body = {"me": SELECTIONS["face2"], "other": SELECTIONS["face3"], "rate": 10,
            "messages": [{"who": "me", "text": "안녕!"}, {"who": "other", "text": "반가워 ㅋㅋ"}]}
    req = urllib.request.Request(f"{base}/api/chat", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as res:
        got = json.loads(res.read())
    assert got["me"]["lottie"] and got["other"]["lottie"]
    assert got["me"]["lottie"]["op"] == got["other"]["lottie"]["op"]
    assert [(l["who"], l["label"]["source"]) for l in got["lines"]] == [("me", "rule"), ("other", "rule")]
    assert got["lines"][0]["t1"] <= got["lines"][1]["t0"] + 1e-9
    bad = urllib.request.Request(f"{base}/api/chat", data=b'{"me": {}, "other": {}, "messages": []}',
                                 headers={"Content-Type": "application/json"})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(bad)
    assert e.value.code == 400


def test_the_chat_api_acts_a_direction_between_the_messages(server):
    """POST api/chat: a message that is a direction ({"who", "direct"}) is acted without words between the others,
    told with its times and never classified; one that is no direction is refused."""
    base = server.rsplit("/", 1)[0]
    direct = {"feel": {"name": "curious", "level": 0.8}, "gaze": {"to": ["up", "other"], "natural": False}}
    body = {"me": SELECTIONS["face2"], "other": SELECTIONS["face3"], "rate": 10,
            "messages": [{"who": "other", "text": "안녕! 오늘 뭐 했어?"}, {"who": "me", "direct": direct},
                         {"who": "me", "text": "시험 봤어."}]}

    def post(messages):
        req = urllib.request.Request(f"{base}/api/chat", data=json.dumps({**body, "messages": messages}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as res:
            return json.loads(res.read())

    got = post(body["messages"])
    said, told, after = got["lines"]
    assert told["who"] == "me" and told["direct"] == direct and told["text"] == "" and told["label"] is None
    assert "chars" not in told and not told["blocked"]
    assert said["t1"] <= told["t0"] < told["t1"] <= after["t0"]
    assert got["me"]["lottie"]["op"] == got["other"]["lottie"]["op"]
    plain = post([body["messages"][0], body["messages"][2]])
    assert got["duration"] > plain["duration"] and [l["label"]["source"] for l in plain["lines"]] == ["rule", "rule"]
    # a chat of a direction alone
    alone = post([{"who": "other", "direct": {"gaze": {"to": ["left", "right"]}}}])
    assert alone["me"]["lottie"] and alone["lines"][0]["t0"] > 0
    for bad in ({"who": "me", "direct": {"feel": {"name": "nowhere"}}}, {"who": "me", "direct": "wave"},
                {"who": "me", "direct": {"gaze": {"to": ["up"]}}, "text": "안녕"}, {"who": "them", "direct": direct}):
        with pytest.raises(urllib.error.HTTPError) as e:
            post([body["messages"][0], bad])
        assert e.value.code == 400, bad
    with urllib.request.urlopen(f"{base}/api/chat/options") as res:
        options = json.loads(res.read())
    assert options["feelings"]["curious"] == "궁금함" and "neutral" not in options["feelings"]
    assert options["looks"]["up_left"] == "왼쪽위" and options["looks"]["other"] == "상대" and len(options["looks"]) == 10
    assert options["gestures"]["wave"] == "손흔들기" and set(options["gestures"]) == set(acting_gestures())
    assert options["marks"]["question"] and set(options["marks"]) == set(acting_marks())
    import acting
    assert options["heads"]["tilt"] == "갸웃" and set(options["heads"]) == set(acting.DIRECT_HEADS)
    assert options["places"] == {name: list(xy) for name, xy in acting.DIRECT_LOOKS.items()}
    assert set(options["places"]) == set(options["looks"]) - {"other"}
    assert options["presets"] == acting.DIRECT_PRESETS and options["groups"] == {"idle": "대기", "event": "이벤트", "motion": "모션"}
    # (a direction of the head alone is acted too)
    nod = post([body["messages"][0], {"who": "me", "direct": {"head": ["tilt", "nod"]}}])
    assert nod["lines"][1]["direct"] == {"head": ["tilt", "nod"]} and nod["lines"][1]["t1"] > nod["lines"][1]["t0"]


def test_the_chat_api_has_both_avatars_wait(server):
    """POST api/chat: a message that is a wait ({"wait": s}) is no message for that long: both avatars do idle
    presets by themselves, told with the wait's times; what is no wait is refused."""
    import acting
    base = server.rsplit("/", 1)[0]
    body = {"me": SELECTIONS["face2"], "other": SELECTIONS["face3"], "rate": 10,
            "messages": [{"who": "other", "text": "안녕!"}, {"wait": 12}, {"who": "me", "text": "응, 안녕."}]}

    def post(messages):
        req = urllib.request.Request(f"{base}/api/chat", data=json.dumps({**body, "messages": messages}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as res:
            return json.loads(res.read())

    got = post(body["messages"])
    said, wait, after = got["lines"]
    assert wait["wait"] == 12.0 and wait["who"] is None and wait["label"] is None and "chars" not in wait
    assert wait["t1"] - wait["t0"] == pytest.approx(12.0) and said["t1"] <= wait["t0"] and wait["t1"] <= after["t0"]
    idle = {p["id"] for p in acting.DIRECT_PRESETS if p["group"] == "idle"}
    assert set(wait["idle"]) == {"me", "other"} and wait["idle"]["me"] != wait["idle"]["other"]
    assert all(wait["t0"] < at < wait["t1"] and name in idle for picks in wait["idle"].values() for at, name in picks)
    assert got["me"]["lottie"]["op"] == got["other"]["lottie"]["op"]
    alone = post([{"wait": 6}])  # (a chat that only waits)
    assert alone["me"]["lottie"] and alone["lines"][0]["t1"] - alone["lines"][0]["t0"] == pytest.approx(6.0)
    for bad in ({"wait": 0}, {"wait": "long"}, {"wait": 500}, {"wait": 5, "who": "me"}, {"wait": 5, "text": "안녕"}):
        with pytest.raises(urllib.error.HTTPError) as e:
            post([body["messages"][0], bad])
        assert e.value.code == 400, bad


def test_the_chat_api_tries_larger_looks_and_head_moves(server):
    """POST api/chat with "gains": the same chat acted with the eyes and the head going farther, to compare; told back
    as it was read, none by default, what is no gain refused."""
    base = server.rsplit("/", 1)[0]
    body = {"me": SELECTIONS["face2"], "other": SELECTIONS["face3"], "rate": 10,
            "messages": [{"who": "other", "text": "안녕! 오늘 뭐 했어?"}, {"who": "me", "text": "시험 봤어."}]}

    def post(extra):
        req = urllib.request.Request(f"{base}/api/chat", data=json.dumps({**body, **extra}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as res:
            return json.loads(res.read())

    plain = post({})
    assert "gains" not in plain and "gains" not in post({"gains": {"gaze": 1, "head": 1}})
    big = post({"gains": {"gaze": 2, "head": 1.5, "follow": [0.35, 0.25]}})
    assert big["gains"] == {"gaze": 2.0, "head": 1.5, "follow": [0.35, 0.25]}
    assert big["duration"] == plain["duration"] and [l["t0"] for l in big["lines"]] == [l["t0"] for l in plain["lines"]]
    assert big["me"]["lottie"] != plain["me"]["lottie"], "the chat is drawn the same with larger looks"
    assert post({})["me"]["lottie"] == plain["me"]["lottie"], "the gains of one chat stay on the next"
    for bad in ({"gains": {"gaze": 9}}, {"gains": "big"}, {"gains": {"follow": [2, 0]}}):
        with pytest.raises(urllib.error.HTTPError) as e:
            post(bad)
        assert e.value.code == 400, bad


def acting_gestures():
    """What a direction may name as its gesture: a tag's, or an emotion motion played whole."""
    import acting
    return set(acting.DIRECT_GESTURES)


def acting_marks():
    import acting
    return set(acting.MARK_CLIPS)


def test_the_chat_api_interrupts_the_acting(server):
    """POST api/chat with interruptAt: the chat up to there, the blend into waiting, then waiting; the lines keep
    their times. A time that is no time of the chat is refused."""
    import acting
    import chat_interrupt
    base = server.rsplit("/", 1)[0]
    body = {"me": SELECTIONS["face2"], "other": SELECTIONS["face3"], "rate": 10,
            "messages": [{"who": "me", "text": "안녕! 오늘 정말 기분 좋아. 시험도 끝났어."},
                         {"who": "other", "text": "반가워 ㅋㅋ"}]}

    def post(extra):
        req = urllib.request.Request(f"{base}/api/chat", data=json.dumps({**body, **extra}).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as res:
            return json.loads(res.read())

    whole = post({})
    assert "interrupted" not in whole
    at = round(whole["lines"][0]["t0"] + 1.0, 2)
    fps = whole["me"]["lottie"]["fr"]
    blend = acting.INTERRUPT_BLEND
    started = time.time()
    got = post({"interruptAt": at})
    print(f"the interrupted clip took {time.time() - started:.2f} s to make")
    # only the moments around the cut are baked: a second of the acting, the blend, the waiting (the wait for it does
    # not grow with the chat); "from" is where the clip begins on the chat's clock, "duration" where it ends
    start = chat_interrupt.clip_start(at, chat_interrupt.LEAD, fps)
    assert start > 0
    assert got["interrupted"] == {"at": at, "blend": blend, "from": start / fps}
    assert got["duration"] == pytest.approx(at + blend + chat_interrupt.IDLE, abs=1 / fps)
    clip = got["me"]["lottie"]["op"]
    assert clip == got["other"]["lottie"]["op"]
    assert clip / fps == pytest.approx(chat_interrupt.LEAD + blend + chat_interrupt.IDLE, abs=2 / fps)
    assert [(l["t0"], l["t1"], l["chars"]) for l in got["lines"]] == [(l["t0"], l["t1"], l["chars"]) for l in whole["lines"]]
    # drawn: no pop and no jump from before the cut to after the blend (pipeline/checks.py, as the studio's 점검)
    import checks
    cut = round(at * fps) - start
    around = list(range(max(0, cut - 8), cut + round(blend * fps) + 20))
    for who in ("me", "other"):
        found = checks.frame_issues(checks.render(got[who]["lottie"], around), fps)
        assert not found, f"{who}: {[{k: v for k, v in i.items() if k != 'picture'} for i in found]}"
    # another length of the blend, to compare
    longer = post({"interruptAt": at, "interruptBlend": 0.6})
    assert longer["interrupted"] == {"at": at, "blend": 0.6, "from": start / fps}
    assert longer["me"]["lottie"]["op"] - clip == pytest.approx((0.6 - blend) * fps, abs=1)
    for bad in ({"interruptAt": "soon"}, {"interruptAt": True}, {"interruptAt": -1}, {"interruptAt": 1e6},
                {"interruptAt": at, "interruptBlend": 0}, {"interruptAt": at, "interruptBlend": "long"},
                {"interruptAt": at, "interruptBlend": 11}):
        with pytest.raises(urllib.error.HTTPError) as e:
            post(bad)
        assert e.value.code == 400, bad


DIRECTED = [
    ("a feeling with its gesture", {"feel": {"name": "think", "level": 0.9}, "hold": 2.0}),
    ("a look around, natural", {"gaze": {"to": ["up", "left", "other", "down_right"], "each": 0.8}}),
    ("a look around, as given", {"gaze": {"to": ["left", "right", "up"], "each": 0.6, "natural": False}}),
    ("a feeling and a look", {"feel": {"name": "love", "level": 1.0}, "gaze": {"to": ["other", "up_left"]}, "hold": 3.0}),
    ("spirals for eyes", {"feel": {"name": "dizzy", "level": 0.9}}),
    ("then its avatar speaks", {"feel": {"name": "joy", "level": 0.9}}),
    ("the head's moves", {"head": ["tilt_left", "nod", "shake", "bow"]}),
    # (presets of catalog/direction_presets.json: a look far to a side, a look with a tilt, a look and two moves)
    ("idle_look_far", {"gaze": {"to": [[0.9, -0.1], [-0.9, -0.1]], "each": 2.2, "order": "random"}, "hold": 2.5}),
    ("idle_tilt_at_other", {"gaze": {"to": ["other"], "each": 1.8}, "head": ["tilt"]}),
    ("idle_look_then_nod", {"gaze": {"to": ["left", "right"], "each": 0.8}, "head": ["tilt", "nod"]}),
]


def test_the_presets_drawn_are_the_presets():
    import acting
    by_id = {p["id"]: p["direct"] for p in acting.DIRECT_PRESETS}
    assert all(by_id[what] == direct for what, direct in DIRECTED if what in by_id)
    assert sum(what in by_id for what, _ in DIRECTED) == 3


@pytest.mark.parametrize("what, direct", DIRECTED, ids=[w for w, _ in DIRECTED])
def test_a_direction_is_drawn_without_a_pop_or_a_jump(store, catalog, head_box, what, direct):  # noqa: F811
    """A direction as drawn (pipeline/checks.py, as the studio's 점검): from a message, through the direction, into
    the next message (the other avatar's, or its own: said sadly after a glad direction)."""
    import acting
    import checks
    after = {"who": "me", "text": "시험 망했어. 진짜 속상해.", "emotion": "sad", "intensity": 0.8} \
        if what == "then its avatar speaks" else {"who": "other", "text": "그래."}
    chat = {"lines": [{"who": "other", "text": "안녕!"}, {"who": "me", "direct": direct}, after],
            "rate": None, "at_once": False}
    motion, perf = acting.chat_motions(chat)["me"]
    told = next(l for l in perf.lines if l.get("direct"))
    lottie, missing = catalog_rig.live_compose(catalog, SELECTIONS["face2"], motion, head_box, {})
    assert not missing
    fps = lottie["fr"]
    until = perf.lines[-1]["t1"] if after["who"] == "me" else told["t1"] + 0.5
    frames = list(range(max(0, round(told["t0"] * fps) - 10), min(lottie["op"], round(until * fps))))
    found = checks.frame_issues(checks.render(lottie, frames), fps)
    assert not found, [{k: v for k, v in i.items() if k != "picture"} | {"frame": frames[i["frame"]]} for i in found]


@pytest.mark.parametrize("who", ["me", "other"])
def test_a_wait_is_drawn_without_a_pop_or_a_jump(store, catalog, head_box, who):  # noqa: F811
    """Both avatars waiting, each doing idle presets by itself and blinking more often, as drawn (pipeline/checks.py):
    from a message, through 14 s of waiting, into the next message."""
    import acting
    import checks
    chat = {"lines": [{"who": "other", "text": "안녕!"}, {"wait": 14}, {"who": "me", "text": "응, 안녕."}],
            "rate": None, "at_once": False}
    motion, perf = acting.chat_motions(chat)[who]
    wait = next(l for l in perf.lines if l.get("wait"))
    assert len(wait["idle"]) >= 2
    lottie, missing = catalog_rig.live_compose(catalog, SELECTIONS["face2"], motion, head_box, {})
    assert not missing
    fps = lottie["fr"]
    frames = list(range(max(0, round(wait["t0"] * fps) - 10), min(lottie["op"], round(wait["t1"] * fps) + 20)))
    found = [{k: v for k, v in i.items() if k != "picture"} | {"frame": frames[i["frame"]],
                                                                "moved": what_moved(motion, frames[i["frame"]])}
             for i in checks.frame_issues(checks.render(lottie, frames), fps)]
    # An avatar that waits is so still that the lids shutting are a "jump" to the checks (the frames around a jump
    # must change six times less: while it acts they do not). A blink is no jump: as long as any, the lids going half
    # way and then shut. What is left must be none
    blink = lambda i: i["kind"] == "jump" and all(n.startswith(("shape lids.", "shape eye_pupil.")) for n in list(i["moved"])[:2])  # noqa: E731
    assert [i for i in found if blink(i)], "no blink was seen while it waited (is the avatar that still?)"
    assert not [i for i in found if not blink(i)], [i for i in found if not blink(i)]
    # ...and where the studio joins them, nothing is seen: the chat's last frame and the first and the last frame of
    # a wait alone (played again and again once a chat has played through) are drawn as the same picture
    alone, _ = acting.chat_motions({"lines": [{"wait": 30}], "rate": None, "at_once": False})[who]
    waiting, _ = catalog_rig.live_compose(catalog, SELECTIONS["face2"], alone, head_box, {})
    # (a player shows frames 0 to op - 1, and a motion is back at rest on frame op: the frame that the next
    # animation's first stands for)
    end, = checks.render(checks._through_end(lottie), [lottie["op"]])
    first, = checks.render(waiting, [0])
    last, = checks.render(checks._through_end(waiting), [waiting["op"]])
    # (all three the rest pose. Drawn, they are 100 to 300 px apart along an outfit's seams: as much as two frames of
    # an avatar breathing differ, and under the least the checks call a jump)
    for what, a, b, limit in (("the waiting's end and its start", last, first, checks.JUMP_PX),
                              ("the chat's end and the waiting's start", end, first, checks.JUMP_PX)):
        apart = checks.changed(a, b)
        assert int(apart.sum()) <= limit, \
            f"{what}: {int(apart.sum())} px apart, within {checks._box(apart)}; the chat's last frames move {what_moved(motion, motion.frames)}"


def what_moved(motion, f, most=6):
    """The values of a motion that change most from frame f - 1 to f: {name: (before, after)} (what a pop or a jump
    the checks found at f is made of)."""
    from chat_interrupt import frames_of
    from test_chat_interrupt import flat
    a, b = (flat(x) for x in frames_of(motion, [f - 1, f]))
    names = sorted(a.keys() | b.keys(), key=lambda n: -abs(a.get(n, 0.0) - b.get(n, 0.0)))[:most]
    return {n: (round(a.get(n, 0.0), 3), round(b.get(n, 0.0), 3)) for n in names if abs(a.get(n, 0.0) - b.get(n, 0.0)) > 1e-6}


@pytest.mark.parametrize("at, who", [(1.6, "other"), (4.5, "me"), (7.5, "other")])
def test_an_interrupted_chat_is_drawn_without_a_pop_or_a_jump(store, catalog, head_box, at, who):  # noqa: F811
    """The going over to waiting as drawn (pipeline/checks.py, as the studio's 점검), interrupted while an arm is
    raised in a gesture, while a line is said, and while an eye effect is on."""
    import acting
    import chat_interrupt
    import checks
    from test_chat_interrupt import CHAT
    motion, _ = chat_interrupt.interrupted(CHAT, at)[who]
    lottie, missing = catalog_rig.live_compose(catalog, SELECTIONS["face2"], motion, head_box, {})
    assert not missing
    fps = lottie["fr"]
    cut = round(at * fps)
    around = list(range(max(0, cut - 8), cut + round(acting.INTERRUPT_BLEND * fps) + 20))
    found = checks.frame_issues(checks.render(lottie, around), fps)
    assert not found, [{k: v for k, v in i.items() if k != "picture"} | {"frame": around[i["frame"]]} for i in found]


@pytest.fixture(scope="module")
def v2_server(store):  # noqa: F811
    """The studio with the acting model (format v2; a stand-in: tests/fake_llm.py)."""
    import fake_llm
    url, _, stop = fake_llm.start()
    yield from run_server(store, {"ACTING_URL": url, "ACTING_FORMAT": "v2"})
    stop()


def test_the_chat_api_acts_the_acting_classifier_sentence_by_sentence(v2_server):
    """v2: each sentence as the model says (the first glad and waving; the next sad, its unsure cheer not done)."""
    base = v2_server.rsplit("/", 1)[0]
    body = {"me": SELECTIONS["face2"], "other": SELECTIONS["face2"],
            "messages": [{"who": "me", "text": "안녕! 나 생일 까먹었어."}]}
    req = urllib.request.Request(f"{base}/api/chat", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as res:
        line = json.loads(res.read())["lines"][0]
    assert line["label"]["format"] == "v2"
    # (the budget: "안녕!" too brief for a face of its own, the gladness passes over the sad face, the wave played)
    assert [(a["emotion"], a["glance"], a["gesture"]) for a in line["acted"]] == [("sad", "joy", "wave"),
                                                                              ("sad", None, None)]
    assert line["ruled"] == ["wave", "celebrate"]  # "생일": the word rule would have celebrated



@pytest.fixture(scope="module")
def v6_server(store):  # noqa: F811
    """The studio with the acting model in format v6 (a stand-in: tests/fake_llm.py; one gesture kept, one not)."""
    import fake_llm
    url, _, stop = fake_llm.start()
    yield from run_server(store, {"ACTING_URL": url, "ACTING_FORMAT": "v6"})
    stop()


def test_the_chat_api_acts_the_v6_gestures_it_keeps(v6_server):
    """v6: the first sentence's wave (how sure: 0.30, no threshold) is played; the second's hand on the chest with a
    loving face is left out (CUE_SKIP_FACES)."""
    base = v6_server.rsplit("/", 1)[0]
    body = {"me": SELECTIONS["face2"], "other": SELECTIONS["face2"],
            "messages": [{"who": "me", "text": "안녕! 나 생일 까먹었어."}]}
    req = urllib.request.Request(f"{base}/api/chat", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as res:
        line = json.loads(res.read())["lines"][0]
    assert line["label"]["format"] == "v6" and [b["cue_kept"] for b in line["label"]["beats"]] == ["wave", "none"]
    gestures = [a["gesture"] for a in line["acted"]]
    assert "wave" in gestures and "chest" not in gestures, gestures



def test_the_chat_api_makes_both_avatars_on_entering(server):
    """POST api/chat/prepare (the 채팅 tab on entering): an item not made yet (a hair here) is made, its look and
    the talk, so the chat draws the whole avatar, not the face alone."""
    base = server.rsplit("/", 1)[0]
    other = {**SELECTIONS["face2"], "hair": "hair011"}
    post = lambda path, body: json.loads(urllib.request.urlopen(urllib.request.Request(  # noqa: E731
        f"{base}/{path}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}),
        timeout=600).read())
    got = post("api/chat/prepare", {"me": SELECTIONS["face2"], "other": other})
    assert "hair/hair011" in got["made"] and not got["missing"]
    assert post("api/chat/prepare", {"me": SELECTIONS["face2"], "other": other}) == {"made": [], "missing": []}
    chat = post("api/chat", {"me": SELECTIONS["face2"], "other": other, "messages": [{"who": "other", "text": "안녕"}]})
    assert not chat["other"]["missing"]


def test_the_page_and_its_data_are_never_cached(server):
    """A new sample dialogue shows on the next visit: the page and its JSON come with no-store (a browser
    kept the old sample list without it)."""
    base = server.rsplit("/", 1)[0]
    for path in ("viewer.html", "acting_samples.json", "api/manifest"):
        with urllib.request.urlopen(f"{base}/{path}") as res:
            assert res.headers.get("Cache-Control") == "no-store", path


def test_the_selection_core_gives_the_results_it_gave_before_it_moved(server):
    """The studio's selection · rules · palette calculations (catalog/studio/avatar-core.js, which the release viewer
    page loads too) give, in the page, what they gave in avatar.js before they moved: resolveAvatar,
    effectiveSelection and disableState of every SELECTIONS entry, defaultSelection(), and applySelection of the
    default with one item swapped in (tests/fixtures/viewer_core_expected.json, written by tests/viewer_core.js)."""
    out = subprocess.run(["node", str(ROOT / "tests" / "viewer_core.js"), server, json.dumps(SELECTIONS)],
                         check=True, capture_output=True, text=True, cwd=ROOT).stdout
    expected = json.loads((ROOT / "tests" / "fixtures" / "viewer_core_expected.json").read_text())
    got = json.loads(out)
    assert got.keys() == expected.keys()
    for key in expected:
        assert got[key] == expected[key], key
