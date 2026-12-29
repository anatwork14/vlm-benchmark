"""Run the full P3 isolation audit for a canonical build.

Writes (under private/p3/isolation/<build_id>/): isolation_report.json, lineage_overlay.json,
overlap_matrix.json, evidence.jsonl (per image and reference), internal_pairs.json.

Policy (PI decisions, P3.1):
* references marked ``internal`` (the P1 pool) are provenance, never a hold;
* L1 is a flag, L2 holds pending adjudication, L3/L4 quarantine (see evidence.py);
* P1's own earlier rule (dHash<=6 against STARLIGHT/BIND) is carried forward as L2 for P1 images.
Exit code 2 = HOLD. Never grants clearance.
"""
from __future__ import annotations

import argparse
import os
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

from . import evidence, exclusions, isolation as iso
from .common import read_json, read_jsonl, sub, write_json, write_jsonl
from .splits import assign_roles

CONFIG = Path("data/p3/reference_inventories.json")
P1_HOLD_REFS, P1_HOLD_DHASH = ("STARLIGHT", "BIND"), 6


def projects_root() -> Path:
    return Path(os.environ.get("PROJECTS_ROOT", Path.cwd().parent)).resolve()


def load_candidates(docs: list[dict], build: Path) -> evidence.Candidates:
    T = np.empty((len(docs), iso.THUMB_N, iso.THUMB_N), dtype=np.uint8)
    for i, d in enumerate(docs):
        with Image.open(build / d["image_path"]) as im:
            T[i] = evidence.thumb(im)
    return evidence.Candidates([dict(d["perceptual_hashes"], file_sha256=d["file_sha256"],
                                     pixel_sha256=d["pixel_sha256"]) for d in docs], T)


