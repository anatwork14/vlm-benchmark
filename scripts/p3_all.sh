#!/usr/bin/env bash
# prepare -> validate -> isolation -> report. Resumes safely; never overwrites private artifacts;
# continues past blocked sources; never authorizes inference. Exit 0 = pipeline ran; readiness is in the report.
HERE="$(dirname "$0")"
rc=0
bash "$HERE/p3_prepare.sh" "$@" || { echo "prepare reported failures (continuing)"; rc=1; }
bash "$HERE/p3_validate.sh" || { echo "validate reported errors"; rc=1; }
bash "$HERE/p3_isolation.sh" || [ $? -eq 2 ] || { echo "isolation failed"; rc=1; }
bash "$HERE/p3_report.sh" || { echo "report failed"; rc=1; }
( source "$HERE/p3/_env.sh"
  "$PY" -m scripts.p3.dupval "$P3_ROOT/canonical/$(cat "$P3_ROOT/canonical/LATEST")" && "$PY" -m scripts.p3.determinism --cleanup
) || { echo "duplicate validation or determinism failed"; rc=1; }
echo "INFERENCE_AUTHORIZED=false (never set by P3)"
exit $rc
