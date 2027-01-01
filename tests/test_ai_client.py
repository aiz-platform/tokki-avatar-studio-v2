"""pipeline/ai_client.py: asking Claude, by the API (a client of the test's own) or `claude -p` (a claude of the test's own)."""
import base64
import io
import json
import os
import socket
import struct
import subprocess
import sys
import threading
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import anthropic
import pytest
from PIL import Image

try:
    import httpx2 as httpx  # (the HTTP library under the SDK: its errors come through as they are once the answer streams)
except ImportError:
    import httpx

import ai_client
import local_settings

ROOT = Path(__file__).resolve().parent.parent
SYSTEM, SCHEMA, ANSWER = "the system text", {"type": "object"}, {"frames": 60, "keys": []}


def ask(request, images=None):
    """What a feature does to ask (motion_v2.ask, ai_client.ask_item_plan), with this test's text and schema."""
    content, mode = [*(ai_client.image_block(i) for i in images or []), {"type": "text", "text": request}], local_settings.mode()
    how = ai_client._ask_api if mode == "api" else ai_client._ask_claude_code
    edit, usage = how(SYSTEM, content, local_settings.model(), local_settings.effort(), SCHEMA)
    return {"edit": edit, "usage": usage, "mode": mode}


def _png():
    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (220, 20, 20)).save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()



PNG_B64 = _png()



@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    """A usage record of the test's own and the settings' defaults, whatever this Mac's environment says."""
    monkeypatch.setenv("AVATAR_MOTION_AI_USAGE", str(tmp_path / "usage.jsonl"))
    for k in ("MOTION_AI", "MOTION_AI_MODEL", "MOTION_AI_EFFORT", "MOTION_AI_MAX_TOKENS"):
        monkeypatch.delenv(k, raising=False)



def _api_error(kind, status):
    """A real SDK error over a stand-in of the HTTP request and response (what its constructor reads of them)."""
    request = SimpleNamespace(method="POST", url="https://api.anthropic.com/v1/messages")
    if kind is anthropic.APIConnectionError:
        return kind(request=request)
    if kind is anthropic.APITimeoutError:
        return kind(request)
    response = SimpleNamespace(status_code=status, request=request, headers={})
    return kind("Error code: %d - invalid x-api-key" % status, response=response,
                body={"type": "error", "error": {"type": "some_error", "message": "invalid x-api-key"}})



class Calls(list):
    """What the fake client was asked: the keyword arguments of each stream() call."""

    @property
    def streamed(self):
        return len(self)

    @property
    def kwargs(self):
        return self[-1]



class FakeStream:
    """What beta.messages.stream() returns: the request is made on entering (as the SDK's does), so an error is raised
    there; get_final_message() reads the answer as it comes in, so an error of the connection breaking off is raised
    there (broke); else it is the whole message."""

    def __init__(self, entered, message, broke=None):
        self.entered, self.message, self.broke = entered, message, broke

    def __enter__(self):
        self.entered()
        return self

    def __exit__(self, *exc):
        return False

    def get_final_message(self):
        if self.broke is not None:
            raise self.broke
        return self.message



def fake_anthropic(monkeypatch, edit=None, raise_auth=False, error=None, stop_reason="end_turn",
                   tokens=(5200, 3100), broke=None):
    """The API mode with a client of the test's own (ai_client._client): it keeps what it was asked and answers the
    edit as the SDK's streamed message does (a text block of JSON, the stop reason, the usage), or raises: error on
    entering the stream, broke while the answer comes in. Only beta.messages.stream exists on it: a call to create
    would fail."""
    monkeypatch.setenv("MOTION_AI", "api")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-0000")
    calls = Calls()
    if raise_auth:
        error = _api_error(anthropic.AuthenticationError, 401)

    def entered():
        if error is not None:
            raise error

    def stream(**kw):
        calls.append(kw)
        message = SimpleNamespace(
            content=[SimpleNamespace(type="thinking", thinking="..."), SimpleNamespace(type="text", text=json.dumps(edit))],
            stop_reason=stop_reason, usage=SimpleNamespace(input_tokens=tokens[0], output_tokens=tokens[1]))
        return FakeStream(entered, message, broke)
    client = SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(stream=stream)))
    monkeypatch.setattr(ai_client, "_client", lambda: client)
    return calls



