#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
if [ ! -x .venv-data/bin/python ]; then
  echo "Missing .venv-data. Run bash scripts/prepare.sh first." >&2
  exit 1
fi
.venv-data/bin/python -m scripts.finalize_p1_3 "$@"
