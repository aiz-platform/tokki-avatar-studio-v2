"""The studio server's AI settings, and what a 내보내기 writes: a GIF, and what is shown in the Finder (a real server on a
free port, every file in a folder of the test's own)."""
import json
import os
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import local_settings  # noqa: E402
import lottie_compat  # noqa: E402
import studio_server  # noqa: E402
from studio_fixtures import _raw, server  # noqa: E402,F401


def test_the_settings_never_send_the_key_back(server, tmp_path):
    out = server.post("/api/motion-ai/settings", {"mode": "api", "apiKey": "sk-ant-secret-wxyz"})
    assert out["keyTail"] == "wxyz" and out["keySet"] and out["mode"] == "api" and "secret" not in json.dumps(out)
    assert server.get("/api/motion-ai/settings") == out
    assert local_settings.read_env(tmp_path / ".env.local") == {"MOTION_AI": "api",
                                                                 "ANTHROPIC_API_KEY": "sk-ant-secret-wxyz"}
    assert os.environ["ANTHROPIC_API_KEY"] == "sk-ant-secret-wxyz"
    out = server.post("/api/motion-ai/settings", {"mode": "claude-code", "apiKey": "", "model": "claude-x-1",
                                                  "effort": "max"})
    assert (out["mode"], out["keyTail"], out["model"], out["effort"]) == \
        ("claude-code", "wxyz", "claude-x-1", "max")  # (an empty key: the key as it was)
    timing = (tmp_path / "timing.jsonl").read_text()
    assert "POST /api/motion-ai/settings" in timing and "secret" not in timing
    out = server.post("/api/motion-ai/settings", {"maxTokens": 20000})
    assert out["maxTokens"] == 20000 and out["spentTotalUsd"] == 0
    assert local_settings.read_env(tmp_path / ".env.local")["MOTION_AI_MAX_TOKENS"] == "20000"
    out = server.post("/api/motion-ai/settings", {"maxTokens": 128000})
    assert out["maxTokens"] == 128000
    for bad in ({"mode": "openai"}, {"effort": "huge"}, {"model": "a b"},
                {"apiKey": "sk-ant-x\nMOTION_AI=fake"}, {"apiKey": 3}, ["api"], {"maxTokens": 0},
                {"maxTokens": 128001}, {"maxTokens": 1500.5}, {"maxTokens": True}, {"maxTokens": "16000"}):
        err = server.post("/api/motion-ai/settings", bad, expect=400)["error"]
        assert "sk-ant" not in err
    assert local_settings.read_env(tmp_path / ".env.local")["MOTION_AI"] == "claude-code"


def test_settings_have_no_daily_limit(server, tmp_path):
    assert "dailyUsd" not in local_settings.ai_settings()
    assert "dailyUsd" not in server.get("/api/motion-ai/settings")
    with pytest.raises(ValueError, match="모르는 설정"):
        studio_server.clean_ai_settings({"dailyUsd": 5})
    assert "모르는 설정" in server.post("/api/motion-ai/settings", {"dailyUsd": 5}, expect=400)["error"]
    assert not (tmp_path / ".env.local").exists()  # (nothing of it written)


