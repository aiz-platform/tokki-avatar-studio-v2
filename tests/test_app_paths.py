"""Where the studio writes: AVATAR_DATA_DIR (the Mac app's data folder) when given, the repository as before when not
(pipeline/app_paths.py, docs/superpowers/specs/2026-11-24-studio-mac-app-design.md section 6).

Modules keep their path constants as they are imported, so the one test that needs them under another data folder
starts a Python of its own (reloading tools/studio_server in this process would reset its queues and locks that the
other test files hold)."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import app_paths
import catalog_store

ROOT = Path(__file__).resolve().parent.parent

# the variables that name one of the folders themselves: they win over AVATAR_DATA_DIR, and tests/conftest.py sets some
OWN_FOLDERS = {
    "AVATAR_CATALOGS_DIR": "catalogs",
    "AVATAR_SETS_DIR": "sets",
    "AVATAR_USER_MOTIONS_DIR": "user_motions",
    "AVATAR_CATALOG_ITEMS_DIR": "catalog_items",
    "AVATAR_OUTPUT_DIR": "output",
    "AVATAR_ITEM_DRAFTS_DIR": "item_drafts",
    "AVATAR_TIMING_LOG": "studio_timing.jsonl",
    "AVATAR_MOTION_AI_USAGE": "usage.jsonl",
}

# every constant a studio start keeps (as it imports the modules), printed as JSON to the file argv[2]
SCRIPT = r"""
import inspect, json, sys
from pathlib import Path
root = Path(sys.argv[1])
sys.path[:0] = [str(root / "pipeline"), str(root / "tools")]
import catalog_rig, catalog_scene, catalog_store, fetch_catalog, generated, local_settings, ai_client
import motion_v2, studio_server
found = {
    "catalogs": catalog_store.catalogs_dir(),
    "env_file": local_settings.ENV_FILE,
    "fetch_env_file": fetch_catalog.ENV_FILE,
    "v2_motions": motion_v2.folder(),
    "usage_log": ai_client.USAGE_LOG,
    "usage_path": ai_client.usage_path(),
    "generated": generated.GEN_DIR,
    "catalog_items": catalog_rig.WORK,
    "scene": catalog_scene.SCENE_DIR,
    "scene_default": inspect.signature(catalog_scene.build_scene).parameters["out_dir"].default,
    "sets": studio_server.SETS_DIR,
    "output": studio_server.OUTPUT_DIR,
    "item_drafts": studio_server.ITEM_DRAFTS_DIR,
    "timing": studio_server.TIMING_LOG,
    "item_preview": studio_server.ITEM_PREVIEW_WORK,
}
Path(sys.argv[2]).write_text(json.dumps({k: None if v is None else str(v) for k, v in found.items()}))
"""


def constants_under(tmp_path, data_dir=None, own=None):
    """What the studio's modules keep as their paths in a Python started with AVATAR_DATA_DIR=data_dir (none: unset)
    and, of the variables in OWN_FOLDERS, only those in `own` ({name: value})."""
    env = {k: v for k, v in os.environ.items() if k != "AVATAR_DATA_DIR" and k not in OWN_FOLDERS}
    if data_dir is not None:
        env["AVATAR_DATA_DIR"] = str(data_dir)
    env.update(own or {})
    out = tmp_path / "found.json"
    done = subprocess.run([sys.executable, "-c", SCRIPT, str(ROOT), str(out)], cwd=ROOT, env=env,
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return json.loads(out.read_text())


def test_without_the_variable_the_root_is_the_repository(monkeypatch):
    monkeypatch.delenv("AVATAR_DATA_DIR", raising=False)
    assert app_paths.ROOT == ROOT
    assert app_paths.data_root() == ROOT
    assert app_paths.in_app_data() is False
    assert app_paths.data_path("build", "x.json") == ROOT / "build" / "x.json"
    monkeypatch.setenv("AVATAR_DATA_DIR", "")  # (an empty value is no value)
    assert app_paths.data_root() == ROOT and app_paths.in_app_data() is False


def test_the_variable_moves_the_root_and_expands_home(monkeypatch, tmp_path):
    monkeypatch.setenv("AVATAR_DATA_DIR", str(tmp_path))
    assert app_paths.data_root() == tmp_path
    assert app_paths.in_app_data() is True
    assert app_paths.data_path("build", "x.json") == tmp_path / "build" / "x.json"
    assert app_paths.data_path() == tmp_path
    monkeypatch.setenv("AVATAR_DATA_DIR", "~/x")
    assert app_paths.data_root() == Path.home() / "x"  # (read on every call: a change is seen at once)
    monkeypatch.setenv("AVATAR_DATA_DIR", str(tmp_path / "other"))
    assert app_paths.data_root() == tmp_path / "other"


def test_every_writer_follows_the_data_root(tmp_path):
    data = tmp_path / "data"
    found = constants_under(tmp_path, data)
    assert found == {
        "catalogs": str(data / "catalogs"),
        "env_file": str(data / ".env.local"),
        "fetch_env_file": str(data / ".env.local"),
        "v2_motions": str(data / "user_motions" / "v2"),
        "usage_log": str(data / "build" / "motion_ai_usage.jsonl"),
        "usage_path": str(data / "build" / "motion_ai_usage.jsonl"),
        "generated": str(data / "build" / "generated"),
        "catalog_items": str(data / "build" / "catalog_items"),
        "scene": str(data / "build" / "catalog_scene"),
        "scene_default": str(data / "build" / "catalog_scene"),
        "sets": str(data / "sets"),
        "output": str(data / "output"),
        "item_drafts": str(data / "build" / "item_drafts"),
        "timing": str(data / "build" / "studio_timing.jsonl"),
        "item_preview": str(data / "build" / "item_motion_preview"),
    }


def test_without_the_variable_every_writer_stays_in_the_repository(tmp_path):
    found = constants_under(tmp_path)
    assert found == {
        "catalogs": str(ROOT / "catalogs"),
        "env_file": str(ROOT / ".env.local"),
        "fetch_env_file": str(ROOT / ".env.local"),
        "v2_motions": str(ROOT / "user_motions" / "v2"),
        "usage_log": str(ROOT / "build" / "motion_ai_usage.jsonl"),
        "usage_path": str(ROOT / "build" / "motion_ai_usage.jsonl"),
        "generated": str(ROOT / "build" / "generated"),
        "catalog_items": str(ROOT / "build" / "catalog_items"),
        "scene": str(ROOT / "build" / "catalog_scene"),
        "scene_default": str(ROOT / "build" / "catalog_scene"),
        "sets": str(ROOT / "sets"),
        "output": str(ROOT / "output"),
        "item_drafts": str(ROOT / "build" / "item_drafts"),
        "timing": str(ROOT / "build" / "studio_timing.jsonl"),
        "item_preview": str(ROOT / "build" / "item_motion_preview"),
    }


def test_an_existing_variable_wins_over_the_data_root(tmp_path):
    own = {name: str(tmp_path / "own" / leaf) for name, leaf in OWN_FOLDERS.items()}
    found = constants_under(tmp_path, tmp_path / "data", own)
    assert found["catalogs"] == own["AVATAR_CATALOGS_DIR"]
    assert found["v2_motions"] == own["AVATAR_USER_MOTIONS_DIR"] + "/v2"
    assert found["catalog_items"] == own["AVATAR_CATALOG_ITEMS_DIR"]
    assert found["usage_path"] == own["AVATAR_MOTION_AI_USAGE"]
    assert found["sets"] == own["AVATAR_SETS_DIR"]
    assert found["output"] == own["AVATAR_OUTPUT_DIR"]
    assert found["item_drafts"] == own["AVATAR_ITEM_DRAFTS_DIR"]
    assert found["timing"] == own["AVATAR_TIMING_LOG"]
    # what has no variable of its own follows the data folder
    assert found["env_file"] == str(tmp_path / "data" / ".env.local")
    assert found["generated"] == str(tmp_path / "data" / "build" / "generated")


def legacy_repository(tmp_path, monkeypatch):
    """A repository of the test's own with the work of before versions (catalog/rigged): ROOT, SEED and FIXTURE in it."""
    root = tmp_path / "repo"
    fixture = root / "tests" / "fixtures" / "catalog"
    fixture.mkdir(parents=True)
    (fixture / "catalog.json").write_text(json.dumps({"version": "0.52.5", "slots": {}, "tabs": []}))
    (fixture / "viewer-data.js").write_text("window.AVATAR_CATALOG = {};")
    (root / "catalog" / "rigged").mkdir(parents=True)
    (root / "catalog" / "rigged" / "x").write_text("rigged")
    monkeypatch.setattr(catalog_store, "ROOT", root)
    monkeypatch.setattr(catalog_store, "SEED", root / "catalog")
    monkeypatch.setattr(catalog_store, "FIXTURE", fixture)
    monkeypatch.delenv("AVATAR_CATALOG_DIR", raising=False)
    monkeypatch.delenv("AVATAR_CATALOGS_DIR", raising=False)
    return root


