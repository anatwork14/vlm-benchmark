"""Screen candidate images against reference images with the v2 overlap detector. Resumable.

Benchmark side (all candidate-role records against the authorized local references):
    python -m scripts.p3.screen population <canonical-build> [--limit N]
Owner side (exporter protocol v2; an owner runs this on their own, possibly sealed, data):
    python -m scripts.p3.screen owner --project SCOPE --candidates <canonical-build> --ids ids.txt \
        --images DIR [--images DIR2] --revision REV --included "..." [--excluded "..."] --out SCOPE.screen.jsonl

Only ids, decision classes and alignment numbers are written: no pixels, paths or names of reference images
(a reference is identified by the SHA-256 of its file). An owner result covers only what was included."""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from multiprocessing import get_context
from pathlib import Path

from . import overlap
from .common import canonical_json, read_json, read_jsonl, sha256_bytes, sub, write_json
from .isolation import IMG_EXT

_INDEX = None
_T: dict = {}
KEEP = 5  # hits stored per candidate


def _one(job):
    cid, path = job
    try:
        raw = Path(path).read_bytes()
        fp = overlap.image_fingerprint(raw)
        res = _INDEX.screen(raw, file_sha=fp["file_sha256"], pixel_sha=fp["pixel_sha256"])
    except OSError:
        return {"canonical_document_id": cid, "status": "insufficient_evidence", "reason": "unreadable", "hits": []}
    status, hits = overlap.decide(res, _T)
    return {"canonical_document_id": cid, "status": status, "n_hits": len(hits),
            "hits": [{"reference_sha256": _INDEX.file_sha[h["index"]], "decision": h["decision"], "exact": h["exact"],
                      "metrics": h["metrics"]} for h in hits[:KEEP]]}


def run(index_paths: list[str], jobs: list[tuple[str, str]], out: Path, workers: int = 4) -> dict:
    """Append one row per candidate to ``out``; rows already there (same detector config) are kept."""
    global _INDEX, _T
    _T = overlap.load_thresholds()
    config = sha256_bytes(canonical_json({"version": overlap.VERSION, "t": _T,
                                          "code": sha256_bytes(Path(overlap.__file__).read_bytes())}).encode())
    _INDEX = overlap.Index(index_paths, workers=workers)
    head = {"config": config, "references_sha256": sha256_bytes("\n".join(sorted(_INDEX.file_sha)).encode())}
    meta = out.with_suffix(".config.json")
    if out.exists() and (not meta.exists() or read_json(meta) != head):
        raise SystemExit(f"{out} was produced by another detector config or reference set; choose a new file")
    out.parent.mkdir(parents=True, exist_ok=True)
    write_json(meta, head)
    done = {r["canonical_document_id"] for r in read_jsonl(out)} if out.exists() else set()
    todo = [j for j in jobs if j[0] not in done]
    print("references", len(_INDEX.paths), "candidates", len(jobs), "to screen", len(todo), flush=True)
    with get_context("fork").Pool(workers) as pool, out.open("a") as f:
        for n, row in enumerate(pool.imap_unordered(_one, todo, chunksize=2), 1):
            f.write(json.dumps(row, sort_keys=True) + "\n")
            f.flush()
            if n % 500 == 0:
                print("screened", n, flush=True)
    rows = read_jsonl(out)
    return {"detector": overlap.VERSION, **head, "screened": len(rows), "references": len(_INDEX.paths),
            "unreadable_references": len(_INDEX.unreadable), "status": dict(Counter(r["status"] for r in rows))}


def _candidates(build: Path, ids: set[str] | None) -> list[tuple[str, str]]:
    return sorted((d["canonical_document_id"], str(build / d["image_path"]))
                  for d in read_jsonl(build / "documents.jsonl") if ids is None or d["canonical_document_id"] in ids)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("population")
    p.add_argument("build", type=Path)
    p.add_argument("--limit", type=int)
    p.add_argument("--eligible", action="store_true", help="only records with task annotations (run these first)")
    o = sp.add_parser("owner")
    o.add_argument("--project", required=True)
    o.add_argument("--candidates", type=Path, required=True)
    o.add_argument("--ids", type=Path, required=True)
    o.add_argument("--images", type=Path, action="append", required=True)
    o.add_argument("--revision", required=True)
    o.add_argument("--included", action="append", required=True)
    o.add_argument("--excluded", action="append", default=[])
    o.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "owner":
        ids = {x.strip() for x in a.ids.read_text().splitlines() if x.strip()}
        refs = sorted(str(p) for d in a.images for p in d.rglob("*")
                      if p.is_file() and not p.is_symlink() and p.suffix.lower() in IMG_EXT)
        jobs = _candidates(a.candidates, ids)
        summary = run(refs, jobs, a.out)
        write_json(a.out.with_suffix(".manifest.json"), {
            "protocol": "owner-screen-v2", "project": a.project, "reference_revision": a.revision,
            "included_populations": a.included, "excluded_populations": a.excluded,
            "owner_declares_complete": not a.excluded, "reference_files": len(refs),
            "candidate_list_sha256": sha256_bytes("\n".join(sorted(ids)).encode()), "candidates_requested": len(ids),
            "results_sha256": sha256_bytes(a.out.read_bytes()), **summary})
        print(summary)
        return 0
    from .pilot import reference_images
    overlay = read_json(sub("isolation") / a.build.name / "lineage_overlay.json")
    ids = {c for c, x in overlay.items() if x["role"] == "evaluation_candidate"}
    if a.eligible:
        from .pilot import eligibility, load
        docs, _, ann = load(a.build, sub("isolation") / a.build.name)
        ids = {d["canonical_document_id"] for d in docs if eligibility(d, overlay[d["canonical_document_id"]], ann)}
    jobs = _candidates(a.build, ids)[:a.limit]
    refs, labels = reference_images()
    out = sub("isolation") / a.build.name / f"{overlap.VERSION}.jsonl"
    summary = run(refs, jobs, out)
    by_sha = {sha256_bytes(Path(p).read_bytes()): labels[p] for p in refs}
    write_json(out.with_suffix(".summary.json"), {
        **summary, "candidates": len(ids), "references_by_label": dict(Counter(labels.values())),
        "status_by_reference": dict(Counter(f"{by_sha[r['hits'][0]['reference_sha256']]}:{r['status']}"
                                            for r in read_jsonl(out) if r["hits"]))})
    print(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
