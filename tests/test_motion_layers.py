import json
import subprocess
import sys
from pathlib import Path

import pytest

import motions

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import motion_layers  # noqa: E402


def test_every_code_motion_is_listed():
    data = json.loads((ROOT / "catalog" / "motion_layers.json").read_text())["motions"]
    names = {m().name for m in motions.ALL}
    assert set(data) == names and all(data[n]["about"] for n in names)


def test_the_file_is_what_the_tool_writes_now():
    assert subprocess.run([sys.executable, "tools/motion_layers.py", "--check"], cwd=ROOT).returncode == 0


def test_the_guide_s_row_is_the_label_and_the_about():
    data = json.loads((ROOT / "catalog" / "motion_layers.json").read_text())["motions"]
    rows = motion_layers.guide_rows((ROOT / "docs" / "emotion-motion-guide.md").read_text())
    for make in motions.ALL:
        m = make()
        assert data[m.name]["frames"] == m.frames
        assert (data[m.name]["label"], data[m.name]["about"]) == rows[m.name]


def test_the_guide_s_motion_table_is_the_first_table_of_four_columns():
    rows = motion_layers.guide_rows("\n".join([
        "| 모션 | 통형 버전 |", "|---|---|", "| `wave` | 다른 표 |", "",
        motion_layers.TABLE_HEAD, "|---|---|---|---|",
        "| `idle` | 기본 대기 | 90 | 숨쉬기, 깜빡임 |", "| `wave` | 손 흔들기 | 60 | 손 흔들기 |", "",
        "| 모션 | 더 있는 표 |", "|---|---|", "| `idle` | 또 다른 표 |"]))
    assert rows == {"idle": ("기본 대기", "숨쉬기, 깜빡임"), "wave": ("손 흔들기", "손 흔들기")}
    with pytest.raises(ValueError):
        motion_layers.guide_rows("| 모션 | 이름 |")


def test_a_motion_the_guide_lacks_gets_its_label():
    guide = (ROOT / "docs" / "emotion-motion-guide.md").read_text()
    lines = guide.splitlines()
    without = "\n".join(line for line in lines if not line.startswith("| `shy` | 부끄러움 |"))
    assert len(without.splitlines()) == len(lines) - 1
    record, missing = motion_layers.build(without)
    shy = record["motions"]["shy"]
    assert missing == ["shy"] and shy["label"] == shy["about"] == "부끄러움"
    assert motion_layers.build(guide)[1] == []
