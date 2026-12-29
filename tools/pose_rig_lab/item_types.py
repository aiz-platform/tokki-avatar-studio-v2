"""Which v2 outfits stand for the rest in a check (대표 점검), from item_types.json: a type is one outline (another length is
another type), and in it the plain ones ("plain") and the patterned ones are two. An item of no type stands for itself."""
import json
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
TYPES = HERE / "item_types.json"
FIXED = HERE.parents[1] / "catalog" / "check_fixed.json"  # the cases found and mended (check_all.py)
OFTEN = 3  # mended so many times: checked each time, whatever stands for its type


def mended():
    """{an outfit: how many times something of it was mended in parts v2}."""
    seen = Counter()
    for fix in json.loads(FIXED.read_text())["fixed"]:
        cases = " ".join(c for c in fix["cases"] if c.split("|")[0] in ("move", "outline", "combo", "same"))
        seen.update(set(re.findall(r"(?:top|bottom|shoes|socks|setup)/\w+", cases)))
    return seen


def often():
    return {item for item, n in mended().items() if n >= OFTEN}


def representatives(items, shapes=False):
    """Those of `items` that stand for all of them, in their order: one a type and plain or patterned, the one mended most,
    and the ones often mended. shapes: one a type only (what another is worn with: its pattern changes nothing there)."""
    of = {f"{slot}/{i}": (slot, t["name"], shapes or i in t.get("plain", ())) for slot, types in json.loads(TYPES.read_text()).items() for t in types for i in t["items"]}
    times, best = mended(), {}
    for item in items:
        kind = of.get(item, item)
        if kind not in best or times[item] > times[best[kind]]:
            best[kind] = item
    keep = set(best.values()) | (set() if shapes else often())
    return [item for item in items if item in keep]
