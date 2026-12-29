"""The joints' ranges live in catalog/joint_rules.json, read as joint_rules is imported."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "tools")]
import joint_rules  # noqa: E402


def test_the_file_holds_the_rules_the_module_reads():
    elbow, out, inward, knee = joint_rules._read()
    assert elbow == joint_rules.ELBOW and (out, inward, knee) == (joint_rules.HIP_OUT, joint_rules.HIP_IN, joint_rules.KNEE)


def test_the_engine_references_name_the_rules_file():
    import engine_bundle
    assert "catalog/joint_rules.json" in engine_bundle.SOURCES_BESIDE
