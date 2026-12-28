#!/usr/bin/env bash
# Structural validation of the latest canonical build + full unit test suite.
source "$(dirname "$0")/p3/_env.sh"
"$PY" -m scripts.p3.pipeline validate "$@"
