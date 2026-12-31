"""The clothes on the 리깅 테스트 page are drawn by the engine's own Rust, which keeps what is worn: what is changed on the page
and not saved yet is drawn at once, and gone again as it is taken back."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_what_is_not_saved_yet_is_drawn():
    p = subprocess.run(["node", str(ROOT / "tests" / "viewer_engine_clothes.js"), str(ROOT / "catalog/rig_test/index.html")], capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stderr
    assert json.loads(p.stdout) == {k: [True, True] for k in ("piece", "colour", "length", "hips", "joints", "worn")}
