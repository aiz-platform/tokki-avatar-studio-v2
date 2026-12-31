"""tools/pose_rig_lab/engine_check.py: the engine's findings set beside the 점검 탭's (the search itself: engine/core/src/v2/check.rs's tests)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "pose_rig_lab"))
import engine_check  # noqa: E402


def test_each_finding_of_a_run_is_looked_for_by_its_kind_place_and_pose():
    summary = {"issues": [
        {"group": "outline", "target": "top/top001", "kind": "kink", "pose": "베이직", "at": [90, 160], "message": "", "also": [
            {"pose": "뒷짐", "at": [91, 161]}]},
        {"group": "outline", "target": "top/top001", "kind": "gap", "pose": "베이직", "at": [90, 160], "message": ""},
        {"group": "outline", "target": "top/top001", "kind": "arm", "pose": "베이직", "at": [90, 160], "message": ""},  # (not ported: left out)
        {"group": "move", "target": "setup/setup018", "kind": "shape", "motion": "auto_shy", "frame": 4, "at": [110, 172], "message": ""}]}
    kink = {"id": "top/top001", "kind": "꺾임", "at": [90.5, 160.5], "size": 5, "off": 0.8, "times": 1}
    found = [{**kink, "pose": "베이직"}, {**kink, "pose": "대기"}, {**kink, "motion": "wave", "frame": 3},
             {"id": "setup/setup018", "kind": "튐", "motion": "auto_shy", "frame": 5, "at": [113, 175], "size": 2, "times": 1}]
    both, lost, more = engine_check.against(found, list(engine_check.told_by(summary)))
    assert [(t["kind"], t["where"]) for t in both] == [("꺾임", "베이직"), ("튐", "auto_shy")]
    assert [(t["kind"], t["where"]) for t in lost] == [("꺾임", "뒷짐"), ("틈", "베이직")]
    assert [f["pose"] for f in more] == ["대기"] and engine_check.seen(more[0])
