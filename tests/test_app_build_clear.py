"""app/build.sh --clear: lists the earlier builds, deletes them only on y. Run on a copy with no python.lock (and no sign-in
settings: --no-login), so the
build stops right after that step."""
import platform
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
OLD = ["dist/Avatar Studio-1.dmg", "dist/Avatar Studio v2-2.dmg", "app/build/electron/x", "app/build/package/x"]
KEPT = ["dist/other.dmg", "app/build/cache/x", "app/build/dev-data/x"]

pytestmark = pytest.mark.skipif(platform.system() != "Darwin" or platform.machine() != "arm64", reason="Apple Silicon only")


@pytest.mark.parametrize("answer, deleted", [("y\n", True), ("n\n", False), ("\n", False), ("", False)])
def test_clear_deletes_only_when_told_to(tmp_path, answer, deleted):
    for rel in [*OLD, *KEPT, "app/node_modules/.bin/electron-builder"]:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("")
    (tmp_path / "app/node_modules/.bin/electron-builder").chmod(0o755)
    shutil.copy(ROOT / "app/build.sh", tmp_path / "app/build.sh")
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
    subprocess.run([*git, "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "t"], cwd=tmp_path, check=True)

    out = subprocess.run([tmp_path / "app/build.sh", "--clear", "--no-login"], cwd=tmp_path, input=answer, capture_output=True, text=True)

    assert out.returncode != 0
    assert all(name in out.stdout for name in ("Avatar Studio-1.dmg", "Avatar Studio v2-2.dmg", "build/electron", "build/package"))
    assert [(tmp_path / rel).exists() for rel in OLD] == [not deleted] * len(OLD)
    assert all((tmp_path / rel).exists() for rel in KEPT)
    assert ("== Python" in out.stdout) == deleted  # (the build goes on only after y)
