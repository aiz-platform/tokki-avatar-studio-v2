"""Asking Claude: what every feature of the studio that asks it shares (the motions made by words, an item's and a hair's
plan, the check of an outfit's pieces). It knows no feature's text or answer: the caller gives both, the system text and
the answer's JSON schema.

Three ways to ask, set by MOTION_AI (local_settings): the Claude API with the team's key (api), `claude -p` on this
Mac with the user's own Claude Code login (claude-code: no tools, the answer's shape forced by --json-schema), or the
caller's examples with no network (fake: the tests). The key is read from the environment by the SDK and never put in an
error, a log or an answer.

Each call's tokens and cost go to the usage record (build/motion_ai_usage.jsonl, AVATAR_MOTION_AI_USAGE): no request
text, no key. The API has no daily limit: it is asked whatever was spent today (the settings show the spending), its
answer streams (so a long one is not refused for the time it may take) and is asked for at most MOTION_AI_MAX_TOKENS or
the caller's own limit; Claude Code runs on the user's own plan, so its cost is shown for reference only (nor is it
asked within that many tokens: claude -p takes no such option).
"""
import base64
import binascii
import contextlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from datetime import date, datetime
from pathlib import Path

import app_paths
import local_settings

USAGE_LOG = app_paths.data_path("build", "motion_ai_usage.jsonl")
FALLBACK_BETA = "server-side-fallback-2026-07-01"  # a refused request goes on with another model on the server
IMAGE_TYPES = ("image/png", "image/jpeg", "image/webp", "image/gif")
IMAGE_MAX = 5 * 1024 * 1024  # a reference image's bytes
IMAGES_MAX = 3               # the reference images of one request
REQUEST_MAX = 4000           # a request's characters
CLAUDE_TIMEOUT = 900         # seconds claude -p may take
ITEM_PLAN_EFFORT = "low"    # an item's plan (the 악세사리 · 바디템 tabs) is short: the model need not think long over it
ITEM_PLAN_MAX_TOKENS = 16000  # the most an item's plan is asked for (only what is used is paid for)
ABOUT_MAX = 200              # a code motion's line in the plan's system text, characters


class MotionAIError(Exception):
    """Asking failed; the message is for the designer (Korean) and never carries the key."""


class Stopped(MotionAIError):
    """The designer stopped the ask (중지) while it ran: no answer, nothing more to say."""


# ---- stopping an ask: the job's thread holds an event (stopper); the call ends when it is set (claude -p killed, the
# API's stream closed). An ask with no stopper is the same as before (subprocess.run, the stream read to its end)
_stop = threading.local()


@contextlib.contextmanager
def stopper(event):
    """The asks on this thread stop (Stopped) once `event` is set."""
    _stop.event = event
    try:
        yield
    finally:
        _stop.event = None


def stopping():
    """A stop asked of the ask running on this thread."""
    event = getattr(_stop, "event", None)
    return bool(event and event.is_set())


def _run_claude(argv, exe, stdin, env):
    """claude -p run to its end -> CompletedProcess; with a stopper (an ask that may be stopped) it is waited for a
    little at a time, killed and Stopped once a stop is asked. MotionAIError when it takes over CLAUDE_TIMEOUT."""
    kw = {"executable": exe, "text": True, "env": env, "cwd": tempfile.gettempdir(), "shell": False}
    if getattr(_stop, "event", None) is None:
        try:
            return subprocess.run(argv, input=stdin, capture_output=True, timeout=CLAUDE_TIMEOUT, **kw)
        except subprocess.TimeoutExpired:
            raise MotionAIError("Claude Code의 답이 너무 늦어 멈췄습니다. 다시 해 주세요") from None
    proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **kw)
    deadline, given = time.monotonic() + CLAUDE_TIMEOUT, stdin
    while True:
        try:
            out, err = proc.communicate(given, timeout=0.25)
            return subprocess.CompletedProcess(argv, proc.returncode, out, err)
        except subprocess.TimeoutExpired:
            given = None  # (written already: the retry only reads)
            late = time.monotonic() > deadline
            if stopping() or late:
                proc.kill()
                proc.communicate()
                if late:
                    raise MotionAIError("Claude Code의 답이 너무 늦어 멈췄습니다. 다시 해 주세요") from None
                raise Stopped("멈췄습니다") from None


# ---- the usage record

def usage_path():
    return Path(os.environ.get("AVATAR_MOTION_AI_USAGE") or USAGE_LOG)


