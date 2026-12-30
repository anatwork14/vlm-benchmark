#!/usr/bin/env bash
# Run by the OWNER of a project, on their own data, from a checkout of feat/p3-dataset-foundation:
#   bash scripts/p3/p37_owner_run.sh PROJECT REVISION "populations covered" IMAGE_DIR [IMAGE_DIR...]
# Set EXCLUDED="what was left out" if anything is left out (the result is then recorded as PARTIAL).
# Writes hashes and match decisions only to private/p3/p3_7/owner_results/. Never commit those files.
set -euo pipefail
[ $# -ge 4 ] || { sed -n 2,6p "$0"; exit 2; }
cd "$(dirname "$0")/../.."
project=$1 revision=$2 included=$3; shift 3
case " BIND-Natural BIND-v14-eval SCOPE STARLIGHT-Bench STARLIGHT-TEMPO STARLIGHT-confirm ORBIT " in
  *" $project "*) ;; *) echo "unknown project: $project"; exit 2;;
esac
pkg=private/p3/p3_7/owner_package out=private/p3/p3_7/owner_results
images=() ; for d in "$@"; do [ -d "$d" ] || { echo "not a directory: $d"; exit 2; }; images+=(--images "$d"); done
extra=() ; [ -n "${EXCLUDED:-}" ] && extra=(--excluded "$EXCLUDED")
mkdir -p "$out"
export P3_ROOT="$PWD/private/p3"
.venv-p3/bin/python -m scripts.p3.screen owner --project "$project" --candidates "$pkg" --ids "$pkg/candidate_ids.txt" \
  "${images[@]}" --revision "$revision" --included "$included" "${extra[@]}" --out "$out/$project.screen.jsonl"
.venv-p3/bin/python -m scripts.p3.exclusions export --project "$project" "${images[@]}" \
  --revision "$revision" --included "$included" "${extra[@]}" --out "$out/$project.jsonl"
echo "--- send these digests to the dataset team in your own message (this is your receipt):"
sha256sum "$out/$project.screen.manifest.json" "$out/$project.manifest.json"
