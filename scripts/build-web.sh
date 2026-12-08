#!/usr/bin/env sh
# Rebuilds the iPhone web app into desktop/airtrack/web (needs Node.js 18+).
set -e
cd "$(dirname "$0")/../mobile"
npm install --no-audit --no-fund
npm run build
echo "Web app rebuilt into desktop/airtrack/web"