def _rows():
    try:
        lines = usage_path().read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []
    rows = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _spent(day=None):
    total = 0.0
    for row in _rows():
        if (day is None or row.get("date") == day) and row.get("mode") == "api":
            try:
                total += float(row.get("costUsd") or 0)
            except (TypeError, ValueError):
                continue
    return total


def spent_today():
    """Dollars spent through the API today (this Mac's date). Claude Code's runs are on the user's own plan: not
    counted."""
    return _spent(date.today().isoformat())


def spent_total():
    """Dollars spent through the API on every day of the usage record (this studio's, on this Mac)."""
    return _spent()


def _log_usage(mode, model, usage):
    now = datetime.now()
    row = {"time": now.isoformat(timespec="seconds"), "date": now.date().isoformat(), "mode": mode, "model": model,
           **usage}
    path = usage_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
    except OSError as e:  # (the answer is kept: it has been paid for)
        print(f"[motion_ai] the usage record could not be written: {path} ({e.__class__.__name__})", file=sys.stderr)


def _usage(input_tokens, output_tokens, cost=None, model=None):
    cost_in, cost_out = local_settings.price(model or local_settings.model())
    cost = input_tokens * cost_in + output_tokens * cost_out if cost is None else cost
    return {"inputTokens": int(input_tokens), "outputTokens": int(output_tokens), "costUsd": round(float(cost), 6)}


# ---- what is sent

