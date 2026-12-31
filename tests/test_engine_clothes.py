"""The clothes drawn by the engine's own Rust on the 리깅 테스트 page (?draw=engine, a trial): as the page's JS draws them."""
import copy
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "tools" / "pose_rig_lab"


def module(name):
    spec = importlib.util.spec_from_file_location("lab_" + name, LAB / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.mark.skipif(not shutil.which("wasm-pack"), reason="wasm-pack (cargo install wasm-pack)")
def test_the_engine_draws_the_pages_clothes_as_the_page_does(tmp_path):
    build = module("build")
    build.ENGINE_CLOTHES = tmp_path / "engine_clothes.js"
    build.engine_clothes()
    mine = copy.deepcopy(next(it for it in json.loads(build.PARTS_V2.read_text()) if it["id"] == "top/top011"))
    mine["id"] = "top/draft1"  # (a 시안: an outfit only this page has)
    page = tmp_path / "index.html"
    page.write_text(module("draft").page_with({"id": mine["id"], "key": "draft1", "slot": "top", "name": "시안", "items": [mine]}))
    p = subprocess.run(["node", str(ROOT / "tests" / "viewer_engine_clothes.js"), str(page)], capture_output=True, text=True, timeout=300)
    assert p.returncode == 0, p.stderr
    got = json.loads(p.stdout)
    assert got["drawn"] == 72 and got["off"] == []
