"""Second independent standardization run; compares deterministic content inventories.

    python -m scripts.p3.determinism [--cleanup]
Exit 0 only if the rerun's per-file SHA-256 inventory is identical to the latest build's."""
from __future__ import annotations

import argparse
import shutil
import sys

from . import build as B
from .common import read_json, sub, write_json
from .pipeline import SOURCES, latest


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--cleanup", action="store_true", help="delete the rerun directory afterwards")
    a = ap.parse_args(argv)
    base = latest()
    cfg = read_json(SOURCES)
    ads = [(s["adapter"], sub("raw") / s["repo"].replace("/", "__") / s["revision"])
           for s in cfg["sources"] if not s.get("blocked") and (sub("raw") / s["repo"].replace("/", "__") / s["revision"]).exists()]
    out = sub("canonical") / (base.name + "-rerun")
    if out.exists():
        shutil.rmtree(out)
    r = B.build(ads, out)
    inv_a = read_json(base / "content_inventory.json")["files"]
    inv_b = read_json(out / "content_inventory.json")["files"]
    diff = sorted(k for k in set(inv_a) | set(inv_b) if inv_a.get(k) != inv_b.get(k))
    rep = {"base": base.name, "rerun": out.name, "files": len(inv_a), "tree_sha256_base": read_json(base / "content_inventory.json")["tree_sha256"],
           "tree_sha256_rerun": r["tree_sha256"], "identical": not diff, "differing_files": diff[:20], "n_differing": len(diff)}
    write_json(sub("reports") / f"determinism_{base.name}.json", rep)
    print({k: rep[k] for k in ("files", "identical", "n_differing")})
    if a.cleanup and not diff:
        shutil.rmtree(out)
    return 0 if not diff else 1


if __name__ == "__main__":
    raise SystemExit(main())
