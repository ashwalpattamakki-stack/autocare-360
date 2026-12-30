#!/bin/bash
# Packs the API, library and website into deploy/app.zip for Lambda.
# Build the website first: cd frontend && npm install && npm run build
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf deploy/build deploy/app.zip
python3 -m pip install -q -r backend/requirements-aws.txt --target deploy/build \
  --platform manylinux2014_x86_64 --platform manylinux_2_28_x86_64 --python-version 3.13 --only-binary=:all:
cp -r autocare-utils/src/autocare_utils backend/app deploy/build/
cp -r frontend/out deploy/build/site
rm -rf deploy/build/app/demo.py
find deploy/build -name __pycache__ -prune -exec rm -rf {} +
(cd deploy/build && python3 -m zipfile -c ../app.zip .)
rm -rf deploy/build
