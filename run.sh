#!/usr/bin/env bash
# Install what the studio and the tools need: .venv (requirements.txt) and tools/node_modules. Nothing is done twice.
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

CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
if [[ ! -x "$CHROME" ]] || ! command -v node >/dev/null; then
  echo "[setup] Chrome or node not found: tools/node_modules (the checks and the tests drawing in a browser) is not installed"
elif [[ ! -d tools/node_modules/lottie-web || ! -d tools/node_modules/puppeteer-core ]]; then
  echo "[setup] installing node packages"
  (cd tools && npm install --silent)
fi