def run(build: Path, *, config: Path = CONFIG, out: Path | None = None, exclusion_dir: Path | None = None,
        adjudications: Path | None = None, source_policy: dict | None = None, workers: int = 6) -> dict:
    build = Path(build)
    docs = read_jsonl(build / "documents.jsonl")
    cfg = read_json(config)
    root = projects_root()
    out = Path(out) if out else sub("isolation") / build.name
    out.mkdir(parents=True, exist_ok=True)
    exclusion_dir = Path(exclusion_dir) if exclusion_dir else sub("isolation") / "exclusions"
    adjudications = Path(adjudications) if adjudications else sub("review") / "decisions" / "external_adjudications.jsonl"
    verdicts = {(r["canonical_document_id"], r["reference_label"]): r["verdict"]
                for r in (read_jsonl(adjudications) if adjudications.exists() else [])}
    unlinked = Counter()
    pairs = iso.internal_pairs(docs, verify=iso.pixel_verifier(docs, build), stats=unlinked)
    groups = iso.build_groups(docs, pairs)
    cands = load_candidates(docs, build)
    sealed = [str(root / s) for s in cfg["sealed_never_opened"]]
    covs, rows, per_doc = [], [], defaultdict(dict)
    for label, spec in cfg["references"].items():
        dirs = [root / d for d in spec["dirs"]]
        dirs = [d for d in dirs if not any(str(d).startswith(s) for s in sealed)]
        ref = iso.build_reference_index(label, dirs, sub("cache") / f"refindex_{label}.jsonl") if dirs else \
            {"label": label, "state": "MISSING", "entries": [], "per_dir": {}, "skipped_sealed": []}
        entries, opaque, path = list(ref["entries"]), None, exclusion_dir / f"{label}.jsonl"
        if path.exists():
            opaque = exclusions.load(path)
            entries += opaque["entries"]
            if ref["state"] in ("MISSING", "EMPTY") and any(opaque[k] for k in exclusions.HASH_KINDS):
                ref["state"] = "PARTIAL"
        found = evidence.compare(cands, entries, workers=workers)
        if opaque:
            for i, d in enumerate(docs):
                ids = {"source_id_sha256": (d["original_source_id"], d["upstream_source_id"]),
                       "family_id_sha256": (d["document_family_id"],)}
                if any(exclusions.hid(v) in opaque[k] for k, vs in ids.items() for v in vs):
                    r = found.setdefault(i, {"level": 0, "signals": {}, "min_dhash": 64, "examples": []})
                    r["level"], r["signals"]["opaque_identifier"] = max(r["level"], 3), 1
        counts = Counter()
        for i, r in sorted(found.items()):
            cid = docs[i]["canonical_document_id"]
            verdict = verdicts.get((cid, label))
            if verdict == "distinct" and r["level"] == 2:
                r = dict(r, level=1, adjudicated=verdict)
            elif verdict in ("derived", "same_source"):
                r = dict(r, level=max(r["level"], 3), adjudicated=verdict)
            counts[r["level"]] += 1
            per_doc[cid][label] = r
            rows.append({"canonical_document_id": cid, "reference_label": label, **r})
        covs.append({"label": label, "state": ref["state"], "internal": bool(spec.get("internal")),
                     "reference_images": len(ref["entries"]), "opaque_entries": len(entries) - len(ref["entries"]),
                     "candidates_checked": len(docs) if entries or opaque else 0, "candidates_total": len(docs),
                     "skipped_sealed": ref.get("skipped_sealed", []), "authorization_basis": spec["basis"],
                     "by_level": {f"L{k}": v for k, v in sorted(counts.items())},
                     "confirmed": counts[3] + counts[4], "suspected_or_unresolved": counts[2]})
    internal = {c["label"] for c in covs if c["internal"]}
    pair_stats = Counter(p["relation"] for p in pairs)
    axes = iso.status_axes([c for c in covs if not c["internal"]],
                           tuple(r for r in cfg["required_references"] if r not in internal),
                           {"unresolved": pair_stats.get("unresolved_relationship", 0)})
    level, holds, p1, exact_ids, pending_ids = {}, defaultdict(set), {}, set(), set()
    for cid, by_ref in per_doc.items():
        for label, r in by_ref.items():
            if label in internal:
                p1[cid] = {"reference_label": label, "level": f"L{r['level']}", "examples": r["examples"]}
                continue
            level[cid] = max(level.get(cid, 0), r["level"])
            if r["level"] >= 2:
                holds[groups["conservative"][cid]].add(f"{label}:L{r['level']}")
                (exact_ids if r["level"] == 4 else pending_ids).add(cid)
    for cid, info in p1.items():  # P1's earlier hold rule, never relaxed by the new levels
        if info["level"] == "L4":
            for label in P1_HOLD_REFS:
                r = per_doc[cid].get(label)
                if r and r["min_dhash"] <= P1_HOLD_DHASH and verdicts.get((cid, label)) != "distinct":
                    holds[groups["conservative"][cid]].add(f"{label}:L2:P1_prior_rule")
                    level[cid] = max(level.get(cid, 0), 2)
    overlay = {}
    for d in docs:
        cid = d["canonical_document_id"]
        g = groups["conservative"][cid]
        tags = holds.get(g, set())
        status = "unresolved"
        if tags:
            status = "quarantined" if any(":L3" in t or ":L4" in t for t in tags) else "cross_project_hold"
        overlay[cid] = {"lineage_status": status, "split_group_id": g, "confirmed_group_id": groups["confirmed"][cid],
                        "evidence_level": f"L{level.get(cid, 0)}", "hold_reasons": sorted(tags), "p1_overlap": p1.get(cid)}
    tmp = [dict(d, lineage_status=overlay[d["canonical_document_id"]]["lineage_status"]) for d in docs]
    roles = assign_roles(tmp, groups["conservative"], source_policy)
    for cid, r in roles.items():
        overlay[cid]["role"] = r
    report = {"state": "BLOCKED_PENDING_LINEAGE_REVIEW", "cleared_for_transfer_or_confirmation": 0,
              "build": build.name, "documents": len(docs), "status_axes": axes,
              "internal_pair_relations": dict(pair_stats), "unlinked_hash_matches": dict(unlinked),
              "exact_overlap_candidates": sorted(exact_ids), "derived_overlap_candidates": sorted(pending_ids),
              "missing_references": axes["missing_references"], "sealed_never_opened": cfg["sealed_never_opened"],
              "evidence_level_counts": dict(Counter(v["evidence_level"] for v in overlay.values())),
              "p1_overlap_levels": dict(Counter(v["level"] for v in p1.values())),
              "role_counts": dict(Counter(roles.values())),
              "lineage_counts": dict(Counter(v["lineage_status"] for v in overlay.values())),
              "distinct_conservative_groups": len(set(groups["conservative"].values())),
              "distinct_confirmed_groups": len(set(groups["confirmed"].values()))}
    write_json(out / "isolation_report.json", report)
    write_json(out / "lineage_overlay.json", overlay)
    write_json(out / "overlap_matrix.json", {"matrix": covs})
    write_jsonl(out / "evidence.jsonl", rows)
    write_json(out / "internal_pairs.json", pairs)
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("build", type=Path)
    ap.add_argument("--config", type=Path, default=CONFIG)
    a = ap.parse_args(argv)
    r = run(a.build, config=a.config)
    print({k: r[k] for k in ("state", "documents", "evidence_level_counts", "role_counts", "lineage_counts")})
    return 2  # always HOLD: clearance is a separate, human-gated step


if __name__ == "__main__":
    raise SystemExit(main())