@pytest.fixture
def fake_client(monkeypatch):
    return fake_anthropic(monkeypatch, edit=ANSWER)



def fake_claude(monkeypatch, edit=None, result=None, returncode=0, stderr=""):
    """The Claude Code mode with a claude of the test's own (subprocess.run): it keeps each argv (and the call's
    options in .runs) and prints what claude -p prints, a single result or, with --input-format stream-json, events
    a line each."""
    monkeypatch.setenv("MOTION_AI", "claude-code")
    monkeypatch.setattr(local_settings, "claude_path", lambda: "/opt/fake/claude")
    argv = []
    fake_claude.runs = []

    def run(args, **kw):
        argv.append(list(args))
        fake_claude.runs.append(kw)
        out = result if result is not None else {
            "type": "result", "subtype": "success", "is_error": False, "result": json.dumps(edit),
            "structured_output": edit, "stop_reason": "tool_use", "total_cost_usd": 0.0789,
            "usage": {"input_tokens": 2, "output_tokens": 900},
            "modelUsage": {"claude-opus-5-5": {"inputTokens": 2, "outputTokens": 900, "cacheReadInputTokens": 0,
                                               "cacheCreationInputTokens": 7000, "costUSD": 0.0789}}}
        if "--input-format" in args:
            text = "\n".join(json.dumps(x) for x in ({"type": "system", "subtype": "init"},
                                                     {"type": "assistant", "message": {}}, out))
        else:
            text = json.dumps(out)
        return subprocess.CompletedProcess(args, returncode, stdout=text if returncode == 0 else "", stderr=stderr)
    monkeypatch.setattr(ai_client.subprocess, "run", run)
    return argv



def usage_log(tmp_path, today_usd, monkeypatch):
    """A usage record that has spent today_usd today through the API (and more yesterday and through Claude Code)."""
    path = tmp_path / "usage.jsonl"
    rows = [{"date": (date.today() - timedelta(days=1)).isoformat(), "mode": "api", "costUsd": 50.0},
            {"date": date.today().isoformat(), "mode": "api", "costUsd": today_usd},
            {"date": date.today().isoformat(), "mode": "claude-code", "costUsd": 9.0}]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows) + "not json\n")
    monkeypatch.setenv("AVATAR_MOTION_AI_USAGE", str(path))
    return path



