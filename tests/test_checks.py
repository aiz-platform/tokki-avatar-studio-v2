"""pipeline/checks.py: what the studio's 점검 finds, and the studio's buttons for it."""

import numpy as np

import checks

H, W = 60, 60


def frames(n, draw):
    """n RGBA frames, white, with draw(frame index, image) painting on each."""
    out = []
    for f in range(n):
        im = np.full((H, W, 4), 255, np.int16)
        draw(f, im)
        out.append(im)
    return out


def block(im, x, y, size=14):
    im[y:y + size, x:x + size, :3] = 0


def test_a_part_shown_for_a_frame_is_a_pop():
    shown = frames(12, lambda f, im: block(im, 20, 20) if f == 5 else None)
    found = checks.frame_issues(shown, 30)
    assert [(i["kind"], i["frame"]) for i in found] == [("pop", 5)]
    assert found[0]["image"].startswith("data:image/png;base64,") and found[0]["box"][:2] == [20, 20]
    two = frames(12, lambda f, im: block(im, 20, 20) if f in (5, 6) else None)
    assert [(i["kind"], i["frame"]) for i in checks.frame_issues(two, 30)] == [("pop", 5)]


def test_a_shiver_and_a_move_are_not_pops():
    """A part moved and back (thin bands along its edges, a stomp) or a shiver every other frame (nervous) is on
    purpose; a quick move over a few frames is no jump."""
    stomp = frames(12, lambda f, im: block(im, 20, 20 + (2 if f == 5 else 0), 30))
    assert checks.frame_issues(stomp, 30) == []
    shiver = frames(20, lambda f, im: block(im, 20, 20) if f % 2 and 4 < f < 16 else None)
    assert checks.frame_issues(shiver, 30) == []
    slide = frames(20, lambda f, im: block(im, min(max(f - 6, 0), 4) * 9, 20, 24))
    assert [i for i in checks.frame_issues(slide, 30) if i["kind"] == "jump"] == []


def test_a_change_done_at_once_is_a_jump():
    """Still, then everything changed in one frame (a change meant to ease in)."""
    snap = frames(16, lambda f, im: (block(im, 5, 5, 25), block(im, 32, 32, 25)) if f >= 8 else None)
    assert [(i["kind"], i["frame"]) for i in checks.frame_issues(snap, 30)] == [("jump", 8)]


# ---------------------------------------------------------------- the studio's buttons
