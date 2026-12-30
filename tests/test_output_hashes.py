"""What v1 and v2 draw stays as it was (tools/output_hashes.py), and the v2 outfits and motions are data in git
(tools/pose_rig_lab/made/) that only an asked-for conversion changes."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAB = ROOT / "tools" / "pose_rig_lab"
sys.path.insert(0, str(ROOT / "tools"))
import output_hashes  # noqa: E402


def test_nothing_drawn_has_changed():
    """(about a minute) Failed: look at the items named in the studio; if the change is meant and the owner agreed,
    `.venv/bin/python tools/output_hashes.py --accept`."""
    done = subprocess.run([sys.executable, str(ROOT / "tools" / "output_hashes.py")], cwd=ROOT, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr[-2000:]


def test_a_change_is_named():
    kept = {"motions": {"idle": "a"}, "v1": {"top/top001": {"hop": "a", "idle": "b"}}, "v2": {"hair/hair001": {"idle": "a"}}}
    now = {"motions": {"idle": "a"}, "v1": {"top/top001": {"hop": "x"}}, "v2": {"hair/hair001": {"idle": "a"}, "hair/hair002": {"idle": "a"}}}
    assert output_hashes.compare(kept, kept) == []
    assert output_hashes.compare(kept, now) == ["바뀜: v1 top/top001 hop", "없어짐: v1 top/top001 idle", "새로 생김: v2 hair/hair002 idle"]
    assert json.loads(output_hashes.text(now)) == now


def test_the_page_is_what_the_data_makes(tmp_path):
    """catalog/rig_test/ is committed as build.py makes it from the data. Failed: run build.py and look at its git diff."""
    spec = importlib.util.spec_from_file_location("pose_rig_lab_build", LAB / "build.py")  # (pipeline/ has a build.py too)
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    made = {n: getattr(build, n) for n in ("OUT", "V2_LIST", "SHOES_FRONT")}
    for n, at in made.items():
        setattr(build, n, tmp_path / at.name)
    build.main()
    assert [n for n, at in made.items() if (tmp_path / at.name).read_bytes() != at.read_bytes()] == []


def test_one_outfit_converted_leaves_the_others(tmp_path):
    out = tmp_path / "parts_v2.json"
    others = [{"id": "base/body", "pieces": []}, {"id": "top/top002", "pieces": []}]
    out.write_text(json.dumps([others[0], {"id": "top/top001", "pieces": []}, others[1]]))
    subprocess.run([sys.executable, str(LAB / "parts_v2.py"), str(out), "--into", "top/top001"], cwd=ROOT, check=True, capture_output=True)
    body, top, other = json.loads(out.read_text())
    assert [body, other] == others and top["id"] == "top/top001" and top["pieces"]
    assert len(out.read_text().splitlines()) == 5  # (one a line)


def test_an_outfit_not_worn_as_v2_is_not_converted():
    done = subprocess.run([sys.executable, str(LAB / "build.py"), "--convert", "top/top999"], cwd=ROOT, capture_output=True, text=True)
    assert done.returncode and "top/top999" in done.stderr
