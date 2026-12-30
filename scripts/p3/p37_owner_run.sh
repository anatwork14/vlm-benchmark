#!/usr/bin/env bash
# Run by the OWNER of a project, on their own data, from a checkout of feat/p3-dataset-foundation:
#   bash scripts/p3/p37_owner_run.sh PROJECT REVISION "populations covered" IMAGE_DIR [IMAGE_DIR...]
# Set EXCLUDED="what was left out" if anything is left out (the result is then recorded as PARTIAL).
# Optional: SOURCE_IDS=file FAMILY_IDS=file (one identifier per line; only their hashes are exported).
# Sealed material is refused unless the OWNER has authorised it: OWNER_AUTHORIZES_SEALED="who, when, where recorded".
# Only one screen runs at a time on this machine (lock /tmp/p3_heavy.lock).
# Writes hashes and match decisions only to private/p3/p3_7/owner_results/. Never commit those files.
set -euo pipefail
[ $# -ge 4 ] || { sed -n 2,6p "$0"; exit 2; }
cd "$(dirname "$0")/../.."
project=$1 revision=$2 included=$3; shift 3
case " BIND-Natural BIND-v14-eval SCOPE STARLIGHT-Bench STARLIGHT-TEMPO STARLIGHT-confirm ORBIT " in
  *" $project "*) ;; *) echo "unknown project: $project"; exit 2;;
esac
pkg=private/p3/p3_7/owner_package out=private/p3/p3_7/owner_results
sealed=(../trustworthy-vlm/runs/starlight-tritask-confirm ../data/bind_v14_pilot_eval_sealed ../data/BIND-Natural-v1/raw_private)
images=() ; for d in "$@"; do
  [ -d "$d" ] || { echo "not a directory: $d"; exit 2; }
  real=$(realpath "$d")
  for x in "${sealed[@]}"; do
    s=$(realpath -m "$x")
    case "$real/" in "$s"/*) hit=1 ;; *) case "$s/" in "$real"/*) hit=1 ;; *) hit= ;; esac ;; esac
    [ -z "$hit" ] || [ -n "${OWNER_AUTHORIZES_SEALED:-}" ] || { echo "refused: $d is or contains sealed material ($x)"; exit 3; }
  done
  images+=(--images "$d")
done
extra=() ; [ -n "${EXCLUDED:-}" ] && extra=(--excluded "$EXCLUDED")
[ -n "${OWNER_AUTHORIZES_SEALED:-}" ] && included="$included [sealed access authorised: $OWNER_AUTHORIZES_SEALED]"
ids=() ; [ -n "${SOURCE_IDS:-}" ] && ids+=(--source-ids "$SOURCE_IDS"); [ -n "${FAMILY_IDS:-}" ] && ids+=(--family-ids "$FAMILY_IDS")
exec 9>/tmp/p3_heavy.lock ; flock 9
mkdir -p "$out"
export P3_ROOT="$PWD/private/p3"
.venv-p3/bin/python -m scripts.p3.screen owner --project "$project" --candidates "$pkg" --ids "$pkg/candidate_ids.txt" \
  "${images[@]}" --revision "$revision" --included "$included" "${extra[@]}" --out "$out/$project.screen.jsonl"
.venv-p3/bin/python -m scripts.p3.exclusions export --project "$project" "${images[@]}" \
  --revision "$revision" --included "$included" "${extra[@]}" "${ids[@]}" --out "$out/$project.jsonl"
echo "--- send these digests to the dataset team in your own message (this is your receipt):"
sha256sum "$out/$project.screen.manifest.json" "$out/$project.manifest.json"
