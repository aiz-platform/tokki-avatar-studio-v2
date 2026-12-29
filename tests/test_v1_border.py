"""What goes when parts v1 goes (docs/v2-only.md), and that nothing else leans on it more than it does today: v2 is to run
without v1. A new use of a v1 module fails, and so does a tie listed here that is gone (take it off the list)."""
import ast
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
V1 = {*(f"pipeline/{n}.py" for n in (
    "motion_ai", "motion_brief", "motion_data", "motion_edit", "motion_graphics", "motion_parts", "motion_plan", "motion_style",
    "user_motions",                                       # the v1 motion maker and what it made
    "motion_types", "lottie_release", "checks",           # the v1 body's kinds of motion, its release, its checks
    "build", "compose_svg", "register")),
    *(f"tools/{n}.py" for n in (
        "motion_layers", "motion_graphics_reference", "user_motion_fixtures",
        "outfit_check", "outfit_frames", "outfit_regions", "arm_front_check",
        "joint_split/export", "joint_split/server"))}
# where both meet until then: the server, the checks and the package of both
MEET = {"tools/studio_server.py", "tools/check_all.py", "tools/engine_package.py"}
# what the code that stays still takes from v1's, by name: only to shrink
TIES = {
    ("pipeline/motion_v2.py", "motion_ai"): "MotionAIError REQUEST_MAX _about _ask_api _ask_claude_code _usage image_block",
    ("pipeline/part_check.py", "motion_ai"): "MotionAIError _ask_api _ask_claude_code _usage image_block",
    ("pipeline/ref_link.py", "motion_ai"): "IMAGE_MAX",
    ("pipeline/local_settings.py", "motion_ai"): "spent_today spent_total",
    ("pipeline/motion_v2.py", "user_motions"): "LABEL_MAX USER_MOTIONS_DIR",
    ("pipeline/catalog_rig.py", "user_motions"): "code_tests is_user_name labels load_all release_marks",
    ("pipeline/catalog_rig.py", "motion_graphics"): "with_graphics",
    ("pipeline/catalog_rig.py", "motion_types"): "LEGFIX SUIT SUIT_SLOT suits turns_legs type_of_selection variant variants_of",
    ("pipeline/acting.py", "motion_types"): "stripped variant",
    ("pipeline/engine_bundle.py", "motion_types"): "DEFAULT LEGFIX SPITEM_SLOT SUIT SUIT_SLOT TYPES leg_fixed load stripped suits type_of_selection variant",
    ("pipeline/rig_package.py", "motion_types"): "SPITEM_SLOT type_of_selection",
    ("pipeline/engine_bundle.py", "user_motions"): "code_tests released",
}


def uses(source, modules):
    """{module: the names of it the source takes}, imports inside functions too."""
    tree, alias, out = ast.parse(source), {}, defaultdict(set)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name in modules:
                    alias[a.asname or a.name] = a.name
                    out[a.name]  # (imported: a tie, whatever it is used for)
        elif isinstance(node, ast.ImportFrom) and node.module in modules:
            out[node.module] |= {a.name for a in node.names}
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in alias:
            out[alias[node.value.id]].add(node.attr)
    return out


def test_nothing_that_stays_leans_on_v1_more_than_listed():
    assert not [f for f in V1 | MEET if not (ROOT / f).exists()], "V1 or MEET names a file that is gone"
    # (build, export and server name other modules too, and nothing that stays imports v1's)
    modules = {Path(f).stem for f in V1} - {"build", "export", "server"}
    found = {}
    for folder in ("pipeline", "tools", "tools/pose_rig_lab", "engine/fixtures"):
        for path in sorted((ROOT / folder).glob("*.py")):
            rel = path.relative_to(ROOT).as_posix()
            if rel not in V1 | MEET:
                found |= {(rel, m): names for m, names in uses(path.read_text(), modules).items()}
    listed = {k: set(v.split()) for k, v in TIES.items()}
    more = {k: sorted(v - listed.get(k, set())) for k, v in found.items() if k not in listed or v - listed[k]}
    gone = {k: sorted(v - found.get(k, set())) for k, v in listed.items() if k not in found or v - found[k]}
    assert not more, f"code that stays takes more from v1 (docs/v2-only.md: put it in a module of its own): {more}"
    assert not gone, f"ties gone: take them off TIES: {gone}"


def test_a_use_inside_a_function_is_seen():
    got = uses("import a as x\ndef f():\n    from b import c\n    return x.y\nimport d\n", {"a", "b"})
    assert got == {"a": {"y"}, "b": {"c"}}
