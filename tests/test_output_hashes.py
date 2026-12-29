"""What v1 and v2 draw stays as it was (tools/output_hashes.py)."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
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
