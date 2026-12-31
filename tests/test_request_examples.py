"""「요청 예시」 (catalog/examples.html): its sentences are the ones its pictures were made of, and one picked there comes to the request."""
import json
import re
import subprocess
from pathlib import Path

from studio_fixtures import server  # noqa: F401

ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT / "catalog" / "examples.html").read_text()
MADE = json.loads((ROOT / "catalog" / "examples" / "made.json").read_text())["examples"]


def test_each_sentence_is_the_one_its_picture_was_made_of():
    shown = re.findall(r'<img src="examples/([\w-]+)\.webp"', PAGE)
    assert set(shown) == set(MADE)
    for figure in re.findall(r'<figure class="ex">.*?</figure>', PAGE, re.S):
        name = re.search(r'examples/([\w-]+)\.webp', figure)[1]
        assert (ROOT / "catalog" / "examples" / f"{name}.webp").is_file(), name
        asked = re.search(r'data-request="([^"]+)"', figure)
        assert not asked or asked[1] == MADE[name]["request"], name


def test_a_sentence_picked_comes_to_the_request(server):  # noqa: F811
    done = subprocess.run(["node", str(ROOT / "tests" / "viewer_examples.js"), f"{server.base}/rig_test/index.html?view=motions"],
                          capture_output=True, text=True, timeout=120)
    assert done.returncode == 0, done.stderr[-2000:]
    out = json.loads(done.stdout)
    first, second = out["asks"][:2]
    assert out["errors"] == []
    assert out["said"] == "요청 칸에 넣었습니다"
    assert out["filled"] == [first, second, f"내가 쓴 말\n{first}"]
    assert out["other"] == ""  # (another studio page open)
    assert out["closed"].startswith("넣지 못했습니다")
    assert all(out["pictures"])
    assert [(at, shown, wide) for at, shown, wide, _ in out["tabs"]] == [(x, x, False) for x in ("how", "effects", "edit", "cannot")]
