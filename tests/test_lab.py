"""모아보기 (tools/pose_rig_lab/page.html): its poses."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))


def test_the_studio_and_the_rigging_page_call_a_pose_the_same():
    """main.js and pose_rig_lab/page.html each hold POSE_LABEL: every one of the designer's 동작NN, named alike."""
    read = lambda path: dict(re.findall(r'(동작\d\d): "([^"]+)"', re.search(r"const POSE_LABEL = \{(.*?)\};", (ROOT / path).read_text()).group(1)))  # noqa: E731
    names = read("catalog/studio/main.js")
    assert names == read("tools/pose_rig_lab/page.html") and list(names) == [f"동작0{n}" for n in range(1, 7)]
