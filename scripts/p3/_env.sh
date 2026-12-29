# Sourced by p3_*.sh. Creates/uses .venv-p3; never authorizes inference.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"
export P3_ROOT="${P3_ROOT:-$ROOT/private/p3}"
export PROJECTS_ROOT="${PROJECTS_ROOT:-$(dirname "$ROOT")}"
export INFERENCE_AUTHORIZED=false
PYTHON_BIN="${PYTHON:-python3}"
if [ ! -x "$ROOT/.venv-p3/bin/python" ]; then
  "$PYTHON_BIN" -m venv "$ROOT/.venv-p3"
  "$ROOT/.venv-p3/bin/python" -m pip install -q -e "$ROOT" pyarrow pytest opencv-python-headless==5.1.0.95 faiss-cpu==1.16.1
fi
PY="$ROOT/.venv-p3/bin/python"
for d in cache raw inventory canonical annotations quarantine isolation review manifests reports; do
  mkdir -p "$P3_ROOT/$d"
done
chmod 700 "$P3_ROOT"
