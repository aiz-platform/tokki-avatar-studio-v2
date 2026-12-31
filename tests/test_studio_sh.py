"""studio.sh: no acting model unless .env.local (ACTING_MODEL) or --model names one; one of .env.local's that cannot be had does
not stop the studio, one asked for by --model does. Run on a copy with a Python that only says what the server was given."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MODEL = "ACTING_MODEL=models/a.gguf\n"


@pytest.mark.parametrize("env, args, files, starts", [
    ("", [], [], "none"),
    (MODEL, [], ["model", "llama"], "model"),
    (MODEL, ["--no-model"], ["model", "llama"], "none"),
    (MODEL, [], ["llama"], "none"),                                    # (its file gone)
    (MODEL, [], ["model"], "none"),                                    # (no llama-server)
    (MODEL + "ACTING_ADAPTER=models/b.gguf\n", [], ["model", "llama"], "none"),  # (its adapter gone)
    ("", ["--model=models/a.gguf"], ["model", "llama"], "model"),
    ("", ["--model=models/a.gguf"], ["llama"], None),
    ("", ["--model=models/a.gguf"], ["model"], None),
])
def test_the_studio_starts_with_the_model_there_is(tmp_path, env, args, files, starts):
    shutil.copy(ROOT / "studio.sh", tmp_path / "studio.sh")
    (tmp_path / "run.sh").write_text("#!/bin/sh\necho SETUP\nexit 1\n")  # (an install that fails, as offline: the studio starts all the same)
    (tmp_path / "run.sh").chmod(0o755)
    python, llama = tmp_path / ".venv/bin/python", tmp_path / "llama-server"
    python.parent.mkdir(parents=True)
    # (its health checks answered yes: a server is taken as already up, none is started)
    python.write_text('#!/bin/sh\n[ "$1" = tools/studio_server.py ] && echo "SERVER ${ACTING_URL:-none}"\nexit 0\n')
    python.chmod(0o755)
    if "llama" in files:
        llama.write_text("#!/bin/sh\nexit 1\n")
        llama.chmod(0o755)
    if "model" in files:
        (tmp_path / "models").mkdir()
        (tmp_path / "models/a.gguf").write_bytes(b"0" * 1_000_001)
    (tmp_path / ".env.local").write_text(f"{env}LLAMA_SERVER={llama}\n")
    clean = {k: v for k, v in os.environ.items() if not k.startswith(("ACTING_", "WRITER_", "LLAMA_", "MODEL_PATH"))}
    out = subprocess.run([tmp_path / "studio.sh", *args], env=clean, capture_output=True, text=True, timeout=30)
    if starts is None:
        assert out.returncode != 0 and "SERVER" not in out.stdout, out
    else:
        assert "SETUP" in out.stdout and out.returncode == 0 and f"SERVER {'none' if starts == 'none' else 'http://127.0.0.1:8092'}" in out.stdout, out
