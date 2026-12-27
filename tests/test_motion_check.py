"""모션 점검 (tools/pose_rig_lab/motion_check.js): what it must find, that the motions shipped have none of it, and the card
and the memos of the studio's 모션 menu, in the studio and in the Mac app's mode alike."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def node(script, *args):
    done = subprocess.run(["node", str(ROOT / "tests" / script), *args], capture_output=True, text=True, cwd=ROOT, timeout=170)
    assert done.returncode == 0, done.stderr[-3000:]
    return json.loads(done.stdout)


def test_a_motion_broken_on_purpose_is_found_and_a_calm_one_is_not():
    assert node("motion_check_faults.js") == {"calm": [], "jerk": ["speed"], "unrested": ["rest", "rest"], "swapped": ["swap"], "shown": ["hand"], "jumps": [],
                                               "ankle": [], "ankleBefore": ["march", "dance_combo"]}


def test_the_motions_shipped_have_nothing_to_mend():
    """A top with wide trousers (hands behind show between the legs), a robe, bare arms: where the faults were."""
    sys.path.insert(0, str(ROOT / "tools" / "pose_rig_lab"))
    import motion_check
    found = dict(motion_check.check(["top/top001", "setup/setup016", "setup/setup027", "bottom/bottom001", "bottom/bottom005"]))
    assert len(found) == 5
    assert [(o, f["motion"], f["message"]) for o, fs in found.items() for f in fs if f["level"] == "fix"] == []
