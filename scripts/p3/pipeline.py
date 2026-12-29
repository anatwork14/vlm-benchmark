"""Orchestration for scripts/p3_*.sh. Resumable and idempotent; failures are recorded, not fatal."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from . import acquire, build as B, run_isolation
from .common import p3_root, read_json, sub, write_json
from .validate import validate_build

SOURCES = Path("data/p3/acquisition_sources.json")


BUILD_CODE = ("build.py", "common.py", "counts.py", "isolation.py", "qa.py", "schema.py", "splits.py", "stats.py")


def build_id(pins: dict) -> str:
    """Source pins plus the transformation code, so a code change never reuses an old build."""
    code = Path(__file__).parent
    h = hashlib.sha256(json.dumps(pins, sort_keys=True).encode())
    for f in [code / n for n in BUILD_CODE] + sorted(code.glob("adapters/*.py")):
        h.update(f.read_bytes())
    h.update(B.DECISIONS.read_bytes() if B.DECISIONS.exists() else b"")
    return "p3-" + h.hexdigest()[:10]


def acquire_all(only: list[str] | None = None) -> dict:
    cfg = read_json(SOURCES)
    status = {}
    for s in cfg["sources"]:
        if only and s["adapter"] not in only:
            continue
        key = s["adapter"]
        if s.get("blocked"):
            status[key] = {"state": "BLOCKED", "reason": s["blocked"]}
            continue
        try:
            plan_name = f"plan_{s['repo'].replace('/', '__')}_{s['revision'][:12]}.json"
            plan_path = sub("manifests") / plan_name
            if not plan_path.exists():
                plan = acquire.build_hf_plan(s["repo"], s["revision"], include_re=s.get("include_re"))
                if plan["revision"] != s["revision"]:
                    raise RuntimeError("revision pin mismatch")
                write_json(plan_path, plan, exist_ok=False)
            rc = acquire.run_fetch(plan_path, allow_large=s.get("allow_large", False), workers=s.get("workers", 8))
            status[key] = {"state": "ACQUIRED" if rc == 0 else "FAILED", "rc": rc, "revision": s["revision"]}
        except Exception as e:  # noqa: BLE001 - record and continue with independent sources
            status[key] = {"state": "ERROR", "error": f"{type(e).__name__}: {e}"}
    write_json(sub("manifests") / "acquisition_status.json", status)
    return status


def cmd_prepare(a) -> int:
    status = acquire_all(a.only)
    cfg = read_json(SOURCES)
    ready = [(s["adapter"], sub("raw") / s["repo"].replace("/", "__") / s["revision"], s["revision"])
             for s in cfg["sources"] if status.get(s["adapter"], {}).get("state") == "ACQUIRED"]
    if not ready:
        print("no acquired sources; nothing to build"); return 1
    bid = build_id({n: rev for n, _, rev in ready})
    out = sub("canonical") / bid
    if out.exists() and (out / "content_inventory.json").exists():
        print("build exists, skipping:", bid)
    else:
        set_aside_partial(out)
        r = B.build([(n, root) for n, root, _ in ready], out, limit=a.limit)
        print("built", bid, r["documents"], r["tree_sha256"])
    (sub("canonical") / "LATEST").write_text(bid + "\n")
    return source_outcome(status)


def source_outcome(status: dict) -> int:
    """Declared blocks are reported and skipped; an acquisition that should have worked and did not is a failure."""
    for k, v in sorted(status.items()):
        if v["state"] != "ACQUIRED":
            print(f"source {k}: {v['state']} - {v.get('reason') or v.get('error') or v.get('rc')}")
    return 1 if any(v["state"] not in ("ACQUIRED", "BLOCKED") for v in status.values()) else 0


def set_aside_partial(out: Path) -> Path | None:
    """An interrupted build has no content inventory. Rename it (never delete) so it can rerun."""
    if not out.exists() or (out / "content_inventory.json").exists():
        return None
    n = 1
    while (dest := out.with_name(f"{out.name}.partial-{n}")).exists():
        n += 1
    out.rename(dest)
    print("set aside interrupted build:", dest.name)
    return dest


def latest() -> Path:
    p = sub("canonical") / "LATEST"
    if not p.exists():
        raise SystemExit("no canonical build; run p3_prepare.sh")
    return sub("canonical") / p.read_text().strip()


def cmd_validate(a) -> int:
    b = latest()
    iso = sub("isolation") / b.name
    res = validate_build(b, isolation_dir=iso if iso.exists() else None, require_isolation=iso.exists())
    write_json(sub("reports") / f"validation_{b.name}.json", res)
    print(json.dumps({k: res[k] for k in ("documents", "error_codes", "outcomes")}, ensure_ascii=False))
    rc = 1 if res["errors"] else 0
    if not a.skip_tests:
        t = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests"], check=False)
        rc = rc or t.returncode
    return rc


def cmd_isolation(a) -> int:
    return run_isolation.main([str(latest())])


def cmd_report(a) -> int:
    from . import accounting, conservation, report
    cons = sub("reports") / "conservation.json"
    if not cons.exists():
        conservation.main(["--raw", str(sub("raw")), "--out", str(cons)])
    rc = report.main([str(latest())])
    cfg = read_json(SOURCES)
    prev = sub("canonical") / cfg.get("previous_build", "")
    args = [str(latest())]
    if cfg.get("previous_build") and (sub("isolation") / prev.name / "lineage_overlay.json").exists():
        args += ["--previous", str(prev)]
    return rc or accounting.main(args)


def main(argv=None):
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("prepare"); p.add_argument("--only", nargs="*"); p.add_argument("--limit", type=int)
    v = sp.add_parser("validate"); v.add_argument("--skip-tests", action="store_true")
    sp.add_parser("isolation"); sp.add_parser("report")
    a = ap.parse_args(argv)
    return {"prepare": cmd_prepare, "validate": cmd_validate, "isolation": cmd_isolation, "report": cmd_report}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
