"""Run the full P3 isolation audit for a canonical build.

Writes (under private/p3/isolation/<build_id>/): isolation_report.json (aggregate + hold lists),
lineage_overlay.json (per-doc lineage_status/role/group), overlap_matrix.json, reference_coverage.json.
Exit code 2 = HOLD (expected while any reference is missing/sealed/unresolved). Never grants clearance.
"""
from __future__ import annotations

import argparse
import os
from collections import Counter, defaultdict
from pathlib import Path

from . import isolation as iso
from .common import read_json, read_jsonl, sub, write_json
from .splits import assign_roles

CONFIG = Path("data/p3/reference_inventories.json")


def projects_root() -> Path:
    return Path(os.environ.get("PROJECTS_ROOT", Path.cwd().parent)).resolve()


def run(build: Path, *, config: Path = CONFIG, out: Path | None = None, opaque_files: dict | None = None,
        adjudicated: dict | None = None, source_policy: dict | None = None) -> dict:
    build = Path(build)
    docs = read_jsonl(build / "documents.jsonl")
    cfg = read_json(config)
    root = projects_root()
    out = Path(out) if out else sub("isolation") / build.name
    out.mkdir(parents=True, exist_ok=True)
    unlinked = Counter()
    pairs = iso.internal_pairs(docs, adjudicated=adjudicated, verify=iso.pixel_verifier(docs, build),
                               stats=unlinked)
    groups = iso.build_groups(docs, pairs)
    covs, hits_by_doc, per_ref = [], defaultdict(list), {}
    sealed = [str(root / s) for s in cfg["sealed_never_opened"]]
    for label, spec in cfg["references"].items():
        dirs = [root / d for d in spec["dirs"]]
        dirs = [d for d in dirs if not any(str(d).startswith(s) for s in sealed)]
        ref = iso.build_reference_index(label, dirs, sub("cache") / f"refindex_{label}.jsonl") if dirs else \
            {"label": label, "state": "MISSING", "entries": [], "per_dir": {}, "skipped_sealed": []}
        opaque = None
        if opaque_files and label in opaque_files:
            opaque = iso.load_opaque_exclusions(Path(opaque_files[label]))
            if ref["state"] == "MISSING":
                ref["state"] = "OPAQUE_ONLY"
        res = iso.compare_to_reference(docs, ref, opaque)
        res["coverage"]["authorization_basis"] = spec["basis"]
        # P1's own images are a prior pool of THIS project; keep them in the matrix but flag the label
        covs.append(res["coverage"])
        for h in res["hits"]:
            hits_by_doc[h["candidate"]].append({**h, "reference_label": label})
        per_ref[label] = {"coverage": res["coverage"], "hits": res["hits"]}
    pair_stats = Counter(p["relation"] for p in pairs)
    axes = iso.status_axes(covs, tuple(cfg["required_references"]),
                           {"unresolved": pair_stats.get("unresolved_relationship", 0)})
    # lineage overlay: hold anything with a cross-project signal; propagate through conservative groups
    held_groups, exact_ids, derived_ids = defaultdict(set), set(), set()
    for cid, hs in hits_by_doc.items():
        for h in hs:
            tag = f"{h['reference_label']}:{h['relation']}"
            held_groups[groups["conservative"][cid]].add(tag)
            if h["relation"] == "exact_duplicate":
                exact_ids.add(cid)
            elif h["relation"] in ("derived_duplicate", "unresolved_relationship"):
                derived_ids.add(cid)
    overlay = {}
    for d in docs:
        cid = d["canonical_document_id"]
        g = groups["conservative"][cid]
        status = "unresolved"
        if g in held_groups:
            status = "quarantined" if any(t.endswith("exact_duplicate") for t in held_groups[g]) else "cross_project_hold"
        overlay[cid] = {"lineage_status": status, "split_group_id": g, "confirmed_group_id": groups["confirmed"][cid],
                        "hold_reasons": sorted(held_groups.get(g, []))}
    tmp = [dict(d, lineage_status=overlay[d["canonical_document_id"]]["lineage_status"],
                split_group_id=overlay[d["canonical_document_id"]]["split_group_id"]) for d in docs]
    roles = assign_roles(tmp, groups["conservative"], source_policy)
    for cid, r in roles.items():
        overlay[cid]["role"] = r
    matrix = [{"reference": c["label"], "state": c["state"], "reference_images": c["reference_images"],
               "candidates_checked": c["candidates_checked"], "candidates_total": c["candidates_total"],
               "confirmed": c.get("confirmed", 0), "suspected_or_unresolved": c.get("suspected_or_unresolved", 0),
               "skipped_sealed": len(c.get("skipped_sealed", [])), "opaque_kinds": c["opaque_kinds"]} for c in covs]
    report = {"state": "BLOCKED_PENDING_LINEAGE_REVIEW", "cleared_for_transfer_or_confirmation": 0,
              "build": build.name, "documents": len(docs), "status_axes": axes,
              "internal_pair_relations": dict(pair_stats),
              "unlinked_hash_matches": dict(unlinked),
              "exact_overlap_candidates": sorted(exact_ids), "derived_overlap_candidates": sorted(derived_ids),
              "missing_references": axes["missing_references"], "sealed_never_opened": cfg["sealed_never_opened"],
              "role_counts": dict(Counter(roles.values())),
              "lineage_counts": dict(Counter(v["lineage_status"] for v in overlay.values())),
              "distinct_conservative_groups": len(set(groups["conservative"].values())),
              "distinct_confirmed_groups": len(set(groups["confirmed"].values()))}
    write_json(out / "isolation_report.json", report)
    write_json(out / "lineage_overlay.json", overlay)
    write_json(out / "overlap_matrix.json", {"matrix": matrix, "per_reference_hits_sample": {
        k: v["hits"][:50] for k, v in per_ref.items()}, "hit_totals": {k: len(v["hits"]) for k, v in per_ref.items()}})
    write_json(out / "internal_pairs.json", pairs)
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("build", type=Path)
    ap.add_argument("--config", type=Path, default=CONFIG)
    a = ap.parse_args(argv)
    r = run(a.build, config=a.config)
    print({k: r[k] for k in ("state", "documents", "missing_references", "role_counts", "lineage_counts")})
    return 2  # always HOLD: clearance is a separate, human-gated step


if __name__ == "__main__":
    raise SystemExit(main())
