#!/usr/bin/env bash
# Acquire (resumable, checksum-verified) + standardize. Safe to rerun. Blocked sources are recorded, not fatal.
source "$(dirname "$0")/p3/_env.sh"
"$PY" -m scripts.p3.pipeline prepare "$@"
