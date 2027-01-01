"""The moving pictures of 「요청 예시」 (catalog/examples.html), drawn by the 리깅 테스트 page itself on one avatar of the tests' catalog.

usage: .venv/bin/python tools/request_examples.py [name ...]     (none: all)
  catalog/examples/made.json  {selection, examples: {name: {request, record, fx?, back?}}}: what AI made of exactly that request
                              (record: motion_v2's), and 효과 조절's dials if it was turned (fx, as a version's);
                              back: the backdrop's colour, for what is white
  -> catalog/examples/<name>.webp
A new example: ask AI in the studio, put its request and record here as they are, and draw it.
"""
import base64
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "catalog" / "examples"
SIZE, EVERY = (300, 420), 2  # (every other frame: 15 a second)


def main(names):
    made = json.loads((OUT / "made.json").read_text())
    names = names or list(made["examples"])
    os.environ["AVATAR_CATALOG_DIR"] = str(ROOT / "tests" / "fixtures" / "catalog")  # (the same avatar whatever catalog this Mac has)
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["AVATAR_USER_MOTIONS_DIR"] = tmp  # (never the designer's own)
        sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "pipeline")]
        import studio_server
        httpd = studio_server.StudioHTTPServer(("127.0.0.1", 0), studio_server.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            done = subprocess.run(["node", str(ROOT / "tools" / "request_examples.js"), f"http://127.0.0.1:{httpd.server_address[1]}/rig_test/index.html",
                                   str(OUT / "made.json"), *names], capture_output=True, text=True, timeout=600)
        finally:
            httpd.shutdown()
            httpd.server_close()
    if done.returncode:
        raise SystemExit(done.stderr[-2000:])
    for name, pictures in json.loads(done.stdout).items():
        frames = [Image.open(io.BytesIO(base64.b64decode(p))).convert("RGB").resize(SIZE, Image.LANCZOS) for p in pictures[::EVERY]]
        path = OUT / f"{name}.webp"
        frames[0].save(path, save_all=True, append_images=frames[1:], duration=round(EVERY * 1000 / 30), loop=0, quality=80, method=6)
        print(f"{path.relative_to(ROOT)}  {len(frames)}장  {path.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main(sys.argv[1:])
