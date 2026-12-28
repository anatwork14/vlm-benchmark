#!/usr/bin/env bash
# Aggregate reports (private full + sanitized aggregate) and review UI.
source "$(dirname "$0")/p3/_env.sh"
"$PY" -m scripts.p3.pipeline report "$@"
