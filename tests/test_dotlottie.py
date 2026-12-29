"""pipeline/dotlottie.py: the .lottie files of the exports."""
import json
import re
import zipfile

import pytest

import dotlottie


def test_write_dotlottie_has_the_v1_structure(tmp_path):
    lottie = {"v": "5.7.0", "fr": 30, "ip": 0, "op": 30, "w": 545, "h": 763, "ddd": 0,
              "nm": "hair.hair001.front_hair.585", "assets": [], "layers": [{"ty": 3, "ind": 1, "nm": "bone"}]}
    path = tmp_path / "made" / "front_hair.lottie"  # (the folder is made)
    size = dotlottie.write_dotlottie(path, lottie)
    anim_id = dotlottie.animation_id(lottie["nm"])
    assert anim_id == "hair_hair001_front_hair_585"
    assert size == path.stat().st_size
    with zipfile.ZipFile(path) as z:
        assert z.namelist() == ["manifest.json", f"animations/{anim_id}.json"]
        manifest = json.loads(z.read("manifest.json"))
        assert manifest["version"] == "1"
        assert manifest["animations"] == [{"id": anim_id, "playMode": "normal"}]
        assert manifest["generator"] and manifest["author"]
        assert json.loads(z.read(f"animations/{anim_id}.json")) == lottie
    assert [p.name for p in path.parent.iterdir()] == ["front_hair.lottie"]  # (no temp file left)
    first = path.read_bytes()
    dotlottie.write_dotlottie(path, lottie)  # (the same input, the same bytes: no clock in the file)
    assert path.read_bytes() == first



def test_an_animation_id_is_a_safe_name():
    for nm in ("hair.hair001.front_hair.585", "base.-.body.135", "a b/../é.x", "", None):
        assert re.fullmatch(r"[A-Za-z0-9_-]+", dotlottie.animation_id(nm)), nm
    assert dotlottie.animation_id("base.-.body.135") == "base_-_body_135"



def test_write_dotlottie_leaves_nothing_when_it_cannot_write(tmp_path):
    (tmp_path / "file").write_text("x")
    with pytest.raises(OSError):
        dotlottie.write_dotlottie(tmp_path / "file" / "a.lottie", {"nm": "a"})
    assert [p.name for p in tmp_path.iterdir()] == ["file"]