def test_no_legacy_move_with_a_data_root(monkeypatch, tmp_path):
    root = legacy_repository(tmp_path, monkeypatch)
    data = tmp_path / "data"
    monkeypatch.setenv("AVATAR_DATA_DIR", str(data))
    assert catalog_store.migrate_legacy() is None
    assert not data.exists() and not (root / "catalogs").exists()
    assert (root / "catalog" / "rigged" / "x").read_text() == "rigged"  # (left where it was)
    # the same repository without the variable does move it: the guard above is what kept it
    monkeypatch.delenv("AVATAR_DATA_DIR")
    assert catalog_store.migrate_legacy() == "0.52.5"
    assert (root / "catalogs" / "0.52.5" / "rigged" / "x").read_text() == "rigged"


def test_a_job_and_its_workers_end_with_the_server_that_started_them(tmp_path):
    job = tmp_path / "job.py"
    job.write_text(f"""
import multiprocessing, sys, time
sys.path.insert(0, {str(ROOT / "pipeline")!r})
import app_paths
if __name__ == "__main__":
    app_paths.leave_with_parent(0.1)
    worker = multiprocessing.Process(target=time.sleep, args=(60,)); worker.start()
    print(worker.pid, flush=True)
    time.sleep(60)
""")
    server = subprocess.Popen([sys.executable, "-c", f"import subprocess, sys, time; p = subprocess.Popen([sys.executable, {str(job)!r}]); print(p.pid, flush=True); time.sleep(60)"],
                              stdout=subprocess.PIPE, text=True)
    pids = [int(server.stdout.readline()), int(server.stdout.readline())]
    server.kill(); server.wait()

    def alive(pid):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        return True
    end = time.time() + 10
    while any(map(alive, pids)) and time.time() < end:
        time.sleep(0.1)
    assert not any(map(alive, pids))
