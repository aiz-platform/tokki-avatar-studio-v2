"""What is left is said before a build (tools/left_to_do.py), for what was missed before (docs/missed.md)."""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "pipeline")]
import left_to_do  # noqa: E402
import motion_v2  # noqa: E402
import outfit_drafts as od  # noqa: E402


def test_an_item_not_checked_or_with_a_place_left_is_said(tmp_path, monkeypatch):
    for key in ("headwear905", "headwear901", "hair913", "headitem902"):
        shutil.copytree(od.GIVEN / key, tmp_path / key)
    (tmp_path / "hair913" / "v6" / "checked.json").unlink()
    (tmp_path / "headitem902" / "draft.json").write_text("{")
    (tmp_path / "headwear901" / "v1" / "notes.json").unlink(missing_ok=True)
    monkeypatch.setattr(od, "GIVEN", tmp_path)
    n, left = left_to_do.items()
    assert n == 4 and [line.split(": ")[1] for line in left] == ["점검 안 함", "읽을 수 없음", "볼 곳 1개"], left


def test_a_motion_released_without_its_check_is_said(tmp_path, monkeypatch):
    monkeypatch.setattr(motion_v2, "released", lambda: [{"name": "m2_00000001", "label": "인사"}])
    monkeypatch.setattr(motion_v2, "USER_MOTIONS_DIR", tmp_path)
    assert left_to_do.motions() == (1, ["인사: 출시 점검을 다시 해야 함"])


def test_the_build_says_it_first():
    text = (ROOT / "app" / "build.sh").read_text()
    assert "  .venv/bin/python tools/left_to_do.py" in text.split('step "이전 빌드 지우기"')[0]
