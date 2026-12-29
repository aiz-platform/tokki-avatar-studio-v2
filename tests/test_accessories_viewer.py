import base64
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from studio_fixtures import CHROME, run_server

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not CHROME.exists() or not shutil.which("node"), reason="needs Chrome and node")


def test_the_editor_preview_plays_the_items_that_move(tmp_path):
    # an empty store: the editor asks the server to rig the moving items, then plays only their parts
    selection = {"faceexpression": "faceexpression001-01", "headitem": "headitem012", "bddeco": "Item030"}
    serving = run_server(tmp_path / "rigged")
    url = next(serving)
    try:
        code = base64.urlsafe_b64encode(json.dumps(selection).encode()).decode().rstrip("=")
        out = subprocess.run(["node", str(ROOT / "tests" / "viewer_part_motion.js"), f"{url}#s={code}",
                              "headitem/headitem012", "bddeco/Item030"],
                             check=True, capture_output=True, text=True, cwd=ROOT, timeout=200).stdout
    finally:
        next(serving, None)
    moving = json.loads(out)["moving"]
    assert {"/".join(p.split("/")[:2]) for p in moving} == {"headitem/headitem012", "bddeco/Item030"}  # nothing else
    assert {p.split("/")[2] for p in moving if p.startswith("bddeco/")} == {"front_bddeco", "back_bddeco"}
