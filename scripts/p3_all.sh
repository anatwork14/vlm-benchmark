#!/usr/bin/env bash
# prepare -> validate -> isolation -> overlap screen -> isolation (with screen holds) -> validate -> report -> pilot
# -> duplicate validation -> determinism. The screen resumes from earlier results for the same detector and references.
# Declared blocked sources are reported and skipped. Every step runs; failures stay visible in the summary.
# Never overwrites canonical builds, never authorizes inference.
# Exit 0 = every step ran cleanly (release still NOT authorized); 1 = a required step failed.
source "$(dirname "$0")/p3/_env.sh"
set +e
HERE="$ROOT/scripts"
rc=0
summary=()
RECEIPT="$P3_ROOT/reports/p3_all_receipt.tsv"
avail=$(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo)
printf 'start\t%s\tcommit\t%s\tmem_available_mb\t%s\tdisk_free_gb\t%s\n' "$(date -Is)" "$(git -C "$ROOT" rev-parse --short HEAD)" \
  "$avail" "$(df -BG --output=avail "$ROOT" | tail -1 | tr -dc 0-9)" > "$RECEIPT"
printf 'step\texit\tpeak_rss_kb_largest_process\tseconds\n' >> "$RECEIPT"
if [ "$avail" -lt "${P3_MIN_MEM_MB:-3000}" ]; then
  echo "need ${P3_MIN_MEM_MB:-3000} MB available memory, have $avail MB; not starting"; exit 1
fi
step() {  # name, accepted-exit-codes, command...
  local name=$1 ok=$2; shift 2
  /usr/bin/time -q -a -o "$RECEIPT" -f "$name\t%x\t%M\t%e" "$@"; local code=$?
  if [[ " $ok " == *" $code "* ]]; then summary+=("$name: ok (exit $code)"); else summary+=("$name: FAILED (exit $code)"); rc=1; fi
}
latest() { echo "$P3_ROOT/canonical/$(cat "$P3_ROOT/canonical/LATEST")"; }
step prepare     "0"   bash "$HERE/p3_prepare.sh" "$@"
step validate    "0"   bash "$HERE/p3_validate.sh"
step isolation   "0 2" bash "$HERE/p3_isolation.sh"      # 2 = HOLD, expected while references are incomplete
step screen      "0"   "$PY" -m scripts.p3.screen population "$(latest)"
step isolation-screened "0 2" bash "$HERE/p3_isolation.sh"
step validate-overlay "0" bash "$HERE/p3_validate.sh" --skip-tests   # again, against this run's isolation output
step report      "0"   bash "$HERE/p3_report.sh"
step pilot       "0"   "$PY" -m scripts.p3.pilot "$(latest)"
step dupval      "0"   "$PY" -m scripts.p3.dupval "$(latest)"
step determinism "0"   "$PY" -m scripts.p3.determinism --cleanup
printf '%s\n' "--- p3_all summary ---" "${summary[@]}"
[ $rc -eq 0 ] || echo "RELEASE BLOCKED: a required step failed"
echo "release: NOT AUTHORIZED; INFERENCE_AUTHORIZED=false (never set by P3)"
printf '%s\n' "${summary[@]}" > "$P3_ROOT/reports/p3_all_summary.txt"
printf 'end\t%s\texit\t%s\n' "$(date -Is)" "$rc" >> "$RECEIPT"
exit $rc
