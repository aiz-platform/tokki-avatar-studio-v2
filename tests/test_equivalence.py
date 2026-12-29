import json

import numpy as np
import pytest
from rlottie_python import LottieAnimation

import catalog_rig
from legacy_compose import legacy_compose
from studio_fixtures import SELECTIONS, store  # noqa: F401

MOTIONS = list(catalog_rig.all_motions())


@pytest.fixture(scope="module")
def plain_rigs(store, catalog, head_box):
    """Like conftest's item_rigs, but rigged without accessory motion and kept to this module
    (the shared cache would hand those rigs to the other tests)."""
    cache = {}

    def get(slot, item):
        if (slot, item) not in cache:
            cache[(slot, item)] = catalog_rig.item_rig(catalog, slot, item, head_box)
        return cache[(slot, item)]
    return get


def render(lottie, frames, path):
    path.write_text(json.dumps(lottie))
    anim = LottieAnimation.from_file(str(path))
    return [np.asarray(anim.render_pillow_frame(frame_num=f).convert("RGBA"), dtype=np.int16) for f in frames]


@pytest.mark.parametrize("motion_name", MOTIONS)
@pytest.mark.parametrize("set_name", list(SELECTIONS))
def test_stacked_store_matches_whole_exports(store, catalog, plain_rigs, tmp_path, set_name, motion_name):
    motion = catalog_rig.all_motions()[motion_name]
    selection = SELECTIONS[set_name]
    new, missing = catalog_rig.compose(catalog, selection, motion_name, fade=False)
    assert not missing
    old = legacy_compose(catalog, selection, motion, plain_rigs)
    frames = motion.check_frames or [0, motion.frames // 2]
    for f, a, b in zip(frames, render(new, frames, tmp_path / "new.json"), render(old, frames, tmp_path / "old.json")):
        diff = np.abs(a - b)
        assert diff.max() <= 2 and (diff > 0).mean() < 0.001, (set_name, motion_name, f, int(diff.max()))


@pytest.mark.parametrize("set_name", list(SELECTIONS))
def test_every_motion_plays_alike_on_ios_and_android(store, catalog, set_name):
    """The 모션 tab's 내보내기 writes what compose stacks: nothing in it the mobile players take otherwise
    (lottie_compat: the server refuses such an export)."""
    import lottie_compat
    for motion_name in MOTIONS:
        lot, missing = catalog_rig.compose(catalog, SELECTIONS[set_name], motion_name)
        assert not missing and lottie_compat.problems(lot) == [], (set_name, motion_name)
