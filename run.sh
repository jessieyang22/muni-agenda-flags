#!/usr/bin/env bash
# Full run: fetch (cached in data/raw/), classify, ratios, charts, report. First fetch takes about 40 minutes.
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
$PY -m pytest -q tests
$PY src/pipeline.py "$($PY src/sample_labels.py | grep -m1 labels_v2 | sed 's/.*= //')"
echo "Open results/watchlist.html"
