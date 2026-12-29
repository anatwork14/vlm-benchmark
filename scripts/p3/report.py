"""Aggregate reporting. Private reports may contain document ids; the sanitized aggregate contains
only counts/distributions (safe to commit). Readiness is computed, never asserted."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from pathlib import Path

from . import schema, review_ui
from .common import read_json, read_jsonl, sub, write_json, atomic_write_text
from .counts import tally
from .requests import build_request
from .splits import group_independence, select_pool
from .stats import doc_features, summarize

TARGET = {"images": 6000, "qa": 30000, "vi_images": 3000, "en_images": 3000, "per_domain": 1000, "qa_per_image": 5}
QUOTA_CELLS = {(lang, dom): 500 for lang in ("vi", "en") for dom in schema.DOMAINS}


def _ann(build: Path):
    f = lambda n: read_jsonl(build / "annotations" / n) if (build / "annotations" / n).exists() else []
    return f("ocr.jsonl"), f("kie.jsonl"), f("vqa.jsonl")


def compute(build: Path, iso_dir: Path | None) -> dict:
    docs = read_jsonl(build / "documents.jsonl")
    ocr, kie, qa = _ann(build)
    overlay = read_json(iso_dir / "lineage_overlay.json") if iso_dir and (iso_dir / "lineage_overlay.json").exists() else {}
    iso_rep = read_json(iso_dir / "isolation_report.json") if iso_dir and (iso_dir / "isolation_report.json").exists() else None
    for d in docs:
        d.update({k: v for k, v in overlay.get(d["canonical_document_id"], {}).items() if k in ("lineage_status", "split_group_id", "role")})
    ocr_by = {o["canonical_document_id"]: o for o in ocr}
    kie_by = {k["canonical_document_id"]: k for k in kie}
    qa_by = defaultdict(list)
    for q in qa:
        qa_by[q["canonical_document_id"]].append(q)
    # eligibility: separate counters per task
    elig = {t: {"annotation_ready": 0, "eligible_after_gates": 0} for t in schema.ELIGIBILITY_TASKS}
    gates = Counter()
    for d in docs:
        cid = d["canonical_document_id"]
        qs = qa_by.get(cid, [])
        has = {"ocr_regions": bool(ocr_by.get(cid, {}).get("regions")),
               "ocr_transcript": d["annotation_types"].get("ocr_transcript") == "available", "kie": cid in kie_by,
               "kie_evidence": bool(kie_by.get(cid) and any(f.get("evidence_status") in ("source_native", "human_verified")
                                                            for f in kie_by[cid]["fields"])),
               "vqa": bool(qs), "vqa_evidence": bool(qs) and all((q.get("evidence") or {}).get("status") == "available" for q in qs)}
        e = schema.eligibility(d, has)
        for t, v in e.items():
            elig[t]["annotation_ready"] += v["annotation_ready"]
            elig[t]["eligible_after_gates"] += v["eligible"]
        for g in e["ocr"]["gates_open"]:
            gates[g] += 1
    feats = [doc_features(d, ocr_by.get(d["canonical_document_id"]), kie_by.get(d["canonical_document_id"]),
                          qa_by.get(d["canonical_document_id"], [])) for d in docs]
    counts = tally(docs, ocr, kie, qa, [])
    groups = {d["canonical_document_id"]: d["split_group_id"] for d in docs}
    roles = {d["canonical_document_id"]: d["role"] for d in docs}
    pool = select_pool(docs, roles, groups, QUOTA_CELLS)
    cats = Counter(q.get("category", "unclassified") for q in qa)
    prov = Counter(q["provenance"] for q in qa)
    pii = Counter(k for d in docs for k in d.get("pii_regex_flags", {}))
    lic = Counter((d["source_dataset"], d["license_status"]) for d in docs)
    ann_comp = Counter(d["source_dataset"] + ":" + ",".join(f"{k}={v}" for k, v in sorted(d["annotation_types"].items())) for d in docs)
    eligible_images = [d for d in docs if d["role"] == "evaluation_candidate"]
    cand_groups = group_independence(docs, groups, [d["canonical_document_id"] for d in eligible_images])
    # deficits count VI/EN evaluation candidates only, never the raw inventory (stage detail: accounting.py)
    cand = [d for d in docs if d["role"] == "evaluation_candidate" and not d.get("duplicate_of")]
    lang = Counter(d["language"] for d in cand)
    native = sum(q["provenance"] in ("source_native", "newly_authored_human") for d in cand
                 if d["language"] in ("vi", "en") for q in qa_by.get(d["canonical_document_id"], []))
    gap = {"images_vs_6000": max(0, TARGET["images"] - lang["vi"] - lang["en"]),
           "qa_vs_30000": max(0, TARGET["qa"] - native),
           "vi_images_vs_3000": max(0, TARGET["vi_images"] - lang["vi"]),
           "en_images_vs_3000": max(0, TARGET["en_images"] - lang["en"])}
    # strict gap: only images that are candidates AND have at least one annotation-ready task
    ready_imgs = sum(1 for d in eligible_images if any(v == "available" for v in d["annotation_types"].values()))
    return {
        "build": build.name, "counts": counts, "role_counts": dict(Counter(d["role"] for d in docs)),
        "lineage_counts": dict(Counter(d["lineage_status"] for d in docs)),
        "eligibility": elig, "open_gates_on_docs": dict(gates),
        "qa_category_coverage": dict(cats), "qa_provenance": dict(prov),
        "pii_regex_flag_counts": dict(pii), "license_by_source": {f"{k[0]}|{k[1]}": v for k, v in lic.items()},
        "annotation_completeness_patterns": dict(ann_comp),
        "properties": summarize(feats, docs), "candidate_independence": cand_groups,
        "candidate_images_with_any_annotation": ready_imgs,
        "pool_selection": {"selected": len(pool["selected"]), "reserve": len(pool["reserve"]),
                           "shortfall_by_cell_vs_500": pool["shortfall"]},
        "gap_to_target": gap, "targets": TARGET,
        "isolation": {k: iso_rep[k] for k in ("state", "status_axes", "missing_references", "internal_pair_relations",
                                              "cleared_for_transfer_or_confirmation", "lineage_counts", "role_counts")} if iso_rep else "NOT_RUN",
        "inference_authorized": False,
    }


def to_markdown(r: dict) -> str:
    c = r["counts"]
    L = [f"# P3 aggregate report — build `{r['build']}`", "", "Sanitized aggregate: counts only; no document content or ids.", "",
         "## Counts (never conflated)", "", "| Count | Value |", "|---|---:|"]
    for k, v in c.items():
        if not isinstance(v, dict):
            L.append(f"| {k} | {v} |")
    L += ["", f"Language (images): `{c['by_language_images']}`  ", f"Domain (images): `{c['by_domain_images']}`  ",
          f"Roles: `{r['role_counts']}`  ", f"Lineage: `{r['lineage_counts']}`", "", "## Per-task eligibility", "",
          "`annotation_ready` = verified source-native annotation exists. `eligible_after_gates` additionally requires licence, "
          "privacy and lineage clearance. Neither authorizes inference.", "", "| Task | annotation_ready | eligible_after_gates |", "|---|---:|---:|"]
    for t, v in r["eligibility"].items():
        L.append(f"| {t} | {v['annotation_ready']} | {v['eligible_after_gates']} |")
    L += ["", f"Open gates on documents: `{r['open_gates_on_docs']}`", "", "## Gap to target", "", f"`{r['gap_to_target']}` vs targets `{r['targets']}`", "",
          f"Candidate images with any annotation: {r['candidate_images_with_any_annotation']}; "
          f"independence of candidates: `{r['candidate_independence']}`", "", f"Pool selection vs 500/cell quota: `{r['pool_selection']}`", "",
          "## QA", "", f"Provenance: `{r['qa_provenance']}`  ", f"Category coverage: `{r['qa_category_coverage']}`", "",
          "## Isolation", "", f"`{r['isolation']}`", "", "## PII regex flags (screening only, not a PII verdict)", "", f"`{r['pii_regex_flag_counts']}`", "",
          "## Property distributions", "", "```", str(r["properties"]["composition"]), "```", "", "`INFERENCE_AUTHORIZED = false`"]
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("build", type=Path)
    ap.add_argument("--no-ui", action="store_true")
    a = ap.parse_args(argv)
    iso = sub("isolation") / a.build.name
    r = compute(a.build, iso if iso.exists() else None)
    write_json(sub("reports") / f"report_{a.build.name}.json", r)
    atomic_write_text(sub("reports") / f"report_{a.build.name}.md", to_markdown(r))
    if not a.no_ui:
        review_ui.generate(a.build, sub("review") / a.build.name)
    print(to_markdown(r)[:1500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
