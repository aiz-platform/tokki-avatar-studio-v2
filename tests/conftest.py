import os
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
# the catalog the tests are written against (0.52.5, tests/fixtures/catalog), whichever one this Mac has loaded: set
# before any pipeline module is imported (they keep its paths), and the servers and tools the tests start inherit it
os.environ["AVATAR_CATALOG_DIR"] = str(ROOT / "tests" / "fixtures" / "catalog")
os.environ.pop("AVATAR_CATALOG_PINNED", None)  # (a studio server's own pin, if the tests run under one: catalog_store.pin)
# nor the rigged fragments this Mac keeps (catalog/rigged or a version's rigged/): an empty store of the tests' own
_NO_RIGGED = tempfile.TemporaryDirectory(prefix="avatar_rigged_")
os.environ.setdefault("AVATAR_RIGGED_DIR", _NO_RIGGED.name)
# nor the scenes the items are rigged from (build/catalog_items): test runs side by side, or a studio at work, write the
# same item's files over each other's
_NO_ITEMS = tempfile.TemporaryDirectory(prefix="avatar_catalog_items_")
os.environ["AVATAR_CATALOG_ITEMS_DIR"] = _NO_ITEMS.name
# the checks look at every animation in the tests (pipeline/checks.py keeps what it found otherwise: a test that
# changes a limit or draws on a store of its own must not meet what another run kept)
os.environ.setdefault("AVATAR_CHECK_CACHE", "off")
# nor the motions designers made on this Mac (user_motions/): an empty folder of the tests' own, whatever the
# environment says. Set here, not in a fixture: a test module lists the motions when it is collected
# (test_equivalence.MOTIONS), before any fixture runs, and every pipeline module reads the folder when it is imported.
_NO_USER_MOTIONS = tempfile.TemporaryDirectory(prefix="avatar_user_motions_")
os.environ["AVATAR_USER_MOTIONS_DIR"] = _NO_USER_MOTIONS.name
# nor the Lottie files a designer handed the motion maker (build/motion_imports/): a folder of the tests' own, which the
# studio server reads when it is imported (the maker's tests put it in a folder of their own each, too)
_NO_IMPORTS = tempfile.TemporaryDirectory(prefix="avatar_motion_imports_")
os.environ["AVATAR_MOTION_IMPORTS_DIR"] = _NO_IMPORTS.name
# nor the item versions kept on this Mac (build/item_drafts/): only the newest 50 stay, and the tests' own pushed the
# designer's out
_NO_ITEM_DRAFTS = tempfile.TemporaryDirectory(prefix="avatar_item_drafts_")
os.environ["AVATAR_ITEM_DRAFTS_DIR"] = _NO_ITEM_DRAFTS.name
# nor the 시안 and the memos kept on this Mac (outfit_drafts/): a work zip holds the memos
_NO_DRAFTS = tempfile.TemporaryDirectory(prefix="avatar_outfit_drafts_")
os.environ["AVATAR_OUTFIT_DRAFTS_DIR"] = _NO_DRAFTS.name


@pytest.fixture(scope="session")
def catalog():
    from catalog_model import Catalog
    return Catalog()


@pytest.fixture(scope="session")
def head_box(catalog):
    import catalog_rig
    return catalog_rig.reference_head_box(catalog)


@pytest.fixture(scope="session")
def item_rigs(catalog, head_box):
    """(slot, item) -> (scene, rig, canvas, owned), built once per test run."""
    import catalog_rig
    cache = {}

    def get(slot, item):
        if (slot, item) not in cache:
            cache[(slot, item)] = catalog_rig.item_rig(catalog, slot, item, head_box)
        return cache[(slot, item)]
    return get


@pytest.fixture(autouse=True, scope="session")
def isolated_studio_files(tmp_path_factory):
    """Tests and the studio servers they start never touch the studio's own files."""
    os.environ["AVATAR_SETS_DIR"] = str(tmp_path_factory.mktemp("sets"))
    # nor build/motion_ai_usage.jsonl (모션 만들기's usage record)
    os.environ["AVATAR_MOTION_AI_USAGE"] = str(tmp_path_factory.mktemp("motion_ai") / "usage.jsonl")
    # nor catalog/motion_types.json: an empty assignment file of their own
    import motion_types
    path = tmp_path_factory.mktemp("mtypes") / "motion_types.json"
    os.environ["AVATAR_MOTION_TYPES"] = str(path)
    motion_types.MOTION_TYPES = path
    yield


@pytest.fixture
def work_folders(tmp_path, monkeypatch):
    """What a work zip holds besides the motions and the sets, in folders of the test's own (nothing there yet)."""
    import check_all
    import studio_server
    monkeypatch.setenv("AVATAR_OUTFIT_DRAFTS_DIR", str(tmp_path / "outfit_drafts"))
    monkeypatch.setattr(check_all, "IGNORES", tmp_path / "check_ignores.json")
    monkeypatch.setattr(check_all, "CHECKLIST", tmp_path / "check-checklist.md")
    for name in ("DRAFTS_DIR", "ITEM_DRAFTS_DIR", "IMPORTS_DIR"):
        monkeypatch.setattr(studio_server, name, tmp_path / name.lower())
    for name in ("TOP_FITS", "HIP_WIDTHS", "ITEM_RULES_V2", "PART_OVERRIDES"):
        monkeypatch.setattr(studio_server, name, tmp_path / getattr(studio_server, name).name)
