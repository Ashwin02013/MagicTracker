#!/usr/bin/env sh
# Python tests (dependencies: pip install -r desktop/requirements.txt) + web tests.
set -e
cd "$(dirname "$0")/../desktop" && python3 -m unittest discover -s tests -t .
cd ../mobile && { [ -d node_modules ] || npm install --no-audit --no-fund; } && npm test
