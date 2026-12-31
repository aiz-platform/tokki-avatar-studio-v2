#!/usr/bin/env bash
# Install what the studio and the tools need: .venv (requirements.txt), tools/node_modules and tools/chrome. Nothing is done twice.
#
#   ./run.sh
set -euo pipefail
cd "$(dirname "$0")"

PY=.venv/bin/python
if [[ ! -x "$PY" ]]; then
  echo "[setup] creating .venv"
  python3 -m venv .venv
fi
if ! "$PY" -c "import numpy, scipy, cv2, PIL, resvg_py, rlottie_python, svgpathtools, pathops, anthropic" 2>/dev/null; then
  echo "[setup] installing Python packages"
  .venv/bin/pip install -q -r requirements.txt
fi

# the Chrome the checks and the tests draw in, apart from the Mac's own (tools/chrome_path.js); raised by hand, the pictures compared again
CHROME=159.0.8154.112
if ! command -v node >/dev/null; then
  echo "[setup] node not found: tools/node_modules and tools/chrome (the checks and the tests drawing in a browser) are not installed"
else
  if [[ ! -d tools/node_modules/lottie-web || ! -d tools/node_modules/puppeteer-core ]]; then
    echo "[setup] installing node packages"
    (cd tools && npm install --silent)
  fi
  if [[ "$(readlink tools/chrome/current || true)" != *"-$CHROME/"* || ! -x tools/chrome/current/chrome-headless-shell ]]; then
    echo "[setup] installing the tools' Chrome $CHROME"
    got=$(tools/node_modules/.bin/browsers install "chrome-headless-shell@$CHROME" --path "$PWD/tools/chrome" --format "{{path}}")
    ln -sfn "$(dirname "${got#"$PWD/tools/chrome/"}")" tools/chrome/current
  fi
fi
