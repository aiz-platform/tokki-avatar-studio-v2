"""출시 점검 (tools/release_check/release_check.py): what it takes for a defect. The parts themselves are run before a release (docs/release-check.md)."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "release_check"))
import release_check  # noqa: E402


def test_what_the_effects_alone_make_other_is_told(tmp_path):
    """An effect the engine leaves out is found; a tail that is elsewhere with and without the effects, and an edge 1 px off, are not."""
    (tmp_path / "engine").mkdir()

    def put(motion, page, engine):
        for path, boxes in ((tmp_path / f"c__{motion}__7.png", page), (tmp_path / "engine" / f"worn__c__{motion}__7__live.png", engine)):
            pic = Image.new("RGBA", (100, 100))  # (the page's is see-through, the ground under it)
            for box, colour in boxes:
                ImageDraw.Draw(pic).rectangle(box, fill=colour)
            pic.save(path)

    tail, tail_there, star, star_near = ((10, 10, 19, 19), "orange"), ((40, 10, 49, 19), "orange"), ((60, 60, 69, 69), "red"), ((61, 60, 70, 69), "red")
    for name, page, engine, most in (("same", [tail, star], [tail_there, star], 0), ("near", [tail, star], [tail_there, star_near], 0), ("none", [tail, star], [tail_there], 100)):
        put(name, page, engine)
        put(name + "_bare", [tail], [tail_there])
        assert release_check.effects_apart(tmp_path, "c", name, 7, (255, 255, 255)) == most, name
    assert release_check.FX_OFF < 100


def test_no_motion_of_the_designers_is_no_problem(tmp_path, monkeypatch, capsys):
    """(and nothing is drawn for it)"""
    import motion_v2
    monkeypatch.setattr(motion_v2, "USER_MOTIONS_DIR", tmp_path)
    assert release_check.fx(None, tmp_path / "out") == [] and "없습니다" in capsys.readouterr().out and not (tmp_path / "out").exists()