def test_another_site_cannot_spend_delete_or_set(server, tmp_path):
    """A page of another site open in the designer's browser can send a simple (text/plain, no preflight) POST to
    127.0.0.1: the endpoints that spend the team's key, delete a designer's motion or write .env.local take JSON only
    (so a request of another site needs a preflight, which this server never answers) and refuse an Origin that is
    not this server's own (403). The studio page's own requests (same origin, JSON) go on."""
    port = server.base.rsplit(":", 1)[1]
    jobs_before = len(server.get("/api/jobs"))
    posts = [("/api/motion-ai/settings", {"mode": "api", "apiKey": "sk-ant-evil-0000"}),
             ("/api/motion-v2/create", {"request": "돈 쓰기"}),
             ("/api/motion-v2/trash", {"do": "trash", "name": "m2_00000000"}),
             ("/api/export/reveal", {"path": "output"})]
    for path, body in posts:
        data = json.dumps(body).encode()
        for origin in ("http://evil.example", "null", f"http://evil.example:{port}", f"https://127.0.0.1:{port}"):
            status, out = _raw(server, "POST", path, data, {"Content-Type": "application/json", "Origin": origin})
            assert status == 403 and "다른 사이트" in out["error"], (path, origin, status, out)
        for kind in ("text/plain", "application/x-www-form-urlencoded", None):
            status, out = _raw(server, "POST", path, data, {"Content-Type": kind} if kind else {})
            assert status == 415 and "JSON" in out["error"], (path, kind, status, out)
    for path in ("/api/motion-ai/settings", "/api/motion-v2"):
        status, out = _raw(server, "GET", path, headers={"Origin": "http://evil.example"})
        assert status == 403, (path, status, out)
    assert not (tmp_path / ".env.local").exists() and os.environ["MOTION_AI"] == "fake"
    assert len(server.get("/api/jobs")) == jobs_before

    # the studio page's own: no Origin (a GET), or its own one, with JSON
    for origin in (f"http://127.0.0.1:{port}", f"http://localhost:{port}"):
        status, out = _raw(server, "POST", "/api/motion-ai/settings", json.dumps({"model": "claude-x-1"}).encode(),
                           {"Content-Type": "application/json; charset=utf-8", "Origin": origin})
        assert status == 200 and out["model"] == "claude-x-1", (origin, status, out)
        status, out = _raw(server, "GET", "/api/motion-v2", headers={"Origin": origin})
        assert status == 200
    assert _raw(server, "GET", "/api/motion-ai/settings")[0] == 200


def test_the_settings_screen_has_the_most_tokens_and_all_the_spending():
    root = Path(__file__).resolve().parent.parent / "catalog"
    html, js = (root / "viewer.html").read_text(), (root / "studio" / "settings.js").read_text()
    assert 'id="settings-max-tokens"' in html and "maxTokens" in js and "spentTotalUsd" in js
    assert 'max="128000"' in html and "128000" in js and "spentTodayUsd" in js
    assert "settings-daily" not in html + js and "dailyUsd" not in js and "하루 상한" not in html + js
    assert "MOTION_AI_MAX_TOKENS=" in (root.parent / ".env.sample").read_text()


def test_the_page_sends_its_motion_requests_as_json():
    """The page's POSTs to these endpoints all say Content-Type: application/json (the server takes no other)."""
    root = Path(__file__).resolve().parent.parent / "catalog" / "studio"
    js = (root / "settings.js").read_text()
    posts = js.count('method: "POST"')
    assert posts and js.count('"Content-Type": "application/json"') == posts


