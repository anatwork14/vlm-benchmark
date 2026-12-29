"""Second independent run; compares deterministic content inventories, isolation results and pilot manifests.

    python -m scripts.p3.determinism [--cleanup]
Exit 0 only if every compared file is identical. Operational files (logs, acquisition status, timing) and
the free-text reports derived from these files are not compared."""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

from . import build as B, overlap, pilot, run_isolation, screen
from .common import read_json, read_jsonl, sha256_bytes, sub, write_json
from .pipeline import SOURCES, latest


SAMPLE = 120  # candidates screened again from scratch (a full re-screen takes hours)


def rescreen(base: Path, iso: Path) -> dict:
    rows = sorted(read_jsonl(iso / f"{overlap.VERSION}.jsonl"), key=lambda r: sha256_bytes(r["canonical_document_id"].encode()))
    rows = rows[:SAMPLE]
    out = sub("cache") / f"determinism-screen-{base.name}.jsonl"
    for p in (out, out.with_suffix(".config.json")):
        p.unlink(missing_ok=True)
    ids = {r["canonical_document_id"] for r in rows}
    screen.run(pilot.reference_images()[0], screen._candidates(base, ids), out)
    again = {r["canonical_document_id"]: r for r in read_jsonl(out)}
    diff = sorted(r["canonical_document_id"] for r in rows if again.get(r["canonical_document_id"]) != r)
    return {"files": len(rows), "differing": diff}


def differing(a: Path, b: Path, skip: str = "\0") -> tuple[int, list[str]]:
    """(files compared, names that differ or exist on one side only)."""
    names = {p.name for d in (a, b) for p in d.iterdir() if p.is_file() and not p.name.startswith(skip)}
    h = lambda p: sha256_bytes(p.read_bytes()) if p.is_file() else None
    return len(names), sorted(n for n in names if h(a / n) != h(b / n))


def derived(base: Path) -> dict:
    """Rerun isolation and the pilot on the same build and compare with what the pipeline wrote."""
    iso = sub("isolation") / base.name
    pil = sub("reports").parent / "pilot" / f"v0.1-{base.name}"
    out = {}
    if not (iso / "lineage_overlay.json").exists():
        return out
    if (iso / f"{overlap.VERSION}.jsonl").exists():
        out["screen_sample"] = rescreen(base, iso)
    rerun = sub("cache") / f"determinism-{base.name}"
    shutil.rmtree(rerun, ignore_errors=True)
    run_isolation.run(base, out=rerun / "isolation")
    n, diff = differing(iso, rerun / "isolation", skip=overlap.VERSION)
    out["isolation"] = {"files": n, "differing": diff}
    if (pil / "summary.json").exists():
        (rerun / "pilot").mkdir(parents=True)
        pilot.build_pilot(base, iso, rerun / "pilot")
        n, diff = differing(pil, rerun / "pilot")
        out["pilot"] = {"files": n, "differing": diff}
    if not any(v["differing"] for v in out.values()):
        shutil.rmtree(rerun)
    return out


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
    rep["derived"] = derived(base)
    changed = [f"{k}/{n}" for k, v in rep["derived"].items() for n in v["differing"]]
    write_json(sub("reports") / f"determinism_{base.name}.json", rep)
    print({k: rep[k] for k in ("files", "identical", "n_differing")},
          {k: (v["files"], v["differing"]) for k, v in rep["derived"].items()})
    if a.cleanup and not diff:
        shutil.rmtree(out)
    return 0 if not diff and not changed else 1


if __name__ == "__main__":
    raise SystemExit(main())
