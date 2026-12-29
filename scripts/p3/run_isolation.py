"""Run the full P3 isolation audit for a canonical build.

Writes (under private/p3/isolation/<build_id>/): isolation_report.json, lineage_overlay.json,
overlap_matrix.json, evidence.jsonl (per image and reference), internal_pairs.json.

Policy (PI decisions, P3.1):
* references marked ``internal`` (the P1 pool) are provenance, never a hold;
* L1 is a flag, L2 holds pending adjudication, L3/L4 quarantine (see evidence.py);
* P1's own earlier rule (dHash<=6 against STARLIGHT/BIND) is carried forward as L2 for P1 images;
* identifiers listed by a reference make the record L3; L2 suspects are adjudicated from identifiers only;
* CONFIRMED exclusions (L3/L4) propagate through source-document lineage (PI decision, P3.2). An unconfirmed
  L2 suspicion holds only the image and its identical copies. Conservative split groups still carry
  publisher-split/development restrictions, never quarantine.
Exit code 2 = HOLD. Never grants clearance.
"""
from __future__ import annotations

import argparse
import os
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image

from . import evidence, exclusions, isolation as iso, lineage, overlap
from .common import read_json, read_jsonl, sha256_bytes, sub, write_json, write_jsonl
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


def out_screen(build: Path) -> Path:
    return sub("isolation") / build.name / f"{overlap.VERSION}.jsonl"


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
    keys = {d["canonical_document_id"]: lineage.doc_key(d) for d in docs}
    pixel_keys = defaultdict(set)
    for d in docs:
        if keys[d["canonical_document_id"]]:
            pixel_keys[d["pixel_sha256"]].add(keys[d["canonical_document_id"]])
    listed, ref_pixel = {}, {}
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
        ref_pixel.update({e["key"].rsplit("|", 2)[0]: e["pixel_sha256"] for e in ref["entries"] if "key" in e})
        internal_ref = bool(spec.get("internal"))
        ids = {"keys": {}, "files_read": 0, "files_skipped": []} if internal_ref else lineage.scan_identifiers(dirs)
        listed[label] = ids["keys"]
        found = evidence.compare(cands, entries, workers=workers)
        for i, d in enumerate(docs):
            if keys[d["canonical_document_id"]] in ids["keys"]:
                r = found.setdefault(i, {"level": 0, "signals": {}, "min_dhash": 64, "examples": [], "suspects": []})
                r["level"], r["signals"]["source_lineage"] = max(r["level"], 3), 1
        if opaque:
            for i, d in enumerate(docs):
                ids = {"source_id_sha256": (d["original_source_id"], d["upstream_source_id"]),
                       "family_id_sha256": (d["document_family_id"],)}
                if any(exclusions.hid(v) in opaque[k] for k, vs in ids.items() for v in vs):
                    r = found.setdefault(i, {"level": 0, "signals": {}, "min_dhash": 64, "examples": [], "suspects": []})
                    r["level"], r["signals"]["opaque_identifier"] = max(r["level"], 3), 1
        # v2 image screen (own run against local references, or an owner's run on their own data)
        index_of = {d["canonical_document_id"]: i for i, d in enumerate(docs)}
        screens = [exclusion_dir / f"{label}.screen.jsonl"]
        own = out_screen(build)
        mine = {e["file_sha256"] for e in ref["entries"] if e.get("file_sha256")}
        for path_ in screens + ([own] if own.exists() else []):
            for row in read_jsonl(path_) if path_.exists() else []:
                hits = [h for h in row["hits"] if path_ != own or h["reference_sha256"] in mine]
                if not hits or row["canonical_document_id"] not in index_of:
                    continue
                r = found.setdefault(index_of[row["canonical_document_id"]],
                                     {"level": 0, "signals": {}, "min_dhash": 64, "examples": [], "suspects": []})
                lvl = max(4 if h["exact"] else 3 if h["decision"] == "confirmed" else 2 for h in hits)
                r["level"] = max(r["level"], lvl)
                r["signals"]["image_verified"] = sorted({h["decision"] for h in hits})
                if ref["state"] in ("MISSING", "EMPTY"):
                    ref["state"] = "PARTIAL"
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
                     "reference_tree_sha256": sha256_bytes("\n".join(sorted(e["file_sha256"] for e in ref["entries"])).encode()),
                     "included_dirs": [str(d.relative_to(root)) for d in dirs if d.is_dir()],
                     "identifier_files_read": ids["files_read"], "identifier_files_skipped": len(ids["files_skipped"]),
                     "identifiers_listed": len(ids["keys"]),
                     "inventory_manifest": read_json(exclusion_dir / f"{label}.manifest.json")
                     if (exclusion_dir / f"{label}.manifest.json").exists() else None,
                     "candidates_checked": len(docs) if entries or opaque else 0, "candidates_total": len(docs),
                     "skipped_sealed": ref.get("skipped_sealed", []), "authorization_basis": spec["basis"],
                     "by_level": {f"L{k}": v for k, v in sorted(counts.items())},
                     "confirmed": counts[3] + counts[4], "suspected_or_unresolved": counts[2]})
    internal = {c["label"] for c in covs if c["internal"]}
    pair_stats = Counter(p["relation"] for p in pairs)
    axes = iso.status_axes([c for c in covs if not c["internal"]],
                           tuple(r for r in cfg["required_references"] if r not in internal),
                           {"unresolved": pair_stats.get("unresolved_relationship", 0)})
    # --- adjudication (identifiers only), then human verdicts, which take priority ---
    identity = lineage.reference_identity(pixel_keys, ref_pixel)
    by_cid = {d["canonical_document_id"]: d for d in docs}
    p1_ids = {cid for cid, v in per_doc.items() for lab, r in v.items() if lab in internal and r["level"] == 4}
    ledger, final = [], {}
    for cid, by_ref in sorted(per_doc.items()):
        for label, r in sorted(by_ref.items()):
            if label in internal:
                continue
            prior = cid in p1_ids and label in P1_HOLD_REFS and r["min_dhash"] <= P1_HOLD_DHASH
            lvl, entry = r["level"], None
            if lvl == 2 or (prior and lvl < 2):
                auto = lineage.adjudicate(by_cid[cid], r.get("suspects", []), identity, listed[label].get(keys[cid]))
                human = verdicts.get((cid, label))
                if not human and auto["verdict"] == "distinct" and "image_verified" in r["signals"]:
                    auto = {"verdict": "unresolved", "basis": "image_verified_suspect", "evidence": None}
                verdict = human or auto["verdict"]
                lvl = 1 if verdict == "distinct" else 3 if verdict in ("derived", "same_source") else 2
                entry = {"canonical_document_id": cid, "source": by_cid[cid]["source_dataset"], "reference_label": label,
                         "origin": "P1_prior_rule" if r["level"] < 2 else "own_evidence", "signals": r["signals"],
                         "suspects": r.get("suspects", [])[:20], "n_suspects": len(r.get("suspects", [])),
                         "automatic": auto, "human_verdict": human, "final_level": f"L{lvl}"}
                ledger.append(entry)
            elif lvl == 3:
                named = listed[label].get(keys[cid])
                ledger.append({"canonical_document_id": cid, "source": by_cid[cid]["source_dataset"], "reference_label": label,
                               "origin": "source_lineage" if named else "image_verified" if "image_verified" in r["signals"]
                               else "human_or_opaque_identifier", "signals": r["signals"],
                               "final_level": "L3", "human_verdict": verdicts.get((cid, label)),
                               "automatic": {"verdict": "same_source" if named else "not_applied",
                                             "basis": "identifier_listed_in_reference" if named else "human_or_opaque_identifier",
                                             "evidence": named}})
            final.setdefault(cid, {})[label] = lvl
    groups_l = lineage.lineage_groups(docs, [tuple(p["pair"].split("|")) for p in pairs if p["relation"] == "derived_duplicate"])
    level, holds, p1, exact_ids, pending_ids = {}, defaultdict(set), {}, set(), set()
    for cid, by_ref in per_doc.items():
        for label, r in by_ref.items():
            if label in internal:
                p1[cid] = {"reference_label": label, "level": f"L{r['level']}", "examples": r["examples"]}
    for cid, by_ref in final.items():
        for label, lvl in by_ref.items():
            level[cid] = max(level.get(cid, 0), lvl)
            if lvl >= 2:
                scope = "lineage" if lvl >= 3 else "content"
                holds[groups_l[scope][cid]].add(f"{label}:L{lvl}")
                (exact_ids if lvl == 4 else pending_ids).add(cid)
    overlay = {}
    for d in docs:
        cid = d["canonical_document_id"]
        tags = holds.get(groups_l["lineage"][cid], set()) | holds.get(groups_l["content"][cid], set())
        status = "unresolved"
        if tags:
            status = "quarantined" if any(t.endswith((":L3", ":L4")) for t in tags) else "cross_project_hold"
        overlay[cid] = {"lineage_status": status, "split_group_id": groups["conservative"][cid],
                        "confirmed_group_id": groups["confirmed"][cid], "content_group_id": groups_l["content"][cid],
                        "lineage_group_id": groups_l["lineage"][cid], "evidence_level": f"L{level.get(cid, 0)}",
                        "hold_reasons": sorted(tags), "p1_overlap": p1.get(cid)}
    # development restrictions follow conservative groups; quarantine follows lineage groups only
    roles = assign_roles(docs, groups["conservative"], source_policy)
    for cid, o in overlay.items():
        o["role"] = "quarantine" if o["lineage_status"] != "unresolved" else roles[cid]
    roles = {cid: o["role"] for cid, o in overlay.items()}
    write_jsonl(out / "adjudication_ledger.jsonl", ledger)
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
              "distinct_confirmed_groups": len(set(groups["confirmed"].values())),
              "distinct_content_groups": len(set(groups_l["content"].values())),
              "distinct_lineage_groups": len(set(groups_l["lineage"].values())),
              "adjudication": dict(Counter(f"{e['origin']}|{e['automatic']['verdict']}" for e in ledger))}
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
