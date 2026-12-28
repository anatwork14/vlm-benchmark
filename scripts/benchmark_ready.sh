#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."

if [ ! -x .venv-data/bin/python ]; then
  echo "Missing .venv-data. Run bash scripts/prepare.sh first." >&2
  exit 1
fi

echo "[1/4] Verifying P1.3 canonical MMDocBench images (reusing cache)..."
if [ ! -f private/p1/p1-3-v1/mmdoc_canonical_827.jsonl ]; then
  .venv-data/bin/python -m scripts.finalize_p1_3
fi

echo "[2/4] Building P1.4 datasets, region OCR crops, global 498-image audit, and review UI..."
.venv-data/bin/python -m scripts.build_p1_4

echo "[3/4] Verifying P1.4 determinism..."
.venv-data/bin/python -m scripts.build_p1_4 --check-deterministic > /dev/null

echo "[4/4] Running full unit + end-to-end integration test suite..."
.venv-data/bin/python -m unittest discover -s tests -v

echo "Done. See private/p1/p1-4-v1/readiness_report.json and private/p1/p1-4-v1/review_ui/index.html"

# This is an engineering check, never a data release.
args=()
if [[ -n "${STARLIGHT_IMAGES:-}" ]]; then args+=(--starlight "$STARLIGHT_IMAGES"); fi
if [[ -n "${BIND_IMAGES:-}" ]]; then args+=(--bind "$BIND_IMAGES"); fi
.venv-data/bin/python -m scripts.isolation "${args[@]}"