def _about(text, limit=ABOUT_MAX):
    """A code motion's line of the guide's table (catalog/motion_layers.json) within `limit` characters: cut after
    the last sentence end that fits (a ". " or the like; not one in its first quarter, as the emoji a row starts
    with), else at the last space with "…". The guide's bold marks are left out."""
    text = " ".join(text.replace("**", "").split())
    if len(text) <= limit:
        return text
    ends = [m.end() for m in re.finditer(r"[.!?](?=\s)", text[:limit + 1]) if m.end() <= limit]
    ends = [e for e in ends if e > limit // 4]
    if ends:
        return text[:ends[-1]]
    cut = text[:limit - 1]
    return (cut[:cut.rfind(" ")] if " " in cut else cut) + "…"


def image_block(image):
    """The reference image as a content block; MotionAIError (Korean) for one it cannot send (not PNG, JPEG, WebP or
    GIF, not base64, empty or over IMAGE_MAX). The studio server checks a request's image with it before queuing."""
    if not isinstance(image, dict):
        raise MotionAIError("레퍼런스 이미지를 읽지 못했습니다")
    media = image.get("mediaType")
    if media not in IMAGE_TYPES:
        raise MotionAIError("레퍼런스 이미지 형식은 PNG, JPEG, WebP, GIF만 쓸 수 있습니다")
    data = image.get("data")
    try:
        raw = base64.b64decode(data, validate=True) if isinstance(data, str) else None
    except (binascii.Error, ValueError):
        raw = None
    if not raw:
        raise MotionAIError("레퍼런스 이미지를 읽지 못했습니다")
    if len(raw) > IMAGE_MAX:
        raise MotionAIError("레퍼런스 이미지는 5 MB까지 쓸 수 있습니다")
    return {"type": "image", "source": {"type": "base64", "media_type": media, "data": data}}


def image_blocks(images):
    """The reference images (a list of {"mediaType", "data"}; None or [] for none) as content blocks, in order;
    MotionAIError (Korean) for no list, more than IMAGES_MAX or one image_block cannot send. The studio server checks
    a request's images with it before queuing."""
    if images is None:
        return []
    if not isinstance(images, list):
        raise MotionAIError("레퍼런스 이미지를 읽지 못했습니다")
    if len(images) > IMAGES_MAX:
        raise MotionAIError(f"레퍼런스 이미지는 {IMAGES_MAX}장까지 쓸 수 있습니다")
    return [image_block(image) for image in images]


# ---- asking

def _sdk():
    """The anthropic package, imported only when the API is asked: a .venv made before 모션 만들기 has none until
    ./studio.sh installs it, and the studio must start without it (the other ways of asking need none)."""
    try:
        import anthropic
    except ImportError:
        raise MotionAIError("anthropic 패키지가 없습니다. 스튜디오를 끄고 ./studio.sh로 다시 켜면 설치됩니다 "
                            "(또는 .venv/bin/pip install -r requirements.txt)") from None
    return anthropic


def _client():
    """The API client; the SDK reads ANTHROPIC_API_KEY from the environment (the tests put a client of their own)."""
    return _sdk().Anthropic()


def _http_errors(e):
    """The names of the HTTP library's error classes e is one of (httpx, or httpx2 as the SDK now uses: by name, so
    this does not import the one the SDK may leave)."""
    return {c.__name__ for c in type(e).__mro__ if c.__module__.split(".")[0] in ("httpx", "httpx2")}


def _api_error(e, model):
    """A Korean message of an error of asking the API, with its status only (most specific first). Not only the SDK's
    own errors: once the answer streams, the SDK lets the HTTP library's through as they are (a connection reset, a
    body cut short) and a malformed event raises as a plain RuntimeError or the like."""
    anthropic = _sdk()
    status = getattr(e, "status_code", None)
    if isinstance(e, anthropic.AuthenticationError):
        return "API 키가 맞지 않습니다 (401). 설정에서 키를 확인해 주세요"
    if isinstance(e, anthropic.PermissionDeniedError):
        return "이 API 키로는 이 요청을 할 수 없습니다 (403). 키의 권한을 확인해 주세요"
    if isinstance(e, anthropic.NotFoundError):
        return f"모델 {model}을(를) 찾지 못했습니다 (404). 설정의 모델 이름을 확인해 주세요"
    if isinstance(e, anthropic.RateLimitError):
        return "요청이 많아 잠시 뒤에 다시 해 주세요 (429)"
    if isinstance(e, anthropic.BadRequestError):
        kind = e.body.get("error", {}).get("type") if isinstance(e.body, dict) and \
            isinstance(e.body.get("error"), dict) else None
        return f"Claude API가 요청을 받지 않았습니다 (400{', ' + kind if isinstance(kind, str) else ''})"
    if isinstance(e, anthropic.APIStatusError):
        return f"Claude API 오류입니다 ({status}). 잠시 뒤에 다시 해 주세요"
    if isinstance(e, anthropic.APITimeoutError):
        return "Claude API의 답이 너무 늦어 멈췄습니다. 잠시 뒤에 다시 해 주세요"
    if isinstance(e, anthropic.APIConnectionError):
        return "Claude API에 연결하지 못했습니다. 인터넷 연결을 확인해 주세요"
    http = _http_errors(e)
    if "TimeoutException" in http:
        return "Claude API의 답이 너무 늦어 멈췄습니다. 잠시 뒤에 다시 해 주세요"
    if "TransportError" in http:
        return "답을 받는 중 연결이 끊겼습니다. 다시 만들어 주세요"
    return f"Claude API를 부르지 못했습니다 ({e.__class__.__name__})"


def _edit_of(text):
    try:
        edit = json.loads(text)
    except (TypeError, ValueError):
        edit = None
    if not isinstance(edit, dict):
        raise MotionAIError("Claude의 답을 읽지 못했습니다. 다시 만들어 주세요")
    return edit


def _ask_api(system, content, model, effort, schema, max_tokens=None):
    """The API asked (streamed) for an answer of `schema` within `max_tokens` (None: the setting) -> (the answer as a dict, its usage); the usage is on the record all the same when the
    answer is refused or cut. MotionAIError (Korean) otherwise."""
    if not os.environ.get("ANTHROPIC_API_KEY", "").strip():
        raise MotionAIError("API 키가 없습니다. 설정에서 키를 넣어 주세요")
    _sdk()  # (a missing package is said first, as it is: not as one more failure of the call)
    try:
        # (streamed: the request is made on entering, and the answer may break off while it comes in; both raise here)
        with _client().beta.messages.stream(
                model=model, max_tokens=local_settings.max_tokens() if max_tokens is None else max_tokens,
                system=system, messages=[{"role": "user", "content": content}],
                output_config={"format": {"type": "json_schema", "schema": schema},
                               "effort": effort},
                betas=[FALLBACK_BETA], fallbacks="default") as stream:
            if getattr(_stop, "event", None) is not None:  # (read as it comes, so a stop closes it: _run_claude)
                for _ in stream:
                    if stopping():
                        raise Stopped("멈췄습니다")
            r = stream.get_final_message()
    except Stopped:
        raise
    except Exception as e:  # (the SDK's own errors, and what it lets through once the answer streams: _api_error)
        raise MotionAIError(_api_error(e, model)) from None
    u = r.usage
    tokens_in = (u.input_tokens or 0) + (getattr(u, "cache_creation_input_tokens", 0) or 0) + \
        (getattr(u, "cache_read_input_tokens", 0) or 0)
    usage = _usage(tokens_in, u.output_tokens or 0, model=model)
    _log_usage("api", model, usage)
    if r.stop_reason == "refusal":
        raise MotionAIError("Claude가 이 요청을 거절했습니다. 요청을 바꿔 다시 해 주세요")
    if r.stop_reason == "max_tokens":
        if max_tokens is not None:  # (a fixed limit, not the setting's)
            raise MotionAIError("답이 너무 길어 중간에 잘렸습니다. 요청을 짧게 하거나 다시 해 주세요")
        raise MotionAIError("답이 너무 길어 중간에 잘렸습니다. 설정에서 「최대 토큰」을 올리거나, 요청을 짧게 하거나, "
                            "다시 만들어 주세요")
    text = next((b.text for b in r.content if getattr(b, "type", None) == "text"), None)
    return _edit_of(text), usage


def _claude_failure(result, stderr, returncode):
    said = f"{(result or {}).get('result') or ''} {stderr or ''}".lower()
    if "login" in said or "logged in" in said or "/login" in said:
        return "이 맥의 Claude Code에 로그인되어 있지 않습니다. 터미널에서 claude를 실행해 로그인해 주세요"
    if result and result.get("subtype") not in (None, "success"):
        return f"Claude Code가 답하지 못했습니다 ({result['subtype']})"
    if result and result.get("stop_reason") == "refusal":
        return "Claude가 이 요청을 거절했습니다. 요청을 바꿔 다시 해 주세요"
    return f"Claude Code가 실패했습니다 (종료 코드 {returncode})"


# what claude -p loads of the user's own, kept out (Claude Code 2.1's flags): --tools "" turns off the built-in tools
# only, so the MCP servers (and their tools) are left out with --strict-mcp-config and no --mcp-config; hooks,
# CLAUDE.md and memory, skills and plugins with --safe-mode; the settings files with --setting-sources ""; the skills'
# and custom commands with --disable-slash-commands. Not --bare: it reads an API key only, never the user's login.
CLAUDE_ISOLATION = ("--tools", "", "--strict-mcp-config", "--safe-mode", "--setting-sources", "",
                    "--disable-slash-commands")


def claude_argv(system, model, effort, imaged, schema):
    """The argv of claude -p: no tools and nothing of the user's own (CLAUDE_ISOLATION), the answer's shape forced
    (schema), no session kept. With an image the request goes in as
    stream-json (which claude takes only with a stream-json output); else as text on stdin. (--tools takes a list: an
    option, not the prompt, comes after it.)"""
    if imaged:
        argv = ["claude", "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose"]
    else:
        argv = ["claude", "-p", "--output-format", "json"]
    return argv + ["--json-schema", json.dumps(schema),
                   *CLAUDE_ISOLATION, "--system-prompt", system, "--model", model, "--effort", effort,
                   "--no-session-persistence"]


def _claude_env(exe):
    """The environment of the claude child: this one without the team's key, and the folder of `exe` (and of what it
    links to) in front of its PATH. An app opened from Finder has a PATH of /usr/bin:/bin:/usr/sbin:/sbin only, and a
    claude installed through npm or nvm is a `#!/usr/bin/env node` script, whose node is in the folder beside it. Each
    folder is on the PATH once; the rest of the PATH stays as it was."""
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    front = []
    for folder in (os.path.dirname(exe), os.path.dirname(os.path.realpath(exe))):
        if folder and folder not in front:
            front.append(folder)
    path = env.get("PATH")
    rest = (path if path is not None else os.defpath).split(os.pathsep)
    env["PATH"] = os.pathsep.join(front + [p for p in rest if p not in front])
    return env


def _ask_claude_code(system, content, model, effort, schema):
    """claude -p (claude_argv), the request on stdin; with images, its content blocks go in as a stream-json user
    message (the result is the last line). The answer is of `schema`. The team's
    key is kept out of its environment: it runs on the user's own Claude Code login."""
    exe = local_settings.claude_path()
    if not exe:
        raise MotionAIError("이 맥에서 claude(Claude Code)를 찾지 못했습니다. 설치하고 로그인한 뒤 다시 해 주세요")
    imaged = any(b["type"] == "image" for b in content)
    if imaged:
        stdin = json.dumps({"type": "user", "message": {"role": "user", "content": content}}) + "\n"
    else:
        stdin = "\n\n".join(b["text"] for b in content)
    argv = claude_argv(system, model, effort, imaged, schema)
    env = _claude_env(exe)
    try:
        done = _run_claude(argv, exe, stdin, env)
    except OSError as e:
        raise MotionAIError(f"Claude Code를 실행하지 못했습니다 ({e.__class__.__name__})") from None
    result = None
    for line in reversed((done.stdout or "").strip().splitlines()):
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("type") == "result":
            result = row
            break
    if done.returncode != 0 or result is None or result.get("is_error") or result.get("subtype") != "success":
        raise MotionAIError(_claude_failure(result, done.stderr, done.returncode))
    used = result.get("modelUsage") or {}
    if used:
        tokens_in = sum((u.get("inputTokens") or 0) + (u.get("cacheReadInputTokens") or 0) +
                        (u.get("cacheCreationInputTokens") or 0) for u in used.values())
        tokens_out = sum(u.get("outputTokens") or 0 for u in used.values())
    else:
        u = result.get("usage") or {}
        tokens_in = (u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0) + \
            (u.get("cache_creation_input_tokens") or 0)
        tokens_out = u.get("output_tokens") or 0
    cost = result.get("total_cost_usd")
    usage = _usage(tokens_in, tokens_out, cost=cost if isinstance(cost, (int, float)) else None, model=model)
    _log_usage("claude-code", model, usage)
    if result.get("stop_reason") == "refusal":
        raise MotionAIError("Claude가 이 요청을 거절했습니다. 요청을 바꿔 다시 해 주세요")
    edit = result.get("structured_output")
    return (edit if isinstance(edit, dict) else _edit_of(result.get("result"))), usage


# ---- an item's plan (the 움직임 of 아이템)

def ask_item_plan(request, item, layers, rules, picture, card=None, card_request=None):
    """{"plan": the item's plan as answered (item_plan.PLAN_SCHEMA; to be checked with item_plan.clean_plan), "usage",
    "mode"}: a short call (ITEM_PLAN_EFFORT, at most ITEM_PLAN_MAX_TOKENS) with the item's picture, its elements
    numbered (`picture`: item_brief.item_picture), its parts now and, to refine, the plan the designer has open (card)
    with the request it was asked with (card_request). The fake connection answers the settings there are as a plan
    (item_plan.fake_plan). MotionAIError (Korean) when it cannot ask or the answer is no JSON object."""
    import item_plan
    mode, model = local_settings.mode(), local_settings.model()
    if mode == "fake":
        return {"plan": item_plan.fake_plan(rules, layers), "usage": _usage(0, 0, cost=0.0), "mode": mode}
    system, content = item_plan.build_messages(request, item, layers, rules, picture, card, card_request)
    if mode == "api":
        plan, usage = _ask_api(system, content, model, ITEM_PLAN_EFFORT, item_plan.PLAN_SCHEMA, ITEM_PLAN_MAX_TOKENS)
    else:
        plan, usage = _ask_claude_code(system, content, model, ITEM_PLAN_EFFORT, item_plan.PLAN_SCHEMA)
    return {"plan": plan, "usage": usage, "mode": mode}


def ask_hair_plan(request, item, places, settings, picture, card=None, card_request=None):
    """{"plan": the hair's plan as answered (hair_plan.PLAN_SCHEMA; to be checked with hair_plan.clean_plan), "usage",
    "mode"}: as ask_item_plan (ITEM_PLAN_EFFORT, at most ITEM_PLAN_MAX_TOKENS), with the hair's picture, the parts that
    bend and their element numbers (`places`), its settings and, to refine, the plan the designer has open (card) with
    the request it was asked with (card_request). The fake connection answers the settings there are as a plan
    (hair_plan.fake_plan). MotionAIError (Korean) when it cannot ask or the answer is no JSON object."""
    import hair_plan
    mode, model = local_settings.mode(), local_settings.model()
    if mode == "fake":
        return {"plan": hair_plan.fake_plan(settings, places), "usage": _usage(0, 0, cost=0.0), "mode": mode}
    system, content = hair_plan.build_messages(request, item, places, settings, picture, card, card_request)
    if mode == "api":
        plan, usage = _ask_api(system, content, model, ITEM_PLAN_EFFORT, hair_plan.PLAN_SCHEMA, ITEM_PLAN_MAX_TOKENS)
    else:
        plan, usage = _ask_claude_code(system, content, model, ITEM_PLAN_EFFORT, hair_plan.PLAN_SCHEMA)
    return {"plan": plan, "usage": usage, "mode": mode}
