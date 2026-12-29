"""The item editor's page logic (catalog/studio/items.js, itemedit.js, history.js) in node, the rest of the studio stood
in for (tests/viewer_item_logic.js): no browser and no server."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


def run(scenario, *args):
    done = subprocess.run(["node", str(ROOT / "tests" / "viewer_item_logic.js"), scenario, *args],
                          capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def plan_item(html, item):
    """The HTML of one item of a plan card (its <div> up to the next item's, the length, an ask or the card's hint)."""
    m = re.search(rf'<div class="plan-item[^"]*" data-item="{item}"(.*?)(?=<div class="plan-item[ "][^>]*data-item=|'
                  rf'<div class="plan-item plan-length|<div class="plan-ask|<p class="plan-)', html, re.S)
    assert m, (item, html)
    return m.group(0)


def test_the_works_list_deletes_what_is_not_saved_once_agreed():
    out = run("works-trash")
    deletes, asked = out["declined"]
    assert deletes == [] and "저장하지 않은 시안 2개가" in asked and "(저장된 움직임은 지워지지 않습니다)" in asked, asked
    assert out["deleted"][0] == [["api/item-drafts/delete", {"ids": ["k3", "k4"]}]], out["deleted"]  # (after k2, the save)
    assert "작업을 삭제했습니다" in out["deleted"][1], out["deleted"]
    assert out["refused"] == "작업을 삭제하지 못했습니다: <b>디스크</b>", out["refused"]  # (a toast: shown as text)


def test_the_works_list_sits_left_of_the_items_and_no_v1_tab_is_left():
    html = (ROOT / "catalog" / "viewer.html").read_text()
    assert re.findall(r'<button type="button" data-mode="(\w+)"', html) == ["edit", "saved", "motion", "rig", "lab", "check", "package"]
    items = html[html.index('<div class="filter-row"><span class="works" id="item-works" hidden>'):]
    assert items.index('id="btn-item-works"') < items.index('id="groups"') < items.index('id="items-filter"'), items[:400]

def test_the_hair_editor_previews_a_motion_and_picks_no_place():
    """The editor on a hair: 「아바타에 입혀 보기」 by default (a hair alone is hard to read), a box of the studio's motions
    to preview it in (the server's pick first), the card's parts moving whole (no boxes to pick, no side), a strength
    picked sent with the save. An accessory opened after it is alone again, with no motion box."""
    out = run("hair-editor")
    o = out["opened"]
    assert o["tab"] == "hair" and o["hidden"] is False and o["value"] == "tease", o
    assert o["options"] == [["tease", "놀리기"], ["hop", "폴짝"]] and o["alone"] is False and o["motion"] == "tease", o
    assert "앞머리 따라 출렁 보통" in o["item"], o
    assert out["card"] == {"whole": True, "pick": False, "side": False}, out["card"]
    assert out["hop"] == "hop", out
    assert out["saved"] == {"item": "hair017", "strength": "strong"}, out["saved"]
    assert out["accessory"] == {"hidden": True, "alone": True, "motion": False, "tab": "bditem"}, out["accessory"]


# ---------------------------------------------------------------- 악세사리 · 바디템 (items.js)
def test_an_accessory_with_no_motion_is_recommended_one():
    """「자동 추천」 is in the editor of an accessory with no motion (not one that moves, not a hair): pressed, the request
    box gets the recommend request (a request written there is thrown away only once agreed to) and a plan is asked with
    it; the card comes as Claude's and nothing is saved."""
    out = run("item-recommend")
    assert out["shut"] == {"hidden": False, "disabled": True, "title": "API 키가 없습니다. 「연결 설정」에서 넣어 주세요"}, out
    assert out["still"] == {"hidden": False, "disabled": False} and out["moving"] is True, out  # (drawn again)
    assert out["kept"] == {"request": "내가 쓴 글", "plans": 0} and out["request"] == out["recommend"], out
    assert out["body"] == {"item": "backitem004", "request": out["recommend"]}, out["body"]
    assert "느리고 잔잔하게" in out["recommend"] and "1~2곳" in out["recommend"], out["recommend"]
    assert out["came"] == {"fromAi": True, "request": out["recommend"], "saves": 0}, out["came"]
    assert out["hair"] is True, out


def test_the_item_editors_preview_is_a_still_with_a_ring_while_it_is_made():
    """Each time the editor asks for its preview (opened, the card changed, the view switched) the still picture is
    drawn with the ring over it, the item alone cut to the area its last preview had; 「모션 재생」 waits for it."""
    out = run("editor-still")
    alone = {"box": [7, 281, 540, 541], "only": True}
    assert out["opening"] == {"busy": True, "still": alone, "mode": "itemedit", "play": True}, out["opening"]
    assert out["opened"] == {"busy": False, "play": False}, out["opened"]
    assert out["again"] == {"busy": True, "still": alone}, out["again"]
    assert out["avatar"] == {"busy": True, "still": {"box": None, "only": False}}, out["avatar"]
    assert out["avatarPlayed"] is False, out


def test_the_item_editors_delete_takes_the_items_motion_out_once_agreed():
    """An item that moves (an effect alone too) has a red 「삭제」. It asks first (no: nothing sent); yes saves no settings
    for the item (an accessory: rules {}, out of accessory_parts.json; a hair: both parts off) and asks the item anew, the
    card changed thrown away. One that does not move has none; a hair too short to bend asks no plan either."""
    out = run("item-delete")
    assert out["moving"] is True and out["effect"] is True and out["hair"] is True, out
    assert out["cancelled"] == {"asked": 1, "saves": 0}, out["cancelled"]
    deleted = out["deleted"]
    assert deleted["save"] == {"item": "backitem004", "rules": {}} and deleted["askedAgain"] == 1 and "삭제" in deleted["toast"], deleted
    assert [deleted[k] for k in ("del", "parts", "changed", "saving")] == [False, 0, False, False], deleted
    off = {"follow": "off", "wind": None}
    assert out["hairDeleted"] == {"asked": 1, "save": {"item": "hair017", "settings": {"front": off, "back": off}}, "del": False}, out
    short = out["short"]
    assert short["del"] is False and short["ask"] is True and short["title"] == "이 헤어는 짧아서 휘는 곳이 없습니다", short
    assert "짧아서 움직이지 않음" in short["item"], short


def test_the_item_grids_filter_and_badges():
    out = run("item-filter")
    assert out["kept"] == {"all": ["backitem004", "backitem009", "hair017", "hair005"], "moving": ["backitem004", "hair017"],
                           "still": ["backitem009", "hair005"], "new": ["backitem009"], "todo": ["backitem004"]}, out["kept"]
    assert out["todo"] == ["다시 맞춰야 함: <b>그림</b>", ""], out["todo"]
    three = [["전체", False], ["움직임 있음", False], ["움직임 없음", False]]
    assert out["filters"] == [*three, ["신규", True], ["할 일 1", False]] and out["none"] == [["전체", True], *three[1:]], out


def test_the_editor_shows_an_items_saved_motion_as_a_plan():
    """An item opens with its saved motion as a plan
    card: each part in a sentence, 「지금 있는 움직임」, its one choice 「지금 그대로」 (the server's sentence not said twice).
    The AI's card marks 핵심, says each choice's move in the server's words, and its words are escaped; the button
    reads 「다시 연출안 생성하기」 over it."""
    out = run("item-card")
    assert out["title"] == "백아이템 · backitem004" and out["button"] == "연출안 받기", out
    saved = out["saved"]
    left = plan_item(saved, "p1")
    assert '<span class="plan-tag" title="이 아이템이 지금 하는 움직임입니다">지금 있는 움직임</span>' in left, left
    assert "<b>지금 그대로</b><br>저장된 움직임을 그대로 둡니다" in left and "item-said" not in left, left
    assert "참고: 지금 이 아이템이 쓰는 「날개 파닥임」 움직임입니다" in left, left
    assert "프리뷰 박스 1개 · 화면 왼쪽만" in left and 'data-act="pick"' in left and ">프리뷰에서 고르기</button>" in left, left
    assert 'name="item-side-p1"' in left and "가운데에 걸친 그림은 한쪽만" in left, left  # (an element across the middle)
    # (저장 and 되돌리기 are the editor's, in its right column: the card keeps 다시 다듬기)
    assert "저장된 움직임입니다" in saved and 'data-act="save"' not in saved and 'data-act="refine"' in saved, saved
    ai = out["ai"]
    assert re.search(r'<div class="plan-item key[ "][^>]*data-item="p1"', ai) and "plan-key" not in plan_item(ai, "p2"), ai
    assert '<span class="item-said">→ &lt;u&gt;말&lt;/u&gt;</span>' in ai, ai
    for raw in ("<img src=x", "<b>왼쪽", "<i>크게", "<u>말", "<script>", "<s>고침"):
        assert raw not in ai, raw
    assert "그대로는 만들 수 없는 요청: 「&lt;script&gt;x&lt;/script&gt;」" in ai and 'name="item-ask-0"' in ai, ai
    assert out["aiButton"] == "다시 연출안 생성하기", out


def test_the_item_cards_choices_preview_at_once_and_stop_a_save_as_the_server_would():
    """A choice, ✕, the side and the places picked on the preview's boxes change the card and the preview with no AI
    (the card's plan sent); a part with no place moves nothing (left out of the preview) and stops 저장, then an ask
    with no way picked; 저장 sends the plan and opens the saved settings' card again; 되돌리기 brings that back."""
    out = run("item-acts")
    option = out["option"]
    assert option["previews"] == 1 and option["body"]["item"] == "backitem004", option
    on = [o["id"] for o in option["body"]["plan"]["items"][0]["options"] if o["on"]]
    assert on == ["now"] and re.search(r'<div class="plan-item key changed"[^>]*data-item="p1"', option["card"]), option
    assert out["removed"]["removed"] is True and "뺀 부분입니다. 저장하면 이 움직임이 없어지고" in out["removed"]["card"], out["removed"]
    assert out["side"] == ""
    pick = out["pick"]
    assert pick["focus"] == "p1" and pick["overlay"] is False and pick["boxes"].count('class="el on"') == 1, pick
    assert out["picked"] == [1, 2]  # (the smaller box under the press: the star)
    assert out["empty"] == {"previewed": ["p2"], "block": "왼쪽 날개: 움직일 곳을 프리뷰에서 하나 이상 골라 주세요"}, out["empty"]
    assert out["emptySave"] == {"posts": 0, "toast": "왼쪽 날개: 움직일 곳을 프리뷰에서 하나 이상 골라 주세요"}, out["emptySave"]
    assert out["askBlock"] == "그대로 만들 수 없는 요청의 만들 방법을 골라 주세요" and out["wayBlock"] == "", out
    assert out["comment"] == "다시 다듬기 (코멘트 1)", out
    save = out["save"]
    assert save["item"] == "backitem004" and save["plan"]["asks"][0]["picked"] == "body", save
    assert save["plan"]["items"][1]["comment"] == "더 천천히" and save["plan"]["items"][0]["elements"] == [1], save
    assert out["afterSave"] == {"infos": 2, "fromAi": True, "saved": True}, out["afterSave"]  # (the card stays)
    assert out["edited"] is False and out["reverted"] is True, out


def test_asking_for_an_items_plan_and_refining_it():
    """연출안 받기 sends the item and the request (no card); over the AI's card the button reads 「다시 연출안 생성하기」
    and asks first (취소 sends nothing); 다시 다듬기 sends the card as left with its comments and the request it was
    asked with; the saved card changed asks first too; refined by its comments alone it goes with a request of its own."""
    out = run("item-ask")
    assert out["first"] == {"took": True, "yeses": 0} and out["body"] == {"item": "backitem004", "request": "날개를 크게"}, out
    came = out["came"]
    assert came["fromAi"] is True and came["request"] == "날개를 크게" and came["button"] == "다시 연출안 생성하기", came
    assert came["toast"] == "연출안을 받았습니다 (0초, 약 $0.012)" and "Claude가 쓴 안입니다" in came["card"], came
    assert "고친 곳 1" in came["card"] and "&lt;b&gt;꼬리&lt;/b&gt;" in came["card"], came
    anew = out["anew"]
    assert anew["took"] is False and anew["plans"] == 1 and anew["yes"]["title"] == "연출안을 다시 생성할까요?", anew
    assert anew["yes"]["opts"] == {"ok": "다시 하기", "cancel": "취소"} and "저장된 움직임은 그대로 남습니다" in anew["yes"]["text"], anew
    refine = out["refine"]
    assert refine["request"] == "날개를 크게" and refine["planRequest"] == "날개를 크게", refine
    assert refine["plan"]["items"][1]["comment"] == "더 천천히", refine
    assert out["savedEdited"] == {"yes": "연출안을 받을까요?", "plans": 2}, out["savedEdited"]
    by = out["byComments"]
    assert by["request"] == "코멘트대로 고쳐 주세요" and "planRequest" not in by, by
    assert out["byCommentsAsked"] == 0, out  # (the saved card refined by its comments: nothing to lose, nothing asked)
    assert by["plan"]["items"][0]["comment"] == "더 크게", by


def test_the_item_editor_opens_on_the_item_alone():
    """「움직임」 opens the editor (the grid going back to its slot), the item's saved motion as the card, the preview of the item
    alone (its area the overlay's viewBox, so the boxes sit on it); 「아바타에 입혀 보기」 asks for the whole canvas; a
    face of no motion shuts it and draws the item alone; 「모션 재생」 plays it from the start."""
    out = run("itemedit-open")
    opened = out["opened"]
    assert opened["mode"] == "itemedit" and opened["tab"] == "bditem" and opened["infos"] == [{"item": "backitem004"}], opened
    assert opened["title"] == "백아이템 · backitem004" and "백아이템 · backitem004" in opened["item"], opened
    assert "지금 있는 움직임" in opened["card"] and opened["alone"] is True, opened
    assert out["overlayAlone"] == "7 281 533 260", out
    assert out["avatar"] == {"alone": False, "overlay": "0 0 545 763"}, out["avatar"]
    assert out["replayed"] == 1, out
    assert out["faceless"] == {"disabled": True, "alone": True}, out["faceless"]


def test_leaving_the_item_editor_with_the_card_changed_asks_first():
    out = run("itemedit-leave")
    assert out["untouched"] == {"ok": True, "asked": 0}, out
    assert out["cancelled"] == {"ok": False, "asked": 1} and out["stayed"] == "itemedit", out
    assert out["agreed"] is True and out["back"] == {"mode": "edit", "tab": ["bditem", "bditem"]}, out


def test_saving_in_the_item_editor_keeps_the_card():
    """저장 sends the card's plan with the request it was asked with; the card stays the AI's, the part taken out gone,
    the rest the item's now; nothing is left to save (its words are the AI's, not the saved settings')."""
    out = run("itemedit-save")
    assert out["before"] == {"saved": False, "save": False}, out["before"]
    after = out["after"]
    assert after["body"]["request"] == "날개를 크게" and after["body"]["item"] == "backitem004", after
    assert [i["removed"] for i in after["body"]["plan"]["items"]] == [False, True], after
    assert after["ids"] == ["p1"] and after["base"] is True and after["changed"] is False and after["saved"] is True, after
    assert after["fromAi"] is True and after["infos"] == 2 and after["save"] is True, after


def test_an_item_saved_points_to_the_work_export():
    said = run("itemedit-save")["after"]["toast"]
    assert said.startswith("backitem004 저장함 · 아이템을 다시 생성합니다. 개발자에게 넘기려면 상단 「작업 ▾」의 「작업 내보내기」를 누르세요"), said


def test_the_item_editor_keeps_each_plan_and_save_as_a_version_to_go_back_to():
    """이력: 「저장된 움직임」 first, then each plan asked or refined and each save as vN, newest first, going on from the
    version shown; pressing a version opens its plan (asked first only when the card was changed); words escaped."""
    out = run("itemedit-versions")
    assert 'data-v="0"' in out["start"] and "저장된 움직임" in out["start"] and 'data-v="1"' not in out["start"], out["start"]
    first = out["first"]
    assert "from" not in first["body"] and first["shown"] == 1, first
    assert re.search(r'<li class="[^"]*selected[^"]*" data-v="1"', first["history"]), first["history"]
    assert "시안 1 · " in first["history"] and "연출안 · 날개를 &lt;b&gt;크게&lt;/b&gt;" in first["history"], first["history"]
    assert "<b>크게" not in first["history"], first["history"]
    assert out["second"] == {"from": "i1", "shown": 2, "count": 2}, out["second"]
    assert out["v1"] == {"shown": 1, "asked": 0, "request": "날개를 <b>크게</b>", "fromAi": True, "comment": ""}, out["v1"]
    assert out["kept"] == {"shown": 1, "asked": 1}, out["kept"]
    assert out["saved"] == {"shown": 0, "fromAi": False, "savedCard": True}, out["saved"]
    save = out["save"]
    assert save["from"] == "i2" and save["shown"] == 3 and "시안 3 · " in save["history"] and "저장 · " in save["history"], save
    assert save["history"].index('data-v="3"') < save["history"].index('data-v="2"') < save["history"].index('data-v="1"'), save
    assert out["pressed"] == 1, out
    assert out["reverted"] == {"shown": 0, "selected": True} and out["reopened"] == 1, out


def test_the_item_editor_exports_its_preview_as_a_lottie_and_a_gif():
    out = run("itemedit-export")
    assert out["before"] == {"lottie": True, "gif": True}, out["before"]  # (no preview yet)
    assert out["ready"] == {"lottie": False, "gif": False} and out["going"] == {"lottie": True, "gif": True}, out
    lottie = out["lottie"]
    assert lottie["post"] == {"motion": "backitem004_item", "lottie": {"op": 60, "fr": 30, "w": 533, "h": 260}}, lottie
    assert lottie["note"] == {"text": "Lottie를 저장했습니다", "path": "output/2026-11-12_01/draft_v1.json"}, lottie
    gif = out["gif"]
    assert gif["post"]["motion"] == "backitem004_item" and gif["note"]["text"] == "GIF를 저장했습니다", gif
    assert gif["buttons"] == {"lottie": False, "gif": False}, gif
    assert out["failed"] == {"toast": "내보내지 못했습니다: Lottie를 그리지 못했습니다", "notes": 2}, out["failed"]
    failed = out["previewFailed"]  # (the preview the card asked for failed: the one shown before is no longer exported)
    assert failed["buttons"] == {"lottie": True, "gif": True} and failed["after"] == failed["posts"], failed
    assert failed["status"] == "프리뷰를 만들지 못했습니다: 두 부분이 같은 곳을 움직입니다", failed


def test_the_item_works_are_one_an_item_and_open_on_its_newest_version():
    """작업 내역 ▾ on the 아이템 tab: an item's versions together whatever the openings, listed while the newest is not a
    save, its cell 「작업 중」 (the grid drawn again only when that changed); a row opens the item editor on its newest
    version with every version read in 이력 (one no longer kept left out and said); 「움직임」 brings them too, the saved
    settings shown."""
    out = run("works-items")
    assert out["listed"] == [["bditem", "backitem004", ["k1", "k2", "k3", "k4"], ["k4"]]], out["listed"]
    assert out["working"] == [True, False] and out["edits"] == 1 and out["editsAgain"] == 1, out
    assert out["button"] == '작업 내역 <span class="count">1</span>', out["button"]
    assert '<span class="slot">백아이템 · </span><b>backitem004</b><span class="wk">새 움직임</span>' in out["html"], out["html"]
    opened = out["opened"]
    assert opened["mode"] == "itemedit" and opened["tab"] == "bditem" and opened["asked"] == ["k1", "k2", "k3", "k4"], opened
    assert opened["versions"] == [[1, "k2", "plan", "요청 k2"], [2, "k3", "save", "요청 k3"], [3, "k4", "plan", "요청 k4"]], opened
    assert opened["shown"] == 3 and opened["read"] == "버전 k4의 연출안" and opened["listClosed"] is True, opened
    assert opened["toast"].endswith("은 더 읽을 수 없어 뺐습니다") and "시안(날개)" in opened["toast"], opened
    assert out["plain"] == {"versions": ["k2", "k3", "k4"], "shown": 0}, out["plain"]
