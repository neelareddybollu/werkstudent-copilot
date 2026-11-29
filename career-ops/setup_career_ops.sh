#!/usr/bin/env bash
# Installs career-ops (https://github.com/career-ops-hq/career-ops, MIT) into ./app
# and copies the example profile files in, without overwriting your own.
set -euo pipefail
cd "$(dirname "$0")"
VERSION="${CAREER_OPS_VERSION:-v1.40.0}"
if [ ! -d app ]; then
  git clone --depth 1 --branch "$VERSION" https://github.com/career-ops-hq/career-ops.git app \
    || git clone --depth 1 https://github.com/career-ops-hq/career-ops.git app
fi
mkdir -p app/config
copy_if_missing() { [ -e "$2" ] || cp "$1" "$2"; }
copy_if_missing templates/cv.example.md        app/cv.md
copy_if_missing templates/profile.example.yml  app/config/profile.yml
copy_if_missing templates/_profile.example.md  app/modes/_profile.md
copy_if_missing templates/_custom.example.md   app/modes/_custom.md
copy_if_missing templates/portals.example.yml  app/portals.yml
(cd app && npm install --omit=dev --no-audit --no-fund)
echo
echo "career-ops is ready in career-ops/app."
echo "1. Edit app/cv.md, app/config/profile.yml and app/modes/_profile.md with your own details."
echo "2. Check the setup:   cd career-ops/app && node doctor.mjs"
echo "3. Scan portals:      node scan.mjs --since 2"
echo "4. Evaluate a job:    open your AI CLI (e.g. claude) in career-ops/app and paste a job URL."