# ---------------------------------------------------------------- an exported GIF: the Lottie drawn frame by frame
def sliding_box(color, opacity=100, frames=12, fr=30, size=(545, 763), hold=0, still=False):
    """A small Lottie: a 120 px square of `color` (opacity %) sliding right across the canvas; it stays where it starts
    through frame `hold` (frames 0..hold are the same picture), or never moves at all (`still`)."""
    ease = {"i": {"x": [0.5], "y": [0.5]}, "o": {"x": [0.5], "y": [0.5]}}
    held = [{"t": hold, "s": [100, size[1] // 2], **ease}] if hold else []
    position = {"a": 0, "k": [100, size[1] // 2]} if still else {"a": 1, "k": [
        {"t": 0, "s": [100, size[1] // 2], **ease}, *held, {"t": max(frames - 1, 1), "s": [400, size[1] // 2]}]}
    box = {"ty": "gr", "it": [
        {"ty": "rc", "s": {"a": 0, "k": [120, 120]}, "p": {"a": 0, "k": [0, 0]}, "r": {"a": 0, "k": 0}},
        {"ty": "fl", "c": {"a": 0, "k": color}, "o": {"a": 0, "k": 100}},
        {"ty": "tr", "p": {"a": 0, "k": [0, 0]}, "a": {"a": 0, "k": [0, 0]}, "s": {"a": 0, "k": [100, 100]},
         "r": {"a": 0, "k": 0}, "o": {"a": 0, "k": 100}}]}
    return {"v": "5.7.0", "fr": fr, "ip": 0, "op": frames, "w": size[0], "h": size[1], "nm": "x", "assets": [],
            "layers": [{"ty": 4, "ind": 1, "ip": 0, "op": frames, "st": 0, "nm": "box", "shapes": [box], "ks": {
                "o": {"a": 0, "k": opacity}, "r": {"a": 0, "k": 0}, "a": {"a": 0, "k": [0, 0]},
                "s": {"a": 0, "k": [100, 100]}, "p": position}}]}


def gif_of(tmp_path, out):
    from PIL import Image
    return Image.open(tmp_path / out["path"])


def test_a_lottie_exported_as_a_gif_has_every_frame_at_its_rate_on_the_previews_white(tmp_path, monkeypatch):
    monkeypatch.setattr(studio_server, "OUTPUT_DIR", tmp_path / "output")
    out = studio_server.export_gif({"motion": "slide", "lottie": sliding_box([1, 0, 0, 1], opacity=50)})
    day = out["folderName"]
    assert out["path"] == f"output/{day}/slide.gif" and out["folder"] == f"output/{day}" and re.fullmatch(
        r"\d{4}-\d{2}-\d{2}_01", day), out
    assert out["frames"] == 12 and out["bytes"] == (tmp_path / out["path"]).stat().st_size > 0
    gif = gif_of(tmp_path, out)
    assert gif.format == "GIF" and gif.n_frames == 12 and gif.info["loop"] == 0 and "transparency" not in gif.info
    assert gif.size == (400, 560)  # (545 x 763 scaled to 400 wide, aspect kept)
    assert studio_server.GIF_BACKGROUND == (255, 255, 255)
    centres, total = [], 0
    for n in range(gif.n_frames):
        gif.seek(n)
        total += gif.info["duration"]
        rgb = gif.convert("RGB")
        assert rgb.getpixel((2, 2)) == (255, 255, 255) and rgb.getpixel((397, 557)) == (255, 255, 255)  # (opaque white)
        centres.append(rgb.getpixel((round((100 + 300 * n / 11) * 400 / 545), round(380 * 400 / 545))))
    assert total == 400  # (12 frames at 30 fps)
    # the box moves (it is in the frame it should be in) and, 50 % red on white, is a pink (not the dark red of
    # a premultiplied colour laid on as if it were not)
    for pixel in centres:
        assert abs(pixel[0] - 255) <= 3 and abs(pixel[1] - 128) <= 6 and abs(pixel[2] - 128) <= 6, centres
    gif.seek(0)
    first = gif.convert("RGB")
    assert first.getpixel((round(100 * 400 / 545), round(380 * 400 / 545))) != (255, 255, 255)
    assert first.getpixel((round(400 * 400 / 545), round(380 * 400 / 545))) == (255, 255, 255)  # (not there yet)
    assert not list((tmp_path / "output" / day).glob(".*"))  # (no temporary file left)
    # (another Lottie in the same process is its own picture, and the next export of that 내보내기 goes in its folder)
    again = studio_server.export_gif({"motion": "blue", "lottie": sliding_box([0, 0, 1, 1], frames=3, size=(200, 280)),
                                      "folder": day})
    assert again["folderName"] == day and again["path"] == f"output/{day}/blue.gif" and again["frames"] == 3
    blue = gif_of(tmp_path, again)
    assert blue.size == (200, 280) and blue.convert("RGB").getpixel((100, 140)) == (0, 0, 255)  # (not scaled up)
    assert sorted(p.name for p in (tmp_path / "output" / day).iterdir()) == ["blue.gif", "slide.gif"]
    # (a new 내보내기 is the day's next folder)
    assert studio_server.export_gif({"motion": "slide", "lottie": sliding_box([0, 1, 0, 1], frames=2)})[
        "folderName"] == day[:-2] + "02"


def test_the_gif_delays_add_up_to_the_lottie_time():
    for fr, frames in ((30, 60), (24, 48), (25, 50), (12, 5), (50, 100), (29.97, 120), (30, 1)):
        delays = studio_server.gif_delays(frames, fr)
        assert len(delays) == frames and all(d >= 20 and d % 10 == 0 for d in delays), (fr, delays)
        assert abs(sum(delays) - 1000 * frames / fr) <= 5, (fr, sum(delays))
    assert studio_server.gif_delays(6, 30) == [30, 40, 30, 30, 40, 30]


def test_a_gif_whose_frames_repeat_a_picture_keeps_the_time_pillow_joins_them_into(tmp_path, monkeypatch):
    """Pillow writes a frame that is the one before it again as that one, longer. The GIF then has fewer frames but plays
    as long as the Lottie (and `frames` of the answer is what was drawn)."""
    monkeypatch.setattr(studio_server, "OUTPUT_DIR", tmp_path / "output")
    held = studio_server.export_gif({"motion": "held", "lottie": sliding_box([1, 0, 0, 1], frames=12, hold=5)})
    gif = gif_of(tmp_path, held)
    assert held["frames"] == 12 and gif.n_frames == 7  # (frames 0..5 are one)
    durations = []
    for n in range(gif.n_frames):
        gif.seek(n)
        durations.append(gif.info["duration"])
    assert durations[0] == sum(studio_server.gif_delays(12, 30)[:6]) == 200 and sum(durations) == 400, durations
    # (a motion that never moves is one frame of the whole time)
    still = studio_server.export_gif({"motion": "still", "lottie": sliding_box([1, 0, 0, 1], frames=30, still=True)})
    gif = gif_of(tmp_path, still)
    assert still["frames"] == 30 and gif.n_frames == 1 and gif.info["duration"] == 1000 and gif.info["loop"] == 0


def test_a_gif_of_a_long_motion_and_of_a_single_frame(tmp_path, monkeypatch):
    monkeypatch.setattr(studio_server, "OUTPUT_DIR", tmp_path / "output")
    one = gif_of(tmp_path, studio_server.export_gif({"motion": "still", "lottie": sliding_box([1, 0, 0, 1], frames=1)}))
    assert one.n_frames == 1 and one.info["duration"] == 30
    # (a length of one and a half frames or so is the frame it rounds to; under one frame is none)
    rounded = studio_server.export_gif({"motion": "round", "lottie": {**sliding_box([1, 0, 0, 1], frames=1), "op": 1.4}})
    assert rounded["frames"] == 1 and gif_of(tmp_path, rounded).n_frames == 1
    for frames in (60, 120):  # (a motion of the maker: 120 frames at most)
        out = studio_server.export_gif({"motion": f"long{frames}", "lottie": sliding_box([1, 0, 0, 1], frames=frames)})
        assert out["frames"] == frames and gif_of(tmp_path, out).n_frames == frames


def test_an_export_is_shown_in_the_finder_and_nothing_else(server, tmp_path, monkeypatch):
    """내보내기's notice pressed: the file an export wrote shown selected in the Finder (open -R), the 모션 tab's folder
    opened; any other path, one gone and a computer that is no Mac refused in Korean, and nothing run for them."""
    out = tmp_path / "output"
    monkeypatch.setattr(studio_server, "OUTPUT_DIR", out)
    opened = []
    monkeypatch.setattr(studio_server, "open_in_finder", opened.append)
    monkeypatch.setattr(studio_server, "CAN_REVEAL", True)
    (out / "2026-11-17_01").mkdir(parents=True)
    for name in ("draft_v1.json", "draft_v1.gif", "notes.txt"):
        (out / "2026-11-17_01" / name).write_text("{}")
    (tmp_path / "secret.json").write_text("{}")
    for path in ("output/2026-11-17_01/draft_v1.json", "output/2026-11-17_01/draft_v1.gif", "output/2026-11-17_01"):
        assert server.post("/api/export/reveal", {"path": path}) == {"revealed": path}
    assert opened == [out / "2026-11-17_01" / "draft_v1.json", out / "2026-11-17_01" / "draft_v1.gif", out / "2026-11-17_01"]
    for path in ("output/2026-11-17_01/notes.txt", "output/2026-11-17_01/../../secret.json", "output/../secret.json",
                 "output/2026-11-17_01/a/draft_v1.json", "/etc/hosts", "other/2026-11-17_01", "output", "output/",
                 "output/2026-11-17", "output/2026-11-17_01/", 3, None, ""):
        refused = server.post("/api/export/reveal", {"path": path}, expect=400)
        assert refused["error"] == studio_server.REVEAL_REFUSED, (path, refused)
    assert server.post("/api/export/reveal", ["output/2026-11-17_01"], expect=400)["error"] == studio_server.REVEAL_REFUSED
    gone = server.post("/api/export/reveal", {"path": "output/2026-11-17_02/draft_v1.json"}, expect=400)
    assert gone["error"] == "output/2026-11-17_02/draft_v1.json이(가) 없습니다. 지워졌거나 옮겨졌습니다", gone
    # (a file where a folder is named, and a folder where a file is: not there as asked)
    (out / "2026-11-17_01" / "x.json").mkdir()
    assert "없습니다" in server.post("/api/export/reveal", {"path": "output/2026-11-17_01/x.json"}, expect=400)["error"]
    monkeypatch.setattr(studio_server, "CAN_REVEAL", False)
    elsewhere = server.post("/api/export/reveal", {"path": "output/2026-11-17_01"}, expect=400)
    assert elsewhere["error"] == "이 컴퓨터에서는 Finder를 열 수 없습니다", elsewhere
    assert len(opened) == 3


def test_the_finder_is_asked_with_open_and_a_test_only_writes_the_command(tmp_path, monkeypatch):
    """A file is shown selected (open -R), a folder opened, in an argument list (no shell); with AVATAR_REVEAL_LOG the
    command is written there and nothing runs."""
    folder = tmp_path / "2026-11-17_01"
    folder.mkdir()
    (folder / "a b.json").write_text("{}")
    assert studio_server.reveal_command(folder / "a b.json") == ["open", "-R", str(folder / "a b.json")]
    assert studio_server.reveal_command(folder) == ["open", str(folder)]
    log = tmp_path / "reveal.jsonl"
    monkeypatch.setenv("AVATAR_REVEAL_LOG", str(log))
    monkeypatch.setattr(studio_server.subprocess, "run", lambda *a, **k: pytest.fail("ran a command"))
    studio_server.open_in_finder(folder)
    studio_server.open_in_finder(folder / "a b.json")
    assert [json.loads(line) for line in log.read_text().splitlines()] == [["open", str(folder)],
                                                                          ["open", "-R", str(folder / "a b.json")]]


def test_a_lottie_that_cannot_be_a_gif_is_refused_in_korean_and_leaves_no_folder(server, tmp_path, monkeypatch):
    monkeypatch.setattr(studio_server, "OUTPUT_DIR", tmp_path / "output")
    good = sliding_box([1, 0, 0, 1], frames=2)
    bad = [({"motion": "../x", "lottie": good}, "motion"), ({"motion": "", "lottie": good}, "motion"),
           ({"motion": 3, "lottie": good}, "motion"), ({"lottie": good}, "motion"),
           ({"motion": "x", "lottie": {**good, "layers": []}}, "lottie"), ({"motion": "x", "lottie": [good]}, "lottie"),
           ({"motion": "x", "lottie": {**good, "w": "545"}}, "lottie"),
           ({"motion": "x", "lottie": {**good, "op": studio_server.GIF_MAX_FRAMES + 1}}, "프레임까지"),
           ({"motion": "x", "lottie": {**good, "op": studio_server.GIF_MAX_FRAMES + 0.5}}, "프레임까지"),
           ({"motion": "x", "lottie": {**good, "op": 0}}, "프레임까지"),
           ({"motion": "x", "lottie": {**good, "op": 0.5}}, "프레임까지"),  # (it would round to no frame)
           ({"motion": "x", "lottie": {**good, "op": 0.99}}, "프레임까지"),
           ({"motion": "x", "lottie": {**good, "ip": 5, "op": 5}}, "프레임까지"),
           ({"motion": "x", "lottie": {**good, "ip": 5.5, "op": 6}}, "프레임까지"),
           ({"motion": "x", "lottie": {**good, "fr": studio_server.GIF_MAX_FPS + 1}}, "만들 수 없는"),
           ({"motion": "x", "lottie": {**good, "fr": 0}}, "만들 수 없는"),
           ({"motion": "x", "lottie": {**good, "w": studio_server.GIF_MAX_SIDE + 1}}, "만들 수 없는"),
           ({"motion": "x", "lottie": {**good, "h": 0}}, "만들 수 없는")]
    for body, reason in bad:
        with pytest.raises(ValueError, match=reason):
            studio_server.export_gif(body)
        assert server.post("/api/motion-create/export-gif", body, expect=400)["error"]
    with pytest.raises(ValueError, match="JSON object"):
        studio_server.export_gif([good])
    # (a Lottie rlottie cannot read is said without a trace or a path, and drawn: no empty folder)
    broken = {**good, "layers": [{"ty": 4, "shapes": 5, "ks": []}]}
    out = server.post("/api/motion-create/export-gif", {"motion": "x", "lottie": broken}, expect=400)
    assert "Lottie를 그리지 못했습니다" in out["error"] and "Traceback" not in out["error"] \
        and str(tmp_path) not in out["error"] and "/Users/" not in out["error"], out
    assert not (tmp_path / "output").exists()


def test_a_gif_into_a_folder_that_is_none_is_refused_before_any_frame_is_drawn(tmp_path, monkeypatch):
    monkeypatch.setattr(studio_server, "OUTPUT_DIR", tmp_path / "output")

    def drawn(data):
        raise AssertionError("a frame was drawn")

    monkeypatch.setattr(studio_server, "gif_frames", drawn)
    good = sliding_box([1, 0, 0, 1], frames=2)
    for folder in ("../x", "x", "", 3, "2026-01-01_01"):  # (the last has the form, but is not there)
        with pytest.raises(ValueError, match="폴더"):
            studio_server.export_gif({"motion": "x", "lottie": good, "folder": folder})
    assert not (tmp_path / "output").exists()


def test_a_gif_that_fails_to_draw_says_so_in_korean_and_the_trace_goes_to_the_log(tmp_path, monkeypatch, capsys):
    from rlottie_python import LottieAnimation
    monkeypatch.setattr(studio_server, "OUTPUT_DIR", tmp_path / "output")

    def boom(self, **kwargs):
        raise RuntimeError("compositing broke")

    monkeypatch.setattr(LottieAnimation, "render_pillow_frame", boom)
    with pytest.raises(ValueError) as caught:
        studio_server.export_gif({"motion": "x", "lottie": sliding_box([1, 0, 0, 1], frames=2)})
    said = str(caught.value)
    assert said == "Lottie를 그리지 못했습니다" and "compositing broke" not in said and str(tmp_path) not in said
    err = capsys.readouterr().err
    assert "Traceback" in err and "RuntimeError: compositing broke" in err  # (for whoever looks at the server's log)
    assert not (tmp_path / "output").exists()


def test_a_gif_is_made_over_http_from_a_lottie_ios_would_not_play(server, tmp_path, monkeypatch):
    """The Lottie export refuses what iOS / Android would play otherwise (lottie_compat); a GIF is only drawn, so it
    does not ask."""
    monkeypatch.setattr(studio_server, "OUTPUT_DIR", tmp_path / "output")
    lottie = sliding_box([1, 0, 0, 1], frames=4)
    lottie["layers"][0]["ef"] = [{"ty": 29, "nm": "blur", "ef": []}]
    assert lottie_compat.problems(lottie)
    server.post("/api/export/lottie", {"motion": "x", "lottie": lottie}, expect=400)
    assert not (tmp_path / "output").exists()
    out = server.post("/api/motion-create/export-gif", {"motion": "x", "lottie": lottie})
    assert out["frames"] == 4 and gif_of(tmp_path, out).n_frames == 4 and out["path"].endswith("/x.gif")


def test_the_gif_endpoint_takes_json_from_this_server_only(server, tmp_path, monkeypatch):
    monkeypatch.setattr(studio_server, "OUTPUT_DIR", tmp_path / "output")
    path = "/api/motion-create/export-gif"
    assert path in studio_server.MOTION_POSTS
    data = json.dumps({"motion": "x", "lottie": sliding_box([1, 0, 0, 1], frames=2)}).encode()
    status, out = _raw(server, "POST", path, data, {"Content-Type": "application/json", "Origin": "http://evil.example"})
    assert status == 403 and "다른 사이트" in out["error"], (status, out)
    for kind in ("text/plain", "application/x-www-form-urlencoded", None):
        status, out = _raw(server, "POST", path, data, {"Content-Type": kind} if kind else {})
        assert status == 415, (kind, status, out)
    assert not (tmp_path / "output").exists()
    port = server.base.rsplit(":", 1)[1]
    status, out = _raw(server, "POST", path, data, {"Content-Type": "application/json",
                                                    "Origin": f"http://127.0.0.1:{port}"})
    assert status == 200 and out["frames"] == 2, (status, out)
    # (its body limit is the Lottie export's, not the 1 MB of the small ones: a Lottie is often over that)
    fat = {**sliding_box([1, 0, 0, 1], frames=2), "meta": {"pad": "x" * (2 << 20)}}
    out = server.post(path, {"motion": "fat", "lottie": fat})
    assert out["frames"] == 2 and out["folderName"] != ""
