#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
command -v curl >/dev/null
py="${PYTHON:-python3}"
"$py" -c 'import sys; assert sys.version_info >= (3,11), "Use Python 3.11+"'
if [ ! -x .venv-data/bin/python ]; then "$py" -m venv .venv-data; fi
py=.venv-data/bin/python
"$py" -m pip install --disable-pip-version-check -q -e '.[prepare]'
"$py" -m scripts.prepare
