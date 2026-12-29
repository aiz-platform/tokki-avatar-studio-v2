"""A Lottie written as a .lottie file (dotLottie v1): what the item Lotties of parts v1 and v2 are saved as."""
import contextlib
import json
import re
import zipfile
from pathlib import Path

DOTLOTTIE_GENERATOR = "avatar-studio"  # (the manifest.json of a .lottie names its maker)
ZIP_TIME = (1980, 1, 1, 0, 0, 0)  # the same part, the same bytes: no clock in the file


def animation_id(name):
    """The id of the animation in a .lottie: its Lottie's name with every character a file name could mind written "_"."""
    return re.sub(r"[^A-Za-z0-9_-]+", "_", str(name or "")).strip("_") or "animation"


def write_dotlottie(path, lottie):
    """Write the Lottie as a dotLottie v1 file: a zip of manifest.json and animations/<id>.json, nothing else. The zip is
    made under a temporary name next to the file and moved into place (a file that is there is never half replaced).
    The folder is made. Returns the bytes written. OSError when it cannot write (nothing is left behind)."""
    path = Path(path)
    anim_id = animation_id(lottie.get("nm"))
    manifest = {"version": "1", "generator": DOTLOTTIE_GENERATOR, "author": DOTLOTTIE_GENERATOR,
                "animations": [{"id": anim_id, "playMode": "normal"}]}
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for name, data in (("manifest.json", manifest), (f"animations/{anim_id}.json", lottie)):
                info = zipfile.ZipInfo(name, date_time=ZIP_TIME)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o644 << 16
                z.writestr(info, json.dumps(data, separators=(",", ":")), compresslevel=9)
        tmp.replace(path)
    finally:
        with contextlib.suppress(OSError):
            tmp.unlink(missing_ok=True)  # (it is gone once it was moved)
    return path.stat().st_size
