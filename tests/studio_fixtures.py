"""What the tests share: the studio server in this process (`server`, _raw), one of its own process (run_server), the
rigged store and the outfits it is made for (store, SELECTIONS), a Lottie drawn by lottie-web. A test module takes them
from here, never from another test module."""
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import catalog_rig  # noqa: E402
import local_settings  # noqa: E402
import motion_outfits  # noqa: E402
import motion_v2  # noqa: E402
import studio_server  # noqa: E402
from catalog_scene import REFERENCE_SELECTION  # noqa: E402

CHROME = Path(__file__).resolve().parent.parent / "tools" / "chrome" / "current" / "chrome-headless-shell"
SELECTIONS = {
    # glasses (tinted), halo (own pivot bone), cap over hair, outfit set
    "reference": REFERENCE_SELECTION,
    # skinned top/bottom, props in both hands, eye-covering sunglasses, cheek blush item
    "outfit": {"faceexpression": "faceexpression001-01", "hair": "hair001", "top": "top002",
               "bottom": "bottom001", "shoes": "shoes001", "socks": "socks004", "bddeco": "item002",
               "faceitem": "faceitem005", "facedeco": "facedeco001"},
    # 인상 2: lids and brows drawn in the face, a curved mouth without teeth
    "face2": {"faceexpression": "faceexpression002-01", "hair": "hair028", "setup": "setup001",
              "facedeco": "facedeco001"},
    # 인상 3: pupils only (no eye whites), a mouth drawn as a plain line
    "face3": {"faceexpression": "faceexpression003-01", "hair": "hair001", "top": "top002",
              "bottom": "bottom001", "faceitem": "faceitem002"},
    # 인상 4: tall eyes under arched drawn lids, a bar mouth with buck teeth
    "face4": {"faceexpression": "faceexpression004-01", "hair": "hair028", "setup": "setup001",
              "headitem": "headitem003"},
}


@pytest.fixture(scope="module")
def store(tmp_path_factory, catalog):
    import accessories
    path = tmp_path_factory.mktemp("rigged")
    old, old_acc, old_work = catalog_rig.RIGGED, accessories.ACCESSORY_PARTS, catalog_rig.WORK
    catalog_rig.RIGGED = path
    catalog_rig.WORK = tmp_path_factory.mktemp("work")  # its scenes differ from the other tests' (no accessories)
    # the whole exports know nothing of accessory motion (the halo would spin): compare without it
    accessories.ACCESSORY_PARTS = path / "no_accessory_parts.json"
    items = []
    for selection in SELECTIONS.values():
        items += catalog.selected_items(selection)
    _, failures = catalog_rig.generate(items, catalog=catalog)
    assert not failures
    yield path
    catalog_rig.RIGGED, accessories.ACCESSORY_PARTS, catalog_rig.WORK = old, old_acc, old_work


def run_server(store, extra_env=None):
    """Start tools/studio_server.py on the store; yields the viewer URL (a fixture body)."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    # (AVATAR_REVEAL_LOG: a notice pressed writes the Finder's command there, no Finder window opens on the Mac running these)
    env = {**os.environ, "AVATAR_RIGGED_DIR": str(store), "AVATAR_REVEAL_LOG": os.devnull, **(extra_env or {})}
    proc = subprocess.Popen([sys.executable, str(ROOT / "tools" / "studio_server.py"), "--port", str(port)],
                            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.time() + 20
    while True:
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/manifest", timeout=1)
            break
        except (urllib.error.URLError, ConnectionError, TimeoutError):  # (a busy machine: the first manifest takes over 1 s)
            if time.time() > deadline or proc.poll() is not None:
                proc.terminate()
                raise RuntimeError("studio_server.py did not come up in time")
            time.sleep(0.1)
    try:
        yield f"http://127.0.0.1:{port}/viewer.html"
    finally:  # (also when the generator is let go before its end: `break`, a failure in the loop)
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


_worker = []


class Client:
    def __init__(self, port):
        self.base = f"http://127.0.0.1:{port}"

    def _call(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"null")

    def post(self, path, body, expect=None):
        status, out = self._call("POST", path, body)
        if expect is None:
            assert status in (200, 202), (status, out)
        else:
            assert status == expect, (status, out)
        return out

    def get(self, path, expect=200):
        status, out = self._call("GET", path)
        assert status == expect, (status, out)
        return out

    def wait(self, job_id, timeout=300):
        deadline = time.time() + timeout
        while time.time() < deadline:
            job = self.get(f"/api/jobs/{job_id}")
            if job["state"] not in ("queued", "running"):
                return job
            time.sleep(0.1)
        raise AssertionError(f"job {job_id} still going after {timeout}s")


def pass_check(name):
    """The 출시 점검 of a kept motion as one that found nothing and was watched leaves it -> what the release is asked with."""
    import release_gate
    release_gate.keep(name, release_gate.mark(release_gate.motion_of(name), studio_server.RIG_TEST_PAGE), [{"item": "top/top001", "fit": "", "found": []}])
    return {"do": "release", "name": name, "ok": ["watched"]}


@pytest.fixture
def server(tmp_path, monkeypatch):
    saved_env = dict(os.environ)  # (the settings write os.environ: put back whatever they changed)
    made = tmp_path / "user_motions"
    os.environ["AVATAR_USER_MOTIONS_DIR"] = str(made)  # (the manifest's subprocess reads it)
    os.environ["MOTION_AI"] = "fake"
    os.environ["AVATAR_MOTION_AI_USAGE"] = str(tmp_path / "usage.jsonl")
    for key in ("ANTHROPIC_API_KEY", "MOTION_AI_MODEL", "MOTION_AI_EFFORT", "MOTION_AI_MAX_TOKENS"):
        os.environ.pop(key, None)
    monkeypatch.setattr(motion_outfits, "outfits", lambda whole=False: ["top/top001", "bottom/bottom014"])  # (all of them: 20 s a version)
    monkeypatch.setattr(motion_v2, "USER_MOTIONS_DIR", made)
    monkeypatch.setattr(local_settings, "ENV_FILE", tmp_path / ".env.local")
    monkeypatch.setattr(studio_server, "TIMING_LOG", tmp_path / "timing.jsonl")
    studio_server._store_info_cache.update(mtime=None, data=None)
    if not _worker:  # (the module's workers, once, as main() starts them)
        _worker.extend(threading.Thread(target=t, daemon=True) for t in (studio_server.worker,
                                                                           studio_server.create_worker, studio_server.outfits_worker))
        for t in _worker:
            t.start()
    httpd = studio_server.StudioHTTPServer(("127.0.0.1", 0), studio_server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        yield Client(httpd.server_address[1])
    finally:
        httpd.shutdown()
        httpd.server_close()
        studio_server._store_info_cache.update(mtime=None, data=None)
        os.environ.clear()
        os.environ.update(saved_env)


def _raw(server, method, path, data=None, headers=None):
    """(status, answer) of a request with these headers only (no JSON content type unless given)."""
    req = urllib.request.Request(server.base + path, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


def lottie_web_frames(lottie, frames, out_dir):
    path = out_dir / "anim.json"
    path.write_text(json.dumps(lottie))
    subprocess.run(["node", str(ROOT / "tools" / "render_frames.js"), "lottie", str(path), str(out_dir),
                    ",".join(map(str, frames)), str(lottie["fr"])], check=True, capture_output=True)
    return [np.asarray(Image.open(out_dir / f"lottie_{f:03d}.png").convert("RGBA"), dtype=np.int16) for f in frames]