def test_the_api_request_in_full(monkeypatch):
    calls = fake_anthropic(monkeypatch, edit=ANSWER)
    monkeypatch.setenv("MOTION_AI_EFFORT", "medium")
    out = ask("배고파하는 모션", [{"mediaType": "image/png", "data": PNG_B64}])
    kw = calls[0]
    assert kw["output_config"] == {"format": {"type": "json_schema", "schema": SCHEMA},
                                   "effort": "medium"}
    assert kw["betas"] == ["server-side-fallback-2026-07-01"] and kw["max_tokens"] == 32000
    assert "thinking" not in kw and "tool_choice" not in kw and "temperature" not in kw
    blocks = kw["messages"][0]["content"]
    assert [m["role"] for m in kw["messages"]] == ["user"]  # (no prefill)
    assert blocks[0] == {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": PNG_B64}}
    assert blocks[-1] == {"type": "text", "text": "배고파하는 모션"}
    assert kw["system"] == SYSTEM
    assert out == {"edit": ANSWER, "mode": "api",
                   "usage": {"inputTokens": 5200, "outputTokens": 3100, "costUsd": pytest.approx(0.0828)}}
    assert ai_client.spent_today() == pytest.approx(0.0828)
    row = json.loads(Path(ai_client.usage_path()).read_text().splitlines()[-1])
    assert row["mode"] == "api" and row["model"] == "claude-opus-5-5" and row["inputTokens"] == 5200
    assert row["date"] == date.today().isoformat() and "배고파" not in json.dumps(row, ensure_ascii=False)



def test_the_api_asks_for_the_most_tokens_set(monkeypatch):
    calls = fake_anthropic(monkeypatch, edit=ANSWER)
    monkeypatch.setenv("MOTION_AI_MAX_TOKENS", "20000")
    ask("배고파하는 모션")
    assert calls[0]["max_tokens"] == 20000



def test_an_auth_error_never_carries_the_key(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-secret-abcd")
    fake_anthropic(monkeypatch, raise_auth=True)
    with pytest.raises(ai_client.MotionAIError) as e:
        ask("x")
    assert "sk-ant" not in str(e.value) and "abcd" not in str(e.value)



@pytest.mark.parametrize("kind, status, said", [
    (anthropic.AuthenticationError, 401, "API 키가 맞지 않습니다"),
    (anthropic.PermissionDeniedError, 403, "403"),
    (anthropic.NotFoundError, 404, "claude-opus-5-5"),
    (anthropic.RateLimitError, 429, "요청이 많아 잠시 뒤에 다시"),
    (anthropic.BadRequestError, 400, "400"),
    (anthropic.InternalServerError, 500, "500"),
    (anthropic.APITimeoutError, None, "늦어"),
    (anthropic.APIConnectionError, None, "연결"),
])
def test_the_api_errors_are_said_in_korean_with_their_status_only(monkeypatch, kind, status, said):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-secret-abcd")
    fake_anthropic(monkeypatch, error=_api_error(kind, status))
    with pytest.raises(ai_client.MotionAIError) as e:
        ask("x")
    text = str(e.value)
    assert said in text and "abcd" not in text and "invalid x-api-key" not in text
    assert e.value.__cause__ is None and e.value.__suppress_context__  # (the SDK's error is not carried along)



@pytest.mark.parametrize("broke, said", [
    (httpx.ReadError("Connection reset by peer, key sk-ant-secret-abcd"), "연결이 끊겼습니다"),
    (httpx.RemoteProtocolError("peer closed connection without sending complete message body"), "연결이 끊겼습니다"),
    (httpx.ReadTimeout("timed out"), "늦어"),
    (RuntimeError('Unexpected event order, got content_block_delta before "message_start" sk-ant-secret-abcd'),
     "(RuntimeError)"),
    (AssertionError(), "(AssertionError)"),
])
def test_an_answer_that_breaks_off_while_it_streams_is_said_in_korean(monkeypatch, broke, said):
    """The SDK lets the HTTP library's errors (and a malformed event's) through as they are once the answer has
    begun to come in: the page shows only a MotionAIError's message, so each is said here, with no word of the
    error itself."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-secret-abcd")
    fake_anthropic(monkeypatch, edit=ANSWER, broke=broke)
    with pytest.raises(ai_client.MotionAIError) as e:
        ask("x")
    text = str(e.value)
    assert said in text and "abcd" not in text and "sk-ant" not in text and "Connection reset" not in text
    assert e.value.__cause__ is None and e.value.__suppress_context__



@pytest.mark.parametrize("how", ["reset", "closed"])
def test_a_real_connection_lost_mid_stream_is_said_in_korean(monkeypatch, how):
    """The real SDK against a local server that starts the answer (message_start) and then drops the connection: a
    reset, or a close before the chunked body is complete. No network, no key."""
    start = {"type": "message_start", "message": {
        "id": "msg_1", "type": "message", "role": "assistant", "content": [], "model": "claude-opus-5-5",
        "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 10, "output_tokens": 1}}}
    event = f"event: message_start\ndata: {json.dumps(start)}\n\n".encode()
    server = socket.create_server(("127.0.0.1", 0))

    def serve():
        conn, _ = server.accept()
        with conn:
            conn.settimeout(5)
            got = b""
            while b"\r\n\r\n" not in got:  # (the request's head; its body is left unread)
                got += conn.recv(65536)
            conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: text/event-stream\r\nTransfer-Encoding: chunked\r\n\r\n"
                         + b"%x\r\n" % len(event) + event + b"\r\n")
            if how == "reset":
                conn.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))  # (close sends RST)
    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    monkeypatch.setenv("MOTION_AI", "api")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-secret-abcd")
    monkeypatch.setattr(ai_client, "_client", lambda: anthropic.Anthropic(
        base_url=f"http://127.0.0.1:{server.getsockname()[1]}", max_retries=0, timeout=5))
    try:
        with pytest.raises(ai_client.MotionAIError) as e:
            ask("x")
    finally:
        thread.join(10)
        server.close()
    assert "연결이 끊겼습니다" in str(e.value) and "abcd" not in str(e.value) and e.value.__cause__ is None



def test_no_key_stops_before_calling(monkeypatch):
    calls = fake_anthropic(monkeypatch, edit=ANSWER)
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    with pytest.raises(ai_client.MotionAIError, match="API 키"):
        ask("x")
    assert calls == []



@pytest.mark.parametrize("stop, said", [("refusal", "거절"), ("max_tokens", "잘렸")])
def test_a_refused_or_cut_answer_is_an_error_and_its_usage_is_kept(monkeypatch, stop, said):
    fake_anthropic(monkeypatch, edit=ANSWER, stop_reason=stop)
    with pytest.raises(ai_client.MotionAIError, match=said):
        ask("x")
    assert ai_client.spent_today() > 0



def test_an_answer_that_is_not_json_is_an_error(monkeypatch):
    fake_anthropic(monkeypatch, edit=None)
    with pytest.raises(ai_client.MotionAIError, match="읽지 못했습니다"):
        ask("x")



def test_the_api_is_asked_whatever_was_spent_today(fake_client, tmp_path, monkeypatch):
    usage_log(tmp_path, today_usd=1e6, monkeypatch=monkeypatch)
    assert ai_client.spent_today() >= 1e6
    got = ask("웃기")
    assert fake_client.streamed == 1 and got["mode"] == "api"



def test_spent_today_counts_the_api_only(monkeypatch, tmp_path):
    usage_log(tmp_path, today_usd=1.2, monkeypatch=monkeypatch)
    assert ai_client.spent_today() == pytest.approx(1.2)
    assert local_settings.ai_settings()["spentTodayUsd"] == pytest.approx(1.2)



def test_the_claude_code_call_in_full(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-secret-abcd")
    argv = fake_claude(monkeypatch, edit=ANSWER)
    out = ask("하품하는 모션")
    a, kw = argv[0], fake_claude.runs[0]
    assert a[a.index("--output-format") + 1] == "json" and json.loads(a[a.index("--json-schema") + 1]) == \
        SCHEMA
    assert a[a.index("--model") + 1] == "claude-opus-5-5" and a[a.index("--effort") + 1] == "high"
    assert a[a.index("--system-prompt") + 1] == SYSTEM and "--no-session-persistence" in a
    assert not any("하품" in x for x in a)  # (the request goes in on stdin, not as an argument)
    assert "하품하는 모션" in kw["input"] and kw["executable"] == "/opt/fake/claude" and not kw.get("shell")
    assert "ANTHROPIC_API_KEY" not in kw["env"]  # (the user's own login, not the team's key)
    assert kw["cwd"] != str(ROOT) and kw["timeout"]
    assert out["edit"] == ANSWER and out["mode"] == "claude-code"
    assert out["usage"] == {"inputTokens": 7002, "outputTokens": 900, "costUsd": pytest.approx(0.0789)}



def _node_claude(folder, with_node=True):
    """A claude as npm installs it: a script run by `#!/usr/bin/env fakenode`, with a fakenode (a shell script that
    records the PATH and the key it was given in $FAKE_CLAUDE_ENV and prints a claude -p result) in the folder beside
    it. It runs only when that folder is on the PATH of the child: `env` looks fakenode up there, as it does node."""
    folder.mkdir(parents=True, exist_ok=True)
    claude = folder / "claude"
    claude.write_text("#!/usr/bin/env fakenode\n")
    claude.chmod(0o755)
    if with_node:
        node = folder / "fakenode"
        node.write_text(
            "#!/bin/sh\n"
            'printf "%s\\n%s\\n" "$PATH" "${ANTHROPIC_API_KEY-unset}" > "$FAKE_CLAUDE_ENV"\n'
            "cat > /dev/null\n"
            """echo '{"type":"result","subtype":"success","is_error":false,"result":"{}","""
            """"structured_output":{"ok":true},"total_cost_usd":0.01,"usage":{"input_tokens":1,"output_tokens":2}}"""
            "'\n")
        node.chmod(0o755)
    return claude



def _run_node_claude(tmp_path, monkeypatch, exe, path):
    """_ask_claude_code with the real subprocess.run on `exe` and a PATH of `path` (an app opened from Finder has
    /usr/bin:/bin:/usr/sbin:/sbin). Returns (the edit, the child's PATH entries, its API key or "unset")."""
    record = tmp_path / "child_env.txt"
    monkeypatch.setenv("FAKE_CLAUDE_ENV", str(record))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-secret-abcd")
    monkeypatch.setenv("PATH", path)
    monkeypatch.setattr(local_settings, "claude_path", lambda: str(exe))
    edit, _ = ai_client._ask_claude_code("system", [{"type": "text", "text": "hi"}], "claude-opus-5-5", "high", SCHEMA)
    child_path, key = record.read_text().splitlines()
    return edit, child_path.split(":"), key



def test_a_claude_that_needs_node_runs_from_an_app_with_no_terminal_path(tmp_path, monkeypatch):
    """npm / nvm install claude as a `#!/usr/bin/env node` script, and node is in the folder beside it: not on the PATH
    an app opened from Finder gets. The child gets claude's own folder in front of its PATH (exit 127 otherwise)."""
    claude = _node_claude(tmp_path / "nvm" / "bin")
    edit, child_path, key = _run_node_claude(tmp_path, monkeypatch, claude, "/usr/bin:/bin")
    assert edit == {"ok": True}
    assert child_path == [str(claude.parent), "/usr/bin", "/bin"]  # (everything else of the PATH kept)
    assert key == "unset"  # (the team's key stays out of it, as before)



def test_the_folder_of_a_linked_claude_and_of_what_it_links_to_are_both_on_the_path_once(tmp_path, monkeypatch):
    """/opt/homebrew/bin/claude is a link into a folder of its own, where node may be: that folder goes on the PATH too,
    after the link's, and a folder the PATH already had is moved to the front, not listed twice."""
    real = _node_claude(tmp_path / "cellar" / "bin")
    link = tmp_path / "links" / "claude"
    link.parent.mkdir()
    link.symlink_to(real)
    edit, child_path, _ = _run_node_claude(tmp_path, monkeypatch, link, f"/usr/bin:{real.parent}:/bin")
    assert edit == {"ok": True}
    assert child_path == [str(link.parent), str(real.parent.resolve()), "/usr/bin", "/bin"]



def test_a_claude_with_no_node_beside_it_still_fails_the_way_it_did(tmp_path, monkeypatch):
    """(The folder on the PATH is no promise that node is there: the error is the one `claude` gave.)"""
    claude = _node_claude(tmp_path / "bin", with_node=False)
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    monkeypatch.setattr(local_settings, "claude_path", lambda: str(claude))
    with pytest.raises(ai_client.MotionAIError):
        ai_client._ask_claude_code("system", [{"type": "text", "text": "hi"}], "claude-opus-5-5", "high", SCHEMA)



def test_claude_code_loads_nothing_of_the_users_own(monkeypatch):
    """--tools "" turns off the built-in tools only: the user's MCP servers (their tools), hooks, CLAUDE.md, skills
    and settings files are kept out too, so the model can read and run nothing and gets the same instructions as
    the API (the flags as `claude --help` of Claude Code 2.1 names them)."""
    for images in (None, [{"mediaType": "image/png", "data": PNG_B64}]):
        argv = fake_claude(monkeypatch, edit=ANSWER)
        ask("배고파하는 모션", images)
        a = argv[0]
        assert "--strict-mcp-config" in a and "--mcp-config" not in a  # (no MCP server at all)
        assert "--safe-mode" in a and "--disable-slash-commands" in a
        assert a[a.index("--setting-sources") + 1] == "" and a[a.index("--tools") + 1] == ""
        assert "--bare" not in a  # (it reads an API key only: the user's own login would not be used)



def test_claude_code_takes_the_images_through_stream_json(monkeypatch):
    argv = fake_claude(monkeypatch, edit=ANSWER)
    out = ask("배고파하는 모션", [{"mediaType": "image/png", "data": PNG_B64}] * 3)
    a = argv[0]
    assert a[a.index("--input-format") + 1] == "stream-json" and a[a.index("--output-format") + 1] == "stream-json"
    assert a[a.index("--tools") + 1] == "" and "--json-schema" in a
    sent = json.loads(fake_claude.runs[0]["input"])
    assert sent["type"] == "user" and sent["message"]["role"] == "user"
    content = sent["message"]["content"]
    assert [b["type"] for b in content] == ["image", "image", "image", "text"] and "배고파하는 모션" in content[-1]["text"]
    assert out["edit"] == ANSWER



@pytest.mark.parametrize("result, returncode, stderr, said", [
    ({"type": "result", "subtype": "success", "is_error": True, "result": "Not logged in · Please run /login"}, 0, "",
     "로그인"),
    (None, 1, "Invalid API key · Please run /login", "로그인"),
    (None, 1, "something broke", "종료 코드 1"),
    ({"type": "result", "subtype": "error_max_structured_output_retries", "is_error": True, "result": ""}, 0, "",
     "error_max_structured_output_retries"),
])
def test_claude_code_failures(monkeypatch, result, returncode, stderr, said):
    fake_claude(monkeypatch, result=result, returncode=returncode, stderr=stderr)
    with pytest.raises(ai_client.MotionAIError, match=said):
        ask("x")



def test_claude_code_not_on_this_mac(monkeypatch):
    fake_claude(monkeypatch, edit=ANSWER)
    monkeypatch.setattr(local_settings, "claude_path", lambda: None)
    with pytest.raises(ai_client.MotionAIError, match="claude"):
        ask("x")



GOOD_IMAGE = {"mediaType": "image/png", "data": PNG_B64}



@pytest.mark.parametrize("images, said", [
    ([{"mediaType": "image/tiff", "data": PNG_B64}], "형식"),
    ([{"mediaType": "image/png", "data": "!!not base64!!"}], "이미지"),
    ([{"mediaType": "image/png", "data": base64.b64encode(b"\0" * (5 * 1024 * 1024 + 1)).decode()}], "5 MB"),
    (["not a dict"], "이미지"),
    ([GOOD_IMAGE, {"mediaType": "image/tiff", "data": PNG_B64}], "형식"),  # (a bad one after a good one)
])
def test_bad_images_are_refused_before_calling(monkeypatch, images, said):
    calls = fake_anthropic(monkeypatch, edit=ANSWER)
    with pytest.raises(ai_client.MotionAIError, match=said):
        ask("x", images)
    assert calls == []



def test_the_studio_starts_without_the_anthropic_package():
    """A .venv made before the AI features has no anthropic: ./studio.sh has ./run.sh install it (its import check has it),
    and till then the server still starts; only the API way of asking says the package is missing (Korean)."""
    assert any(line.startswith("./run.sh") for line in (ROOT / "studio.sh").read_text().splitlines())
    assert "anthropic" in next(line for line in (ROOT / "run.sh").read_text().splitlines() if '-c "import numpy' in line)
    code = (
        "import sys; sys.modules['anthropic'] = None\n"  # (import anthropic raises ImportError)
        f"sys.path[:0] = [{str(ROOT / 'pipeline')!r}, {str(ROOT / 'tools')!r}]\n"
        "import os; os.environ.update(MOTION_AI='api', ANTHROPIC_API_KEY='sk-ant-test-0000')\n"
        "import studio_server, ai_client\n"
        "try:\n"
        "    ai_client._ask_api('s', [{'type': 'text', 'text': 'x'}], 'claude-opus-5-5', 'high', {'type': 'object'})\n"
        "except ai_client.MotionAIError as e:\n"
        "    print('SAID', e)\n")
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT, timeout=300)
    assert done.returncode == 0, done.stderr[-2000:]
    assert "SAID anthropic 패키지가 없습니다" in done.stdout



def test_claude_code_is_killed_when_stopped(monkeypatch):
    """A stop asked while claude -p answers (ai_client.stopper): the process ended, Stopped raised."""
    import time
    killed = []

    class Slow:
        returncode = None

        def __init__(self, *a, **k):
            pass

        def communicate(self, input=None, timeout=None):
            if killed:
                return "", ""
            time.sleep(timeout or 0)
            raise subprocess.TimeoutExpired("claude", timeout)

        def kill(self):
            killed.append(True)
            self.returncode = -9
    monkeypatch.setattr(local_settings, "claude_path", lambda: "/bin/echo")
    monkeypatch.setattr(ai_client.subprocess, "Popen", Slow)
    stop = threading.Event()
    threading.Timer(0.5, stop.set).start()
    with ai_client.stopper(stop), pytest.raises(ai_client.Stopped):
        ai_client._ask_claude_code("system", [{"type": "text", "text": "hi"}], "claude-opus-5-5", "high", SCHEMA)
    assert killed

