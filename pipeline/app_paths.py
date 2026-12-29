"""Where the studio writes. One place decides it, every module that writes under the repository root asks here.

AVATAR_DATA_DIR (the Mac app's data folder, ~ expanded) is the root of everything the studio writes: catalogs/, build/,
user_motions/, sets/ and .env.local. Without it the root is the repository (ROOT), so the studio started from a checkout writes where it always did. The variable is read on every call,
never kept: a module keeps the path it got as it was imported, as before.

A folder that has a variable of its own (AVATAR_CATALOGS_DIR, AVATAR_SETS_DIR, AVATAR_USER_MOTIONS_DIR,
AVATAR_OUTPUT_DIR, ...) keeps using it first; the callers write `Path(os.environ.get("<variable>") or data_path(...))`.
What the studio only reads (pipeline/, catalog/'s pages and settings in git) stays at ROOT.

Standard library only: every module of pipeline/ and tools/ may import it.
"""
import json
import multiprocessing
import os
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # the repository (or the app's copy of its sources)
DATA_DIR = "AVATAR_DATA_DIR"


def in_app_data():
    """True when AVATAR_DATA_DIR is given (the app): what the studio writes is not in the repository then."""
    return bool(os.environ.get(DATA_DIR))


def data_root():
    """The root of what the studio writes: AVATAR_DATA_DIR (~ expanded) when it is given, else the repository."""
    given = os.environ.get(DATA_DIR)
    return Path(given).expanduser() if given else ROOT


def data_path(*parts):
    """A path under data_root()."""
    return data_root().joinpath(*parts)


def page_script(name):
    """The start of the command that runs a script of tools/pose_rig_lab which opens the 리깅 테스트 page in Chrome: node, or
    in the Mac app the app itself (AVATAR_PAGE_RUNNER, app/page_script.js), where there is neither Node nor Chrome."""
    runner = os.environ.get("AVATAR_PAGE_RUNNER")
    # (sRGB: a window draws in its screen's colors, headless Chrome does not; read from the command line only)
    return [*json.loads(runner), "--force-color-profile=srgb", "--page-script", name] if runner else ["node", str(ROOT / "tools" / "pose_rig_lab" / name)]


def leave_with_parent(every=2.0):
    """A job the studio's server started (점검, 아이템별 Lottie) ends when that server is gone, its workers too: killed alone, it
    left them going for up to an hour."""
    parent = os.getppid()

    def watch():
        while os.getppid() == parent:
            time.sleep(every)
        for worker in multiprocessing.active_children():
            worker.terminate()
        os._exit(1)
    threading.Thread(target=watch, daemon=True).start()
