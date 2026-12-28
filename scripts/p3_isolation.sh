#!/usr/bin/env bash
# Cross-project isolation audit. Exit 2 (HOLD) is the expected result until references are complete and adjudicated.
source "$(dirname "$0")/p3/_env.sh"
"$PY" -m scripts.p3.pipeline isolation "$@"
